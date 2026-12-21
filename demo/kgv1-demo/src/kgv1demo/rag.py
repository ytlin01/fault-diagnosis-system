"""RAG over a folder of historical documents: load -> chunk -> embed (bge-m3) -> retrieve -> answer.

Drop files into ``corpus/`` (txt, md, json, csv, xlsx, pdf, docx), run ``build_index`` (or click
"重建 RAG 索引" in the app) and the index is rebuilt whenever the folder contents change.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import llm
from .config import CORPUS_DIR, EMBED_MODEL, INDEX_DIR

SUPPORTED = {".txt", ".md", ".json", ".csv", ".xlsx", ".pdf", ".docx"}
# Placeholder / housekeeping files that must never become retrieval chunks
EXCLUDED_NAMES = {"put_files_here.txt", ".gitkeep", "readme.md"}
CHUNK_SIZE = 500
CHUNK_OVERLAP = 60
MAX_ROWS_PER_SHEET = 2000

ANSWER_PROMPT = """你是一名设备故障诊断知识库的助手。请只根据下面提供的参考资料回答问题，并用 [编号] 标注引用了哪些资料；如果资料不足以回答，请直接说明"资料中没有找到相关内容"，不要编造。

参考资料：
{context}

问题：{question}
请用中文回答："""


@dataclass
class Chunk:
    id: str
    text: str
    source: str  # file name (+ page / sheet / chunk number)
    label: str  # file stem


@dataclass
class RAGResult:
    question: str
    chunks: list[tuple[Chunk, float]] = field(default_factory=list)
    answer: str = ""
    retrieval_seconds: float = 0.0
    answer_seconds: float = 0.0


class CorpusEmptyError(RuntimeError):
    """Raised when corpus/ has no supported documents yet."""


# ---------------------------------------------------------------------------
# Loading documents
# ---------------------------------------------------------------------------


def corpus_files() -> list[Path]:
    if not CORPUS_DIR.exists():
        return []
    return sorted(
        p
        for p in CORPUS_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in SUPPORTED and p.name.lower() not in EXCLUDED_NAMES
    )


def _walk_json_strings(obj, out: list[str]) -> None:
    """Collect every long string inside a JSON document (page text, block text, descriptions...)."""
    if isinstance(obj, dict):
        for v in obj.values():
            _walk_json_strings(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _walk_json_strings(v, out)
    elif isinstance(obj, str) and len(obj.strip()) >= 20:
        out.append(obj.strip())


def _table_rows(frame, sheet: str) -> list[str]:
    rows = []
    for rec in frame.head(MAX_ROWS_PER_SHEET).to_dict("records"):
        cells = [f"{k}: {v}" for k, v in rec.items() if v is not None and str(v).strip()]
        if cells:
            rows.append(f"[{sheet}] " + "；".join(cells))
    return rows


def load_document(path: Path) -> list[str]:
    """Return the text pieces of one file (paragraphs, pages, rows...)."""
    ext = path.suffix.lower()
    if ext in {".txt", ".md"}:
        return [path.read_text(encoding="utf-8", errors="ignore")]
    if ext == ".json":
        out: list[str] = []
        _walk_json_strings(json.loads(path.read_text(encoding="utf-8")), out)
        return out
    if ext == ".csv":
        import pandas as pd

        return _table_rows(pd.read_csv(path), path.stem)
    if ext == ".xlsx":
        import pandas as pd

        pieces: list[str] = []
        for sheet, frame in pd.read_excel(path, sheet_name=None).items():
            pieces.extend(_table_rows(frame, f"{path.stem}#{sheet}"))
        return pieces
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return [f"[第 {i + 1} 页] {(page.extract_text() or '').strip()}" for i, page in enumerate(reader.pages)]
    if ext == ".docx":
        import docx

        document = docx.Document(str(path))
        pieces = [p.text for p in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    pieces.append("；".join(cells))
        return pieces
    return []


def split_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Pack line-separated paragraphs into ~size-character chunks; hard-split oversized paragraphs."""
    paragraphs = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    chunks: list[str] = []
    buf = ""
    for para in paragraphs:
        if len(para) > size:
            if buf:
                chunks.append(buf)
                buf = ""
            for i in range(0, len(para), size - overlap):
                chunks.append(para[i : i + size])
            continue
        if len(buf) + len(para) + 1 > size:
            chunks.append(buf)
            buf = para
        else:
            buf = f"{buf}\n{para}" if buf else para
    if buf:
        chunks.append(buf)
    return chunks


def build_corpus() -> list[Chunk]:
    files = corpus_files()
    if not files:
        raise CorpusEmptyError(f"No supported documents in {CORPUS_DIR} ({', '.join(sorted(SUPPORTED))})")
    chunks: list[Chunk] = []
    for path in files:
        pieces = [p for p in load_document(path) if p and p.strip()]
        text = "\n".join(pieces)
        for i, piece in enumerate(split_chunks(text)):
            chunks.append(
                Chunk(id=f"{path.name}#{i}", text=piece, source=f"{path.name} (片段 {i + 1})", label=path.stem)
            )
    return chunks


def _fingerprint() -> str:
    return hashlib.sha1(
        "|".join(f"{p.relative_to(CORPUS_DIR)}:{p.stat().st_size}:{int(p.stat().st_mtime)}" for p in corpus_files()).encode()
    ).hexdigest()


# ---------------------------------------------------------------------------
# Index
# ---------------------------------------------------------------------------


def _paths():
    return (
        INDEX_DIR / "rag_meta.json",
        INDEX_DIR / "rag_chunks.json",
        INDEX_DIR / "rag_embeddings.npy",
    )


def index_info() -> dict:
    meta_p, chunks_p, emb_p = _paths()
    files = corpus_files()
    info = {"files": len(files), "count": 0, "model": EMBED_MODEL, "current": False, "corpus_dir": str(CORPUS_DIR)}
    if meta_p.exists():
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        info.update(count=meta.get("count", 0))
        info["current"] = meta.get("fingerprint") == _fingerprint() and chunks_p.exists() and emb_p.exists()
    return info


def build_index() -> int:
    chunks = build_corpus()
    vectors = llm.embed([c.text for c in chunks])
    meta_p, chunks_p, emb_p = _paths()
    chunks_p.write_text(json.dumps([c.__dict__ for c in chunks], ensure_ascii=False), encoding="utf-8")
    np.save(emb_p, vectors.astype(np.float32))
    meta_p.write_text(
        json.dumps(
            {"model": EMBED_MODEL, "count": len(chunks), "files": len(corpus_files()), "fingerprint": _fingerprint()},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    _cache.pop("index", None)
    return len(chunks)


_cache: dict[str, tuple[list[Chunk], np.ndarray]] = {}


def load_index() -> tuple[list[Chunk], np.ndarray]:
    if "index" not in _cache:
        if not index_info()["current"]:
            build_index()
        meta_p, chunks_p, emb_p = _paths()
        chunks = [Chunk(**c) for c in json.loads(chunks_p.read_text(encoding="utf-8"))]
        _cache["index"] = (chunks, np.load(emb_p))
    return _cache["index"]


# ---------------------------------------------------------------------------
# Retrieve and answer
# ---------------------------------------------------------------------------


def retrieve(question: str, k: int = 5) -> list[tuple[Chunk, float]]:
    chunks, mat = load_index()
    qvec = llm.embed([question])[0]
    return [(chunks[i], score) for i, score in llm.top_k(qvec, mat, k)]


def answer(question: str, k: int = 5, think: bool = False) -> RAGResult:
    t = time.perf_counter()
    hits = retrieve(question, k=k)
    result = RAGResult(question=question, chunks=hits, retrieval_seconds=round(time.perf_counter() - t, 2))
    context = "\n\n".join(f"[{i + 1}]（来源：{c.source}）\n{c.text}" for i, (c, _) in enumerate(hits))
    t = time.perf_counter()
    result.answer = llm.chat(ANSWER_PROMPT.format(context=context, question=question), think=think, temperature=0.1)
    result.answer_seconds = round(time.perf_counter() - t, 2)
    return result


# ---------------------------------------------------------------------------
# Streamlit rendering
# ---------------------------------------------------------------------------


def render_tab() -> None:
    import streamlit as st

    info = index_info()
    st.caption(
        f"语料目录 `corpus/`：{info['files']} 个文件 · 索引 {info['count']} 个文本块 · Embedding {info['model']}"
        + ("" if info["current"] else " · ⚠️ 索引需要重建")
    )
    if info["files"] == 0:
        st.info(
            "还没有历史文件。请把文件（txt / md / json / csv / xlsx / pdf / docx）复制到项目的 `corpus/` 目录，"
            "然后点击下方“重建 RAG 索引”。"
        )
    question = st.text_input("你的问题（中文即可）", key="rag_question", value="历史文件里记录了哪些故障处理方法？")
    k = st.slider("检索的文本块数量 k", min_value=3, max_value=10, value=5)
    if st.button("🔍 检索并回答", type="primary", disabled=not (question.strip() and info["files"])):
        try:
            with st.spinner("正在向量化问题、检索文本块并生成回答 …"):
                st.session_state["rag_result"] = answer(question.strip(), k=k)
        except CorpusEmptyError as exc:
            st.error(str(exc))
    if "rag_result" in st.session_state:
        res: RAGResult = st.session_state["rag_result"]
        st.markdown(f"**问题：** {res.question}")
        st.markdown("**第 1 步 · 向量检索到的文本块**（相似度越高越相关）")
        for i, (chunk, score) in enumerate(res.chunks, start=1):
            with st.expander(f"[{i}] 相似度 {score:.3f} · 来源 {chunk.source}"):
                st.write(chunk.text)
        st.markdown("**第 2 步 · 大模型基于文本块生成的回答**")
        st.caption(f"检索 {res.retrieval_seconds}s · 生成 {res.answer_seconds}s")
        st.markdown(res.answer)
    with st.expander("🛠 索引维护"):
        st.write("语料文件变化后索引会自动重建；也可以手动重建。")
        if st.button("重建 RAG 索引", disabled=info["files"] == 0):
            try:
                with st.spinner("正在读取历史文件、切分文本块并向量化 …"):
                    count = build_index()
                st.success(f"已重建，共 {count} 个文本块。")
            except CorpusEmptyError as exc:
                st.error(str(exc))
