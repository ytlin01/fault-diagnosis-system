"""Streamlit UI (Chinese) for the Text2Cypher / RAG / GraphRAG demo.

Run from the project root:  uv run streamlit run app.py
"""

from __future__ import annotations

import json

import streamlit as st
import streamlit.components.v1 as components

from kgv1demo import db, llm, text2cypher, viz
from kgv1demo.config import EMBED_MODEL, LLM_MODEL, NEO4J_DATABASE, NEO4J_HTTP, PROMPTS_DIR, GRAPHRAG_DATABASE

st.set_page_config(page_title="知识图谱智能问答演示", page_icon="🧠", layout="wide")

FALLBACK_QUESTIONS = [
    "图里有哪些类型的节点？各有多少个？",
    "列出 20 个节点及其属性",
    "关系数量最多的前 10 种关系是什么？",
]


@st.cache_data(show_spinner=False)
def load_questions(database: str) -> list[str]:
    path = PROMPTS_DIR / f"questions_{database}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return FALLBACK_QUESTIONS


def _bullets(items: list[str]) -> None:
    st.markdown("\n".join(f"- {item}" for item in items) or "—")


def render_result(result: text2cypher.Text2CypherResult) -> None:
    """Show generated Cypher, the self-correction trail, result table + subgraph, and the grounded analysis."""
    st.markdown("**第 1 步 · 大模型生成的 Cypher**")
    st.code(result.cypher, language="cypher")
    for i, attempt in enumerate(result.attempts[:-1], start=1):
        with st.expander(f"⚠️ 第 {i} 次尝试未通过校验：{attempt.error}（模型已自动修正）"):
            st.code(attempt.cypher, language="cypher")
    if result.error:
        st.error(f"执行失败：{result.error}")
        return
    st.markdown("**第 2 步 · 图数据库返回的结果**")
    st.caption(
        f"生成耗时 {result.gen_seconds}s · 执行耗时 {result.exec_seconds}s · 返回 {len(result.rows)} 行"
    )
    # Node-valued columns (returned for the subgraph) are dropped from the table; they print as raw dicts
    table_rows = [{k: v for k, v in row.items() if not isinstance(v, dict)} for row in result.rows]
    scalar_keys = [k for k in result.keys if not any(isinstance(r.get(k), dict) for r in result.rows)]
    if scalar_keys:
        if len(scalar_keys) < len(result.keys):
            st.caption("（节点列已省略，见下方子图）")
        st.dataframe(db.rows_to_dataframe(table_rows), width="stretch")
    else:
        st.caption("该查询只返回了图节点，结果见下方子图。")
    if result.nodes:
        st.markdown(
            f"**结果对应的关系子图**（{len(result.nodes)} 个节点、{len(result.rels)} 条关系；悬停查看属性，可拖拽）"
        )
        components.html(viz.pyvis_html(result.nodes, result.rels), height=520)

    exp = result.explanation
    if exp:
        st.markdown("**第 3 步 · 大模型归纳图谱记录**")
        st.caption(f"生成耗时 {exp.seconds}s · 请对照查询结果核实，候选关系未经现场确认。")
        if exp.summary:
            st.markdown(exp.summary)
        left, right = st.columns(2)
        with left:
            st.markdown("##### 🔍 候选原因")
            _bullets(exp.root_causes)
        with right:
            st.markdown("##### 🛠️ 处理参考")
            _bullets(exp.solutions)
        with st.expander("查看依据（引用的结果行与关系）"):
            _bullets(exp.evidence)


# ---------------------------------------------------------------------------
# Sidebar: connection status and settings
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("🧠 知识图谱问答演示")
    st.caption(f"Text2Cypher · RAG · GraphRAG\nLLM: {LLM_MODEL} · Embedding: {EMBED_MODEL}")
    if st.button("🔄 重新检测连接"):
        st.cache_resource.clear()
        st.rerun()
    neo4j_ok = db.ping()
    graph_ok = bool(GRAPHRAG_DATABASE) and db.ping(GRAPHRAG_DATABASE)
    if GRAPHRAG_DATABASE:
        st.markdown(f"- 文档图谱 `{GRAPHRAG_DATABASE}`：{'✅ 已连接' if graph_ok else '❌ 未连接'}")
    ollama_ver = llm.version()
    st.markdown(f"- Neo4j 数据库 `{NEO4J_DATABASE}`：{'✅ 已连接' if neo4j_ok else '❌ 未连接'}")
    st.markdown(f"- Ollama：{'✅ ' + ollama_ver if ollama_ver else '❌ 未连接'}")
    st.markdown(f"- [打开 Neo4j Browser]({NEO4J_HTTP})（neo4j / 见 .env）")
    st.divider()
    think = st.toggle("启用深度思考（更准但更慢）", value=False)
    st.caption("深度思考会让 qwen3 先推理再输出 Cypher，演示时建议关闭以获得更快响应。")

tab_t2c, tab_rag, tab_graphrag, tab_compare = st.tabs(
    ["1️⃣ Text2Cypher", "2️⃣ RAG", "3️⃣ GraphRAG", "4️⃣ 三种方式对比"]
)

# ---------------------------------------------------------------------------
# Tab 1: Text2Cypher
# ---------------------------------------------------------------------------
with tab_t2c:
    st.subheader("自然语言 → Cypher → 图数据库查询")
    with st.expander("🔎 原理说明"):
        st.markdown(
            "Text2Cypher 先让大模型“读懂”知识图谱的 Schema（有哪些节点标签、关系类型、属性），"
            "再把业务问题翻译成 Neo4j 的查询语言 **Cypher**，交给图数据库执行。"
            "查询结果展示图谱中已有的记录，适合查找、统计和多跳关系问题。"
            "第 3 步由模型归纳候选原因和处理参考，需要人工核实。"
        )
    if not neo4j_ok:
        st.warning("Neo4j 未连接：请先启动 Docker Desktop，然后运行 scripts\\setup_neo4j.ps1。")
    questions = load_questions(NEO4J_DATABASE)
    picked = st.selectbox("选择一个示例问题，或在下方自行输入：", ["（自定义）"] + questions, key="t2c_example")
    # Copy the chosen example into the question box (only when the selection actually changes)
    if picked != "（自定义）" and st.session_state.get("t2c_last_example") != picked:
        st.session_state["t2c_question"] = picked
        st.session_state["t2c_last_example"] = picked
    question = st.text_input("你的问题（中文即可）", value="", key="t2c_question", placeholder="例如：图里有哪些类型的节点？")
    if st.button("⚡ 生成并执行", type="primary", disabled=not (neo4j_ok and question.strip())):
        with st.spinner("正在生成 Cypher、执行查询并分析结果 …"):
            st.session_state["t2c_result"] = text2cypher.generate(question.strip(), think=think)
    if "t2c_result" in st.session_state:
        result = st.session_state["t2c_result"]
        st.markdown(f"**问题：** {result.question}")
        render_result(result)

# ---------------------------------------------------------------------------
# Tab 2: RAG
# ---------------------------------------------------------------------------
with tab_rag:
    from kgv1demo import cases

    st.subheader("检索增强生成（向量检索 + 大模型）")
    if cases.DB.is_file():
        mode = st.radio("检索来源", ["历史案例 · Route C", "文档语料"], horizontal=True)
        if mode == "历史案例 · Route C":
            cases.render()
    else:
        mode = "文档语料"
    if mode == "文档语料":
        from kgv1demo import rag
        rag.render_tab()

# ---------------------------------------------------------------------------
# Tab 3: GraphRAG
# ---------------------------------------------------------------------------
with tab_graphrag:
    st.subheader("GraphRAG（社区摘要 + 子图检索）")
    with st.expander("🔎 原理说明"):
        st.markdown(
            "GraphRAG 先用大模型从非结构化文档中抽取实体与关系构建知识图谱，再对图做社区划分并为每个社区生成摘要。"
            "提问时通过 **Local Search**（实体邻域 + 相关社区摘要）或 **Global Search**（社区摘要逐批归纳）作答，"
            "擅长“全局性、总结性”的问题。"
        )
    try:
        from kgv1demo import graphrag
    except ImportError:
        st.info("GraphRAG 模块尚未接入。")
    else:
        graphrag.render_tab()

# ---------------------------------------------------------------------------
# Tab 4: Side-by-side comparison
# ---------------------------------------------------------------------------
with tab_compare:
    st.subheader("同一个问题，三种方式各显身手")
    st.markdown(
        "| 方式 | 数据来源 | 适合的问题 |\n|---|---|---|\n"
        "| Text2Cypher | 结构化知识图谱 kgv1（候选关系） | 精确查找、统计、多跳关系 |\n"
        "| RAG | 历史案例或文档向量检索 | 相似案例、文档引用 |\n"
        "| GraphRAG | 文档构建的实体图 + 社区摘要（需配置 GRAPHRAG_DATABASE） | 全局总结、跨文档关联 |"
    )
    try:
        from kgv1demo import rag, graphrag  # noqa: F401
    except ImportError:
        st.info("RAG / GraphRAG 模块接入后即可进行对比。")
    else:
        graphrag.render_compare_tab()
