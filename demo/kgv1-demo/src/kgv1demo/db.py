"""Neo4j connection, read-only execution, and schema introspection."""

from __future__ import annotations

from functools import lru_cache

import pandas as pd
from neo4j import GraphDatabase

from .config import NEO4J_DATABASE, NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER


@lru_cache(maxsize=None)
def driver():
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


def ping(database: str | None = None) -> bool:
    try:
        run("RETURN 1", database=database)
        return True
    except Exception:  # noqa: BLE001
        return False


def run(query: str, params: dict | None = None, database: str | None = None):
    """Run Cypher in read-only mode; returns (rows, keys) where rows is a list[dict]."""
    with driver().session(database=database or NEO4J_DATABASE, default_access_mode="READ") as session:
        result = session.run(query, **(params or {}))
        rows = [record.data() for record in result]
        return rows, list(result.keys())


def run_graph(query: str, params: dict | None = None, database: str | None = None):
    """Run read-only and additionally return the nodes/relationships needed for visualization."""
    with driver().session(database=database or NEO4J_DATABASE, default_access_mode="READ") as session:
        result = session.run(query, **(params or {}))
        rows = [record.data() for record in result]
        keys = list(result.keys())
        graph = result.graph()
        nodes = [
            {"id": n.element_id, "labels": list(n.labels), "props": dict(n)} for n in graph.nodes
        ]
        rels = [
            {
                "id": r.element_id,
                "start": r.start_node.element_id,
                "end": r.end_node.element_id,
                "type": r.type,
                "props": dict(r),
            }
            for r in graph.relationships
        ]
    return rows, keys, nodes, rels


def list_databases() -> list[dict]:
    rows, _ = run(
        "SHOW DATABASES YIELD name, currentStatus, default RETURN name, currentStatus, default ORDER BY name",
        database="system",
    )
    return rows


def induced_edges(ids: list[str], database: str | None = None, limit: int = 300) -> list[dict]:
    """Relationships among the given node ids (used to draw edges when a query returns only nodes)."""
    q = """
    MATCH (a)-[r]->(b)
    WHERE elementId(a) IN $ids AND elementId(b) IN $ids
    RETURN a, r, b
    LIMIT $limit
    """
    _, _, _, rels = run_graph(q, {"ids": ids, "limit": limit}, database=database)
    return rels


def rows_to_dataframe(rows: list[dict]) -> pd.DataFrame:
    """Convert query rows into a DataFrame suitable for Streamlit (complex types become strings)."""

    def _plain(v):
        if v is None or isinstance(v, (int, float, str, bool)):
            return v
        if isinstance(v, (list, tuple)):
            return ", ".join(str(x) for x in v)
        return str(v)

    return pd.DataFrame([{k: _plain(v) for k, v in r.items()} for r in rows])


# ---------------------------------------------------------------------------
# Schema introspection
# ---------------------------------------------------------------------------


def labels(database: str | None = None) -> list[str]:
    rows, _ = run("CALL db.labels() YIELD label RETURN label ORDER BY label", database=database)
    return [r["label"] for r in rows]


def label_counts(database: str | None = None) -> dict[str, int]:
    out: dict[str, int] = {}
    for lb in labels(database):
        rows, _ = run(f"MATCH (n:`{lb}`) RETURN count(n) AS c", database=database)
        out[lb] = int(rows[0]["c"])
    return out


def relationship_patterns(database: str | None = None) -> list[dict]:
    """Return [{type, from, to, count}] (from/to are label lists)."""
    q = """
    MATCH (a)-[r]->(b)
    RETURN type(r) AS type, labels(a) AS from, labels(b) AS to, count(*) AS count
    ORDER BY count DESC
    """
    rows, _ = run(q, database=database)
    return rows


def property_summary(label: str, database: str | None = None, sample: int = 300) -> list[dict]:
    """Per property key: sampled coverage and example values."""
    q = f"""
    MATCH (n:`{label}`)
    WITH n LIMIT {sample}
    WITH collect(n) AS sampled
    UNWIND sampled AS n
    UNWIND keys(n) AS k
    WITH count(DISTINCT n) AS total, k,
         CASE
           WHEN n[k] IS :: STRING OR n[k] IS :: INTEGER OR n[k] IS :: FLOAT OR n[k] IS :: BOOLEAN
             THEN substring(toString(n[k]), 0, 60)
           WHEN n[k] IS :: LIST<STRING>
             THEN substring(reduce(s = '', x IN n[k] | s + x + ' / '), 0, 60)
           ELSE '<' + toString(type(n[k])) + '>'
         END AS v
    RETURN k, total, count(*) AS n, collect(DISTINCT v)[0..2] AS examples
    ORDER BY n DESC
    """
    rows, _ = run(q, database=database)
    for r in rows:
        r["coverage"] = round(r["n"] / r["total"], 2) if r["total"] else 0.0
    return rows


@lru_cache(maxsize=8)
def schema_text(database: str | None = None) -> str:
    """Build a compact schema description for the LLM (labels, properties, relationship patterns)."""
    database = database or NEO4J_DATABASE
    counts = label_counts(database)
    lines = ["节点标签（数量）及其属性（覆盖率，示例值）："]
    for lb, c in counts.items():
        props = property_summary(lb, database)
        if not props:
            lines.append(f"- {lb} ({c})")
            continue
        parts = [
            f"{p['k']} ({p['coverage']}; 示例: {' | '.join(str(x) for x in p['examples'] if x)})"
            for p in props
        ]
        lines.append(f"- {lb} ({c}): " + "; ".join(parts))
    lines.append("")
    lines.append("关系模式 ((起点标签)-[:关系类型]->(终点标签)，数量)：")
    for p in relationship_patterns(database):
        lines.append(f"- ({':'.join(p['from'])})-[:{p['type']}]->({':'.join(p['to'])}) ({p['count']})")
    return "\n".join(lines)


def sample_nodes(label: str, n: int = 5, database: str | None = None) -> list[dict]:
    rows, _ = run(f"MATCH (m:`{label}`) RETURN m LIMIT {n}", database=database)
    return [r["m"] for r in rows]
