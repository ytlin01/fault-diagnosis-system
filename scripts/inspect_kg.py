"""Print the schema of a graph database: labels, counts, relationship patterns, properties, samples.

Usage (project root):  uv run python scripts/inspect_kg.py [database]
"""

from __future__ import annotations

import sys

from kgv1demo import db


def main() -> None:
    database = sys.argv[1] if len(sys.argv) > 1 else None
    if not db.ping(database):
        print("Neo4j is not reachable; run scripts/setup_neo4j.ps1 first.")
        raise SystemExit(1)

    counts = db.label_counts(database)
    print("== Labels ==")
    for label, c in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {label:16s} {c:>7,d}")

    print("\n== Relationship patterns ==")
    for p in db.relationship_patterns(database):
        print(f"  ({':'.join(p['from'])})-[:{p['type']}]->({':'.join(p['to'])})  {p['count']}")

    print("\n== Properties per label (coverage, examples) ==")
    for label in counts:
        print(f"  [{label}]")
        for prop in db.property_summary(label, database):
            examples = " | ".join(str(x) for x in prop["examples"] if x)
            print(f"    {prop['k']:24s} coverage={prop['coverage']:<5} e.g. {examples[:90]}")

    print("\n== Sample nodes ==")
    for label in counts:
        for node in db.sample_nodes(label, n=2, database=database):
            print(f"  {label}: {node}")


if __name__ == "__main__":
    main()
