"""Quick health check for the demo stack: Ollama models, LLM chat, embeddings, Neo4j, pyvis.

Usage (project root):  uv run python scripts/smoke_test.py
"""

from __future__ import annotations

from kgv1demo import db, llm, viz
from kgv1demo.config import EMBED_MODEL, LLM_MODEL, NEO4J_DATABASE, NEO4J_URI


def main() -> int:
    ok = True

    version = llm.version()
    models = llm.models()
    print(f"[Ollama]  {'OK ' + version if version else 'NOT RUNNING'}  models={models}")
    ok &= bool(version)
    for m in (LLM_MODEL, EMBED_MODEL):
        present = any(x.split(":")[0] == m.split(":")[0] for x in models)
        print(f"[Model]   {m}: {'present' if present else f'MISSING (run: ollama pull {m})'}")
        ok &= present

    if version:
        vectors = llm.embed(["设备故障诊断", "知识图谱"])
        print(f"[Embed]   OK  shape={vectors.shape}")
        print(f"[Chat]    {llm.chat('请只回复四个字：演示就绪', max_tokens=16)!r}")

    html = viz.pyvis_html(
        [{"id": "1", "labels": ["A"], "props": {"name": "节点一"}}, {"id": "2", "labels": ["B"], "props": {"name": "节点二"}}],
        [{"start": "1", "end": "2", "type": "REL", "props": {}}],
    )
    print(f"[pyvis]   OK  html={len(html)} chars")

    neo4j_ok = db.ping()
    print(f"[Neo4j]   {'OK' if neo4j_ok else 'NOT REACHABLE'}  {NEO4J_URI}  database={NEO4J_DATABASE}")
    if neo4j_ok:
        for d in db.list_databases():
            print(f"          - {d['name']}: {d['currentStatus']}")
        print(f"          labels in {NEO4J_DATABASE}: {db.labels()}")
    ok &= neo4j_ok

    print("\nRESULT:", "ALL OK" if ok else "SOME CHECKS FAILED (see above)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
