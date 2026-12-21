"""Local, candidate-only case retrieval for the KGV1 demo."""
import json
import re
import sqlite3
from contextlib import closing

import numpy as np
import httpx
import ollama

from .config import INDEX_DIR
from . import llm

DB = INDEX_DIR / "route_c_demo.sqlite3"
MODEL = "bge-m3:latest"


def client():
    return ollama.Client(host="http://127.0.0.1:11434", trust_env=False, timeout=120)


def model_id():
    return next(m.digest for m in client().list().models if m.model == MODEL)


def embed(texts):
    local = client()
    return np.asarray([v for i in range(0,len(texts),16)
                       for v in llm.infer(local.embed, model=MODEL, input=texts[i:i+16]).embeddings], dtype="<f4")


def connect():
    return closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True))


def manifest(db):
    return json.loads(db.execute("SELECT payload FROM manifest").fetchone()[0])


def search(question, k, minimum):
    with connect() as db:
        if manifest(db)["model"] != model_id():
            raise ValueError("本地 bge-m3 模型已变化，请重新构建案例索引。")
        rows = db.execute("SELECT fp, vector FROM symptoms ORDER BY fp").fetchall()
        matrix = np.stack([np.frombuffer(blob, dtype="<f4") for _, blob in rows])
        ranked = llm.top_k(embed([question])[0], matrix, len(rows))
        hits = []
        no_alarm = bool(re.search(r"(?:不|无|没有|未|無|沒有)\s*(?:报警|報警)", question))
        for idx, score in ranked:
            if score < minimum:
                break
            terms = rows[idx][0].split(" · ")
            if no_alarm and "报警" in terms:
                continue
            if not no_alarm and ("报警" in question or "報警" in question) and "不报警" in terms:
                continue
            for key, rc, pa in db.execute("SELECT id,rc,pa FROM cases WHERE fp=? ORDER BY id", (rows[idx][0],)):
                hits.append((key, rows[idx][0], rc, pa, score))
                if len(hits) == k:
                    return hits
        return hits


def answer(question, k=5, minimum=0.5, generate=True):
    from .rag import Chunk, RAGResult
    import time

    start = time.perf_counter()
    hits = search(question, k, minimum)
    result = RAGResult(question=question, retrieval_seconds=round(time.perf_counter()-start, 2))
    for key, fp, rc, pa, score in hits:
        text = f"现象词：{fp}\n原因栏关键词：{rc}\n处理栏关键词：{pa}"
        result.chunks.append((Chunk(key, text, key, "case_reference"), score))
    if not hits:
        result.answer = "没有达到相似度门槛的历史案例。"
    elif generate:
        start = time.perf_counter()
        context = "\n".join(f"[{i}] {c.source} {c.text}" for i,(c,_) in enumerate(result.chunks,1))
        prompt = ("选择最多三条相关记录，每条按格式 [编号] 原因栏：…；处理栏：… 展示，"
                  "保留对应栏位原有的关键词和不确定表述，不要仅重复现象。"
                  "不可跨案例拼接。原文已脱敏，可能缺失否定和上下文。严禁确认根因或给出操作指令。"
                  "若无关请说明资料不足。\n问题：" + question + "\n案例：\n" + context)
        try:
            output = llm.infer(client().chat, model="qwen3:8b", messages=[{"role":"user","content":prompt}],
                               think=False, options={"temperature":0, "num_predict":450})
            summary = output.message.content or ""
            citations = re.findall(r"\[(\d+)\]", summary)
            if not citations or any(not 1 <= int(n) <= len(hits) for n in citations):
                summary = "摘要缺少有效案例引用，请查看下方候选记录。"
        except (ollama.ResponseError, ConnectionError, TimeoutError, httpx.HTTPError):
            summary = "本地摘要暂不可用，请查看下方候选记录。"
        refs = " · ".join(f"[{i}] {c.id}" for i,(c,_) in enumerate(result.chunks,1))
        result.answer = "**历史候选参考，需人工核实**\n\n" + summary + "\n\n" + refs
        result.answer_seconds = round(time.perf_counter()-start, 2)
    return result


def render():
    import streamlit as st

    with connect() as db:
        n = manifest(db)["counts"]["cases"]
        vectors = db.execute("SELECT count(*) FROM symptoms").fetchone()[0]
    st.caption(f"DT 0904 · {n} 组脱敏案例 · {vectors} 个现象向量 · bge-m3 · 仅供本地演示，未经审核")
    st.info("按现象检索相似案例。关键词可能缺少否定和上下文，不能据此确认根因或执行维修。")
    with st.form("case_search"):
        question = st.text_input("描述故障现象", placeholder="例如：设备默停，软件卡死")
        left, right = st.columns(2)
        k = left.slider("最多返回案例数", 1, 20, 5)
        minimum = right.slider("最低余弦相似度", 0.0, 1.0, 0.5, 0.05)
        generate = st.checkbox("用本地 Qwen 生成带引用的摘要", value=True)
        submit = st.form_submit_button("检索历史案例", type="primary")
    if submit:
        st.session_state.pop("case_result", None)
        if not question.strip():
            st.warning("请输入故障现象。")
        else:
            try:
                with st.spinner("正在检索历史案例…"):
                    st.session_state.case_result = answer(question.strip(), k, minimum, generate)
            except Exception as exc:
                st.error(f"案例检索或摘要失败，请检查本地 Ollama 或关闭摘要重试。{exc}")
    result = st.session_state.get("case_result")
    if result:
        st.write(result.question)
        if result.answer:
            st.markdown(result.answer)
        st.caption(f"{len(result.chunks)} 组候选 · 检索 {result.retrieval_seconds}s · 生成 {result.answer_seconds}s")
        for i,(chunk,score) in enumerate(result.chunks,1):
            with st.container(border=True):
                st.markdown(f"**[{i}]** `{chunk.id}` · 相似度 {score:.3f}")
                st.text(chunk.text)
