"""Generate the three explanatory notebooks under notebooks/ (Chinese prose, English code comments).

Usage (project root):  uv run python scripts/make_notebooks.py
"""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks"


def build(cells: list[tuple[str, str]], title: str) -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    nb.cells = [
        nbf.v4.new_markdown_cell(f"# {title}\n\n本 notebook 由 `scripts/make_notebooks.py` 生成，可自由修改。")
    ]
    for kind, src in cells:
        nb.cells.append(nbf.v4.new_markdown_cell(src) if kind == "md" else nbf.v4.new_code_cell(src))
    nb.metadata["kernelspec"] = {"display_name": ".venv", "language": "python", "name": "python3"}
    nb.metadata["language_info"] = {"name": "python"}
    return nb


EXPLORE = [
    ("md", "## 1. 连接 Neo4j\n\n演示用数据库运行在 Docker 容器中（端口见 `.env`），与电脑上已有的 Neo4j 互不干扰。"),
    ("code", "from kgv1demo import db\nfrom kgv1demo.config import NEO4J_URI, NEO4J_DATABASE\n\n"
             "print('连接:', NEO4J_URI, '| 数据库:', NEO4J_DATABASE, '| 可用:', db.ping())"),
    ("md", "## 2. 有哪些数据库"),
    ("code", "for d in db.list_databases():\n    print(f\"{d['name']:20s} {d['currentStatus']}\")"),
    ("md", "## 3. 节点标签与数量\n\n这就是 Text2Cypher 提示词里交给大模型“读懂”的 Schema 的一部分。"),
    ("code", "counts = db.label_counts()\nfor label, c in sorted(counts.items(), key=lambda kv: -kv[1]):\n"
             "    print(f\"{label:30s} {c:>7,d}\")"),
    ("md", "## 4. 关系模式\n\n每一条表示 `(起点标签)-[:关系类型]->(终点标签)` 及其数量。"),
    ("code", "import pandas as pd\npd.DataFrame(db.relationship_patterns()).rename(\n"
             "    columns={'type': '关系类型', 'from': '起点标签', 'to': '终点标签', 'count': '数量'}\n)"),
    ("md", "## 5. 看几个具体节点\n\n修改 `label` 可以查看其它类型。"),
    ("code", "label = sorted(counts, key=counts.get, reverse=True)[0]\nprint('标签:', label)\n"
             "for node in db.sample_nodes(label, n=3):\n    print(node)"),
    ("md", "## 6. 给大模型看的 Schema 文本\n\nText2Cypher 每次提问都会把这段 Schema 放进提示词。"),
    ("code", "print(db.schema_text()[:3000])"),
]

BUILD = [
    ("md", "## 1. RAG 语料：读取历史文件并切分文本块\n\n把历史文件（SOP、错误代码表、维修记录等）放在项目的 `corpus/` 目录；"
           "每个文件会被读取并切分成约 500 字的文本块，作为 RAG 的检索单元。"),
    ("code", "from kgv1demo import rag\ntry:\n    chunks = rag.build_corpus()\n"
             "    print(f'共 {len(chunks)} 个文本块，示例：\\n{chunks[0].text[:300]}')\n"
             "except rag.CorpusEmptyError as exc:\n    chunks = []\n    print(exc)"),
    ("md", "## 2. Embedding：文本变成向量\n\n用 Ollama 的 `bge-m3` 模型把文本转成 1024 维向量；语义相近的文本向量夹角更小（余弦相似度更高）。"),
    ("code", "from kgv1demo import llm\nvecs = llm.embed(['设备故障应该如何处理？', '历史文件示例文本', '知识图谱'])\n"
             "print('向量形状:', vecs.shape)\nsims = llm.normalize(vecs) @ llm.normalize(vecs)[0]\n"
             "print('与问题的余弦相似度:', sims[1:].round(3))"),
    ("md", "## 3. 建立 RAG 与 GraphRAG 索引\n\n- RAG：全部文本块向量化并保存。\n- GraphRAG：**只在 `.env` 的 `GRAPHRAG_DATABASE` 指定的文档图谱上运行**（不会使用 Text2Cypher 的 `kgv1`）；配置后用 Louvain 算法划分社区，再让大模型为每个社区写摘要，并为所有实体名建立向量索引。"),
    ("code", "from kgv1demo import graphrag\ntry:\n    print('RAG 索引文本块数:', rag.build_index())\n"
             "except rag.CorpusEmptyError as exc:\n    print('RAG 跳过:', exc)\n"
             "try:\n    info = graphrag.build_index(progress=print)\n    print(info)\n"
             "except graphrag.GraphRAGNotConfiguredError as exc:\n    print('GraphRAG 跳过:', exc)"),
    ("md", "## 4. 看看社区摘要\n\n社区是图中联系紧密的一组实体；摘要由大模型生成，是 GraphRAG 回答“全局性问题”的基础。"),
    ("code", "try:\n    for c in graphrag.load_communities()[:8]:\n"
             "        print(f\"[社区 {c['id']}] {c.get('size')} 个实体，类型 {c.get('labels')}\\n  {c.get('summary')}\\n\")\n"
             "except graphrag.GraphRAGNotConfiguredError as exc:\n    print('GraphRAG 跳过:', exc)"),
]

COMPARE = [
    ("md", "## 同一个问题，三种方式\n\n修改 `question` 后依次运行下面几个单元格，对比答案来源与耗时。"),
    ("code", "question = '常见的故障现象有哪些？'\nprint(question)"),
    ("md", "### 方式一：Text2Cypher\n\n大模型生成 Cypher → 图数据库执行。答案是数据库里的精确事实。"
           "第 3 步再让大模型**只基于查询结果**综合出“建议根因 / 建议解决方案”。"),
    ("code", "from kgv1demo import text2cypher, db\nr = text2cypher.generate(question)\nprint(r.cypher)\n"
             "print(f'生成 {r.gen_seconds}s，执行 {r.exec_seconds}s，返回 {len(r.rows)} 行')\n"
             "db.rows_to_dataframe(r.rows).head(20)"),
    ("md", "**第 3 步：综合分析（建议根因与解决方案）**——由大模型基于上面的查询结果生成，有依据、不编造。"),
    ("code", "if r.explanation:\n    e = r.explanation\n    print('概述:', e.summary)\n"
             "    print('建议根因:'); [print('  -', x) for x in e.root_causes]\n"
             "    print('建议解决方案:'); [print('  -', x) for x in e.solutions]\n"
             "else:\n    print('（查询失败或无结果，未生成分析）')"),
    ("md", "### 方式二：RAG\n\n向量检索最相关的文本块，再让大模型据此作答，并标注引用。"),
    ("code", "from kgv1demo import rag\ntry:\n    res = rag.answer(question)\n"
             "    for i, (c, s) in enumerate(res.chunks, 1):\n        print(f'[{i}] 相似度 {s:.3f}  来源 {c.source}')\n"
             "    print('\\n回答：\\n', res.answer)\nexcept rag.CorpusEmptyError as exc:\n    print('RAG 语料尚未就绪:', exc)"),
    ("md", "### 方式三：GraphRAG（Local Search）\n\n先把问题链接到图中的实体，再收集实体邻域和相关社区摘要，交给大模型作答。需要在 `.env` 中配置 `GRAPHRAG_DATABASE`（文档构建的图谱，不是 `kgv1`）。"),
    ("code", "from kgv1demo import graphrag\ntry:\n    g = graphrag.local_search(question)\n"
             "    print('链接到的实体:', [n for n, _ in g.linked], f'耗时 {g.seconds}s\\n')\n    print(g.answer)\n"
             "except graphrag.GraphRAGNotConfiguredError as exc:\n    print('GraphRAG 尚未配置:', exc)"),
    ("md", "### 方式三（续）：GraphRAG（Global Search）\n\n对所有社区摘要逐批提炼要点，再汇总作答，适合“整体/总结”类问题。"),
    ("code", "try:\n    g2 = graphrag.global_search(question)\n"
             "    print(f'参考社区数: {len(g2.communities_used)}，耗时 {g2.seconds}s\\n')\n    print(g2.answer)\n"
             "except graphrag.GraphRAGNotConfiguredError as exc:\n    print('GraphRAG 尚未配置:', exc)"),
    ("md", "## 小结\n\n| 方式 | 答案来源 | 擅长 |\n|---|---|---|\n| Text2Cypher | 图数据库中的精确事实 | 精确查找、统计、多跳关系 |\n"
           "| RAG | 检索到的文本块 | 描述、原因、处理方法 |\n| GraphRAG | 实体邻域 + 社区摘要 | 全局总结、跨文档关联 |"),
]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    notebooks = {
        "01_探索kgv1知识图谱.ipynb": (EXPLORE, "探索 kgv1 知识图谱"),
        "02_构建RAG与GraphRAG索引.ipynb": (BUILD, "构建 RAG 与 GraphRAG 索引"),
        "03_三种问答方式对比.ipynb": (COMPARE, "Text2Cypher / RAG / GraphRAG 三种问答方式对比"),
    }
    for name, (cells, title) in notebooks.items():
        nbf.write(build(cells, title), str(OUT / name))
        print(f"wrote {OUT / name}")


if __name__ == "__main__":
    main()
