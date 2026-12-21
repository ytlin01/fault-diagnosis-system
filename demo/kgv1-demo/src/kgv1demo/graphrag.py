"""GraphRAG over a dedicated document-derived graph: communities -> LLM summaries -> local / global search.

The graph must be configured via GRAPHRAG_DATABASE in .env; GraphRAG never runs on the Text2Cypher
graph (NEO4J_DATABASE). If the database already contains community nodes with summaries (e.g. a
Microsoft-GraphRAG style export), those are reused instead of recomputing communities.
"""

from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import networkx as nx
import numpy as np

from . import db, llm, viz
from .config import GRAPHRAG_DATABASE, INDEX_DIR

MAX_NODES = 20000
MAX_SUMMARIZED = 24
SUMMARY_KEYS = ("summary", "community_description", "description", "title", "摘要", "内容")
_COMMUNITY_LABEL = re.compile(r"community", re.I)

SUMMARY_PROMPT = """以下是知识图谱中的一个实体社区（同一主题的节点集合）。请用 2 到 3 句中文概括这个社区描述的主题、涉及的对象和它们之间的关系，不要逐条罗列。

社区成员示例：
{members}
社区内部的主要关系类型：{rels}

请直接输出概括："""

LOCAL_PROMPT = """用中文给出至多三条简短要点，共不超过150字。用原文中的短语说明依据，省略数据库属性、内部编号及技术元数据。仅归纳直接相关的文档内容。若询问故障原因，必须有该故障与原因之间的直接证据，否则只回答“现有文档证据不足以说明原因”。禁止从相似词或装配步骤推测故障原因。

与问题相关的实体及其关系：
{entities}

相关社区摘要：
{summaries}

问题：{question}
请用中文回答："""

MAP_PROMPT = """下面是知识图谱中若干社区的摘要。请判断它们与问题的相关内容，列出有助于回答问题的要点（每条一行）；如果全部无关，只输出"无"。

社区摘要：
{summaries}

问题：{question}
要点："""

REDUCE_PROMPT = """请根据下面从知识图谱各社区中提炼的要点，用中文综合回答问题；如果要点不足以回答，请直接说明。

要点：
{points}

问题：{question}
回答："""


def graph_database() -> str:
    """The graph GraphRAG runs on; must be configured explicitly (never the Text2Cypher graph)."""
    if not GRAPHRAG_DATABASE:
        raise GraphRAGNotConfiguredError(
            "GRAPHRAG_DATABASE is not set in .env, so GraphRAG has no graph to run on."
        )
    return GRAPHRAG_DATABASE


def is_configured() -> bool:
    return bool(GRAPHRAG_DATABASE)


class GraphRAGNotConfiguredError(RuntimeError):
    """Raised when no GraphRAG database has been configured."""


@dataclass
class GraphRAGResult:
    question: str
    mode: str
    answer: str = ""
    linked: list[tuple[str, float]] = field(default_factory=list)  # (entity id, score)
    communities_used: list[dict] = field(default_factory=list)
    nodes: list[dict] = field(default_factory=list)
    rels: list[dict] = field(default_factory=list)
    context_text: str = ""
    seconds: float = 0.0


# ---------------------------------------------------------------------------
# Graph loading
# ---------------------------------------------------------------------------

_graph_cache: dict[str, tuple[nx.DiGraph, dict]] = {}


def load_graph(database: str | None = None, refresh: bool = False) -> tuple[nx.DiGraph, dict]:
    """Return (digraph, attrs); attrs[id] = {"labels", "props", "name"}."""
    database = database or graph_database()
    if not refresh and database in _graph_cache:
        return _graph_cache[database]
    nodes, _ = db.run(
        "MATCH (n) RETURN elementId(n) AS id, labels(n) AS labels, properties(n) AS props LIMIT $max",
        {"max": MAX_NODES},
        database=database,
    )
    attrs: dict[str, dict] = {}
    graph = nx.DiGraph()
    for r in nodes:
        a = {"labels": r["labels"], "props": r["props"]}
        a["name"] = viz.node_label(a)
        attrs[r["id"]] = a
        graph.add_node(r["id"])
    edges, _ = db.run(
        "MATCH (a)-[r]->(b) RETURN elementId(a) AS s, elementId(b) AS t, type(r) AS type",
        database=database,
    )
    for e in edges:
        if e["s"] in attrs and e["t"] in attrs:
            graph.add_edge(e["s"], e["t"], type=e["type"])
    _graph_cache[database] = (graph, attrs)
    return graph, attrs


def _node_dict(nid: str, a: dict) -> dict:
    return {"id": nid, "labels": a["labels"], "props": a["props"]}


# ---------------------------------------------------------------------------
# Communities and summaries
# ---------------------------------------------------------------------------


def precomputed_communities(database: str | None = None) -> list[dict] | None:
    """Reuse community nodes that already carry summaries in the database, if any."""
    database = database or graph_database()
    for label in db.labels(database):
        if not _COMMUNITY_LABEL.search(label):
            continue
        rows, _ = db.run(f"MATCH (c:`{label}`) RETURN properties(c) AS props", database=database)
        found = []
        for r in rows:
            text = next((str(r["props"][k]) for k in SUMMARY_KEYS if r["props"].get(k)), "")
            if text:
                found.append({"id": None, "size": None, "labels": [label], "names": [], "summary": text, "members": []})
        if found:
            return found
    return None


def compute_communities(graph: nx.DiGraph, attrs: dict) -> list[dict]:
    undirected = graph.to_undirected()
    if undirected.number_of_edges():
        groups = nx.community.louvain_communities(undirected, seed=42)
    else:
        groups = [{n} for n in undirected.nodes]
    communities = []
    for i, members in enumerate(sorted(groups, key=len, reverse=True)):
        label_counts = Counter(attrs[m]["labels"][0] if attrs[m]["labels"] else "?" for m in members)
        by_degree = sorted(members, key=lambda m: undirected.degree(m), reverse=True)
        communities.append(
            {
                "id": i,
                "members": list(members),
                "size": len(members),
                "labels": [l for l, _ in label_counts.most_common(4)],
                "names": [attrs[m]["name"] for m in by_degree[:15]],
            }
        )
    return communities


def summarize_community(comm: dict, graph: nx.DiGraph, attrs: dict) -> str:
    members = comm["members"]
    member_set = set(members)
    rel_counts = Counter(
        d["type"] for _, _, d in graph.subgraph(members).edges(data=True) if d.get("type")
    )
    member_lines = "\n".join(
        f"- {attrs[m]['name']}（{':'.join(attrs[m]['labels'])}）" for m in members[: min(len(members), 40)]
    )
    rels = "、".join(f"{t} ({c})" for t, c in rel_counts.most_common(6)) or "（无内部关系）"
    return llm.chat(SUMMARY_PROMPT.format(members=member_lines, rels=rels), max_tokens=220)


def _community_path() -> Path:
    return INDEX_DIR / "graphrag_communities.json"


def _entity_paths():
    return (
        INDEX_DIR / "graphrag_entities.json",
        INDEX_DIR / "graphrag_entity_embeddings.npy",
    )


def build_index(database: str | None = None, progress=None) -> dict:
    """Build communities (or reuse precomputed ones), summaries, and entity-name embeddings."""
    database = database or graph_database()
    graph, attrs = load_graph(database, refresh=True)

    pre = precomputed_communities(database)
    if pre:
        communities, source = pre, "precomputed"
    else:
        communities, source = compute_communities(graph, attrs), "louvain"
        head, tail = communities[:MAX_SUMMARIZED], communities[MAX_SUMMARIZED:]
        for i, comm in enumerate(head, start=1):
            comm["summary"] = summarize_community(comm, graph, attrs)
            if progress:
                progress(f"生成社区摘要 {i}/{len(head)}")
        if tail:
            merged_members = [m for c in tail for m in c["members"]]
            merged_labels = Counter(l for c in tail for l in c["labels"])
            communities = head + [
                {
                    "id": len(head),
                    "members": merged_members,
                    "size": len(merged_members),
                    "labels": [l for l, _ in merged_labels.most_common(4)],
                    "names": [],
                    "summary": f"其余 {len(tail)} 个较小社区的集合，主要包含：{'、'.join(l for l, _ in merged_labels.most_common(6))}。",
                }
            ]

    # Entity-name embeddings for linking questions to graph nodes
    ids = list(graph.nodes)
    names = [attrs[i]["name"] for i in ids]
    vectors = llm.embed(names) if names else np.zeros((0, 1024), dtype=np.float32)

    path = _community_path()
    path.write_text(
        json.dumps({"database": database, "source": source, "communities": communities}, ensure_ascii=False),
        encoding="utf-8",
    )
    ents_p, emb_p = _entity_paths()
    ents_p.write_text(json.dumps([{"id": i, "name": n} for i, n in zip(ids, names)], ensure_ascii=False), encoding="utf-8")
    np.save(emb_p, vectors.astype(np.float32))
    _comm_cache.pop(database, None)
    _entity_cache.pop(database, None)
    return {"database": database, "source": source, "communities": len(communities), "entities": len(ids)}


_comm_cache: dict[str, list[dict]] = {}
_entity_cache: dict[str, tuple[list[dict], np.ndarray]] = {}


def load_communities(database: str | None = None) -> list[dict]:
    database = database or graph_database()
    if database not in _comm_cache:
        path = _community_path()
        if not path.exists() or json.loads(path.read_text(encoding="utf-8")).get("database") != database:
            build_index(database)
        _comm_cache[database] = json.loads(path.read_text(encoding="utf-8"))["communities"]
    return _comm_cache[database]


def load_entities(database: str | None = None) -> tuple[list[dict], np.ndarray]:
    database = database or graph_database()
    if database not in _entity_cache:
        ents_p, emb_p = _entity_paths()
        if not ents_p.exists() or not emb_p.exists():
            build_index(database)
        _entity_cache[database] = (
            json.loads(ents_p.read_text(encoding="utf-8")),
            np.load(emb_p),
        )
    return _entity_cache[database]


def index_info(database: str | None = None) -> dict:
    path = _community_path()
    if database is None and not GRAPHRAG_DATABASE:
        return {"database": None, "communities": 0, "source": None, "current": False, "configured": False}
    database = database or graph_database()
    info = {"database": database, "communities": 0, "source": None, "current": False, "configured": True}
    if not path.exists():
        return info
    data = json.loads(path.read_text(encoding="utf-8"))
    info.update(
        database=data.get("database"),
        communities=len(data.get("communities", [])),
        source=data.get("source"),
        current=data.get("database") == database,
    )
    return info


# ---------------------------------------------------------------------------
# Entity linking and context building
# ---------------------------------------------------------------------------


def link_entities(question: str, k: int = 6, database: str | None = None) -> list[tuple[str, float]]:
    """Map the question to graph nodes by embedding similarity plus exact name matching."""
    ents, mat = load_entities(database)
    if not ents:
        return []
    qvec = llm.embed([question])[0]
    scores: dict[str, float] = {}
    for i, score in llm.top_k(qvec, mat, k):
        scores[ents[i]["id"]] = max(scores.get(ents[i]["id"], 0.0), score)
    for e in ents:  # an exact name inside the question is a strong signal
        if len(e["name"]) >= 2 and e["name"] in question:
            scores[e["id"]] = 1.0
    return sorted(scores.items(), key=lambda kv: -kv[1])[:k]


def neighborhood(graph: nx.DiGraph, attrs: dict, ids: list[str], per_entity: int = 12):
    """Text lines, nodes and relationships for the 1-hop neighborhood of the given entities."""
    lines: list[str] = []
    nodes, rels = [], []
    seen_nodes, seen_rels = set(), set()

    def add_node(nid):
        if nid not in seen_nodes:
            seen_nodes.add(nid)
            nodes.append(_node_dict(nid, attrs[nid]))

    def add_rel(s, t):
        key = (s, t, graph.edges[s, t].get("type"))
        if key not in seen_rels:
            seen_rels.add(key)
            rels.append({"start": s, "end": t, "type": key[2] or "", "props": {}})

    for nid in ids:
        if nid not in graph:
            continue
        a = attrs[nid]
        add_node(nid)
        props = ", ".join(f"{k}={viz._short(v, 40)}" for k, v in list(a["props"].items())[:6])
        lines.append(f"实体：{a['name']}（{':'.join(a['labels'])}）{('；属性：' + props) if props else ''}")
        for m in list(graph.successors(nid))[:per_entity]:
            lines.append(f"  {a['name']} -[{graph.edges[nid, m].get('type')}]-> {attrs[m]['name']}")
            add_node(m)
            add_rel(nid, m)
        for m in list(graph.predecessors(nid))[:per_entity]:
            lines.append(f"  {attrs[m]['name']} -[{graph.edges[m, nid].get('type')}]-> {a['name']}")
            add_node(m)
            add_rel(m, nid)
    return "\n".join(lines), nodes, rels


def communities_for(ids: list[str], communities: list[dict], limit: int = 3) -> list[dict]:
    member_to_comm = {m: c for c in communities for m in c.get("members", [])}
    used, seen = [], set()
    for nid in ids:
        c = member_to_comm.get(nid)
        if c is not None and id(c) not in seen:
            seen.add(id(c))
            used.append(c)
    return used[:limit]


# ---------------------------------------------------------------------------
# Local and global search
# ---------------------------------------------------------------------------


def local_search(question: str, think: bool = False, database: str | None = None) -> GraphRAGResult:
    t = time.perf_counter()
    graph, attrs = load_graph(database)
    communities = load_communities(database)
    linked = link_entities(question, database=database)
    ids = [i for i, _ in linked]
    entities_text, nodes, rels = neighborhood(graph, attrs, ids)
    used = communities_for(ids, communities)
    # Keep local answers scoped to the linked neighborhood.
    selected = used
    summaries = "\n\n".join(
        f"社区 {c['id']}（{c.get('size') or '?'} 个实体，类型：{', '.join(c.get('labels', []))}）：{c['summary']}"
        for c in selected
    )
    result = GraphRAGResult(
        question=question, mode="local", linked=linked, communities_used=selected,
        nodes=nodes, rels=rels, context_text=entities_text,
    )
    # Route B cannot establish a cause. For causal questions show linked
    # document titles/concepts verbatim instead of generating a diagnosis.
    if re.search(r"原因|根因|为什么|為什麼|为何|為何|导致|導致|成因|怎[么麼]回事|\b(?:why|causes?)\b", question, re.I):
        names = list(dict.fromkeys(attrs[i]["name"] for i in ids if i in attrs))
        result.answer = "文档检索仅提供相关线索，无法据此确认故障原因。"
        if names:
            result.answer += "\n\n关联实体（按相似度）\n\n" + "\n".join(
                f"- {name[:80]}" for name in names[:3]
            )
        result.seconds = round(time.perf_counter() - t, 2)
        return result
    result.answer = llm.chat(
        LOCAL_PROMPT.format(entities=entities_text or "（未找到相关实体）", summaries=summaries or "（无）", question=question),
        think=think,
        temperature=0.1,
        max_tokens=320 if not think else None,
    )
    result.seconds = round(time.perf_counter() - t, 2)
    return result


def global_search(question: str, think: bool = False, database: str | None = None, batch: int = 6) -> GraphRAGResult:
    t = time.perf_counter()
    communities = [c for c in load_communities(database) if c.get("summary")]
    points: list[str] = []
    for i in range(0, len(communities), batch):
        summaries = "\n".join(
            f"- 社区 {c['id']}（{c.get('size') or '?'} 个实体）：{c['summary']}"
            for c in communities[i : i + batch]
        )
        out = llm.chat(MAP_PROMPT.format(summaries=summaries, question=question), max_tokens=300)
        if not out.strip().startswith("无"):
            points.append(out.strip())
    result = GraphRAGResult(question=question, mode="global", communities_used=communities)
    result.answer = llm.chat(
        REDUCE_PROMPT.format(points="\n".join(f"({i + 1}) {p}" for i, p in enumerate(points)) or "（无相关要点）", question=question),
        think=think,
        temperature=0.1,
    ) if points else "社区摘要中没有找到相关要点。可切换至 Local Search 查看实体邻域。"
    result.seconds = round(time.perf_counter() - t, 2)
    return result


# ---------------------------------------------------------------------------
# Streamlit rendering
# ---------------------------------------------------------------------------


def _render_result(res: GraphRAGResult) -> None:
    import streamlit as st
    import streamlit.components.v1 as components

    st.markdown(f"**问题：** {res.question}")
    if res.mode == "local":
        names = []
        graph, attrs = load_graph()
        for nid, score in res.linked:
            names.append(f"{attrs[nid]['name']} ({score:.2f})" if nid in attrs else nid)
        st.markdown("**第 1 步 · 问题链接到的图实体**：" + ("、".join(names) or "无"))
        if res.nodes:
            st.markdown("**第 2 步 · 实体的 1 跳邻域子图**")
            components.html(viz.pyvis_html(res.nodes, res.rels, height=420), height=440)
        with st.expander("第 3 步 · 送入大模型的上下文（实体关系 + 社区摘要）", expanded=False):
            st.text(res.context_text or "（无）")
            for c in res.communities_used:
                st.markdown(f"- 社区 {c['id']}（{c.get('size')} 个实体）：{c.get('summary', '')}")
    else:
        st.markdown(f"**第 1 步 · 对 {len(res.communities_used)} 个社区摘要逐批提炼要点，再汇总作答（Map-Reduce）**")
        with st.expander("查看参与汇总的社区摘要"):
            for c in res.communities_used:
                st.markdown(f"- 社区 {c['id']}（{c.get('size') or '?'} 个实体）：{c.get('summary', '')}")
    st.markdown("**大模型的回答**")
    st.caption(f"耗时 {res.seconds}s")
    st.markdown(res.answer)


def render_tab() -> None:
    import streamlit as st

    if not is_configured():
        st.info(
            "GraphRAG 尚未配置。请把用非结构化文档构建的 GraphRAG 数据库 `.dump` 放入 `dumps/`，"
            "运行 `scripts\\setup_neo4j.ps1` 加载，然后在 `.env` 中设置 `GRAPHRAG_DATABASE=<数据库名>` 并重建索引。"
            "（GraphRAG 不会在 Text2Cypher 使用的 `kgv1` 上运行。）"
        )
        return

    info = index_info()
    source = {"louvain": "Louvain 自动划分", "precomputed": "复用数据库中已有的社区"}.get(info.get("source"), "未建立")
    st.caption(
        f"图数据库 `{info.get('database')}` · 社区 {info.get('communities', 0)} 个（{source}）"
    )
    question = st.text_input("你的问题（中文即可）", key="graphrag_question", value="整体来看，这张知识图谱涵盖了哪些主题？")
    modes = {"Local Search（实体邻域）": ("local",), "Global Search（社区摘要汇总）": ("global",),
             "两种都运行": ("local", "global")}
    mode = st.radio("检索方式", list(modes), horizontal=True)
    st.caption("文档证据仅供参考。全局检索需逐批汇总，耗时较长。")
    run = st.button("🧩 回答", type="primary", disabled=not question.strip())
    if run:
        for key in ("graphrag_local", "graphrag_global"):
            st.session_state.pop(key, None)
    for kind in modes[mode]:
        key = "graphrag_" + kind
        label = "Local Search" if kind == "local" else "Global Search"
        if run:
            with st.spinner(f"{label} 检索中…"):
                try:
                    search = local_search if kind == "local" else global_search
                    st.session_state[key] = search(question.strip())
                except Exception:
                    st.error(f"{label} 未完成，请检查文档图谱及 Ollama 连接后重试。")
        result = st.session_state.get(key)
        if result and result.question == question.strip():
            st.markdown(f"### {label}")
            _render_result(result)
    with st.expander("🛠 索引维护"):
        st.write("社区划分、社区摘要和实体向量会缓存；图数据库变化后请重建。")
        if st.button("重建 GraphRAG 索引"):
            with st.spinner("正在重建（含大模型生成社区摘要）…"):
                info = build_index(progress=st.info)
            st.success(f"完成：{info['communities']} 个社区，{info['entities']} 个实体（来源：{info['source']}）")


def render_compare_tab() -> None:
    """Run Text2Cypher, RAG and GraphRAG on the same question and show them side by side."""
    import streamlit as st

    from . import cases, rag, text2cypher

    use_cases = cases.DB.is_file() and st.checkbox("对比时使用 Route C 脱敏候选案例", value=True)

    question = st.text_input("输入同一个问题，各方式同时作答：", key="compare_question", value="常见的故障现象有哪些？")
    with_graphrag = is_configured()
    q = question.strip()
    selection = (q, use_cases, with_graphrag)
    if st.button("🚀 运行", type="primary", disabled=not q):
        jobs = {"Text2Cypher": text2cypher.generate, "RAG": cases.answer if use_cases else rag.answer}
        if with_graphrag:
            jobs["GraphRAG"] = local_search
        results = {}
        started = time.perf_counter()
        progress = st.progress(0.0, text="正在并行检索…")
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            pending = {pool.submit(fn, q): name for name, fn in jobs.items()}
            for future in as_completed(pending):
                name = pending[future]
                try:
                    results[name] = future.result()
                except Exception:
                    results[name] = None
                progress.progress(len(results)/len(jobs), text="已结束：" + "、".join(results))
        progress.empty()
        st.session_state["comparison"] = (selection, results, time.perf_counter()-started)
    saved = st.session_state.get("comparison")
    if saved and saved[0] == selection:
        _, results, elapsed = saved
        st.caption(f"总耗时 {elapsed:.1f}s · 图谱候选关系、历史案例和文档证据均需人工核实。")
        t2c = results["Text2Cypher"]
        columns = st.columns(3 if with_graphrag else 2)
        c1, c2 = columns[0], columns[1]
        with c1:
            st.markdown("### 🔹 Text2Cypher")
            if t2c is None:
                st.warning("查询未完成，请检查 kgv1 和 Ollama 连接。")
            elif t2c.error:
                st.error(t2c.error)
            else:
                st.code(t2c.cypher, language="cypher")
                st.caption(f"{len(t2c.rows)} 行图谱记录 · 查询生成与执行 {t2c.gen_seconds + t2c.exec_seconds:.1f}s")
                if t2c.rows:
                    st.dataframe(db.rows_to_dataframe(t2c.rows), width="stretch")
                exp = t2c.explanation
                if exp:
                    st.caption(f"综合分析（{exp.seconds}s）")
                    st.markdown("🔍 **候选原因**")
                    st.markdown("\n".join(f"- {x}" for x in exp.root_causes) or "—")
                    st.markdown("🛠️ **处理参考**")
                    st.markdown("\n".join(f"- {x}" for x in exp.solutions) or "—")
        with c2:
            st.markdown("### 🔹 RAG")
            rg = results["RAG"]
            if rg is None:
                st.info("请检查所选 RAG 索引和 Ollama 连接。")
            else:
                st.caption(f"检索到 {len(rg.chunks)} 条参考 · {rg.retrieval_seconds + rg.answer_seconds:.1f}s")
                st.markdown(rg.answer)
                for chunk, score in rg.chunks:
                    if chunk.label == "case_reference":
                        with st.expander(f"{chunk.id} · {score:.3f}"):
                            st.text(chunk.text)
        if with_graphrag:
            gr = results["GraphRAG"]
            with columns[2]:
                if gr is None:
                    st.markdown("### 🔹 GraphRAG (Local)")
                    st.warning("检索未完成，请检查文档图谱及 Ollama 连接。")
                    return
                st.markdown(f"### 🔹 GraphRAG (Local)\n`{gr.seconds:.1f}s`")
                st.caption(f"链接到 {len(gr.linked)} 个实体，参考 {len(gr.communities_used)} 个社区摘要")
                st.markdown(gr.answer)
