"""Check the configured demo databases and local models before opening Streamlit."""
import time

from neo4j.exceptions import ServiceUnavailable, SessionExpired

from kgv1demo import cases, db, llm
from kgv1demo.config import EMBED_MODEL, GRAPHRAG_DATABASE, LLM_MODEL, NEO4J_DATABASE


def main():
    models = set(llm.models())
    for model in (EMBED_MODEL, LLM_MODEL):
        if model not in models and model + ":latest" not in models:
            raise SystemExit(f"Ollama model unavailable: {model}. Check ollama list.")
    if cases.DB.exists():
        with cases.connect() as conn:
            meta = cases.manifest(conn)
        if cases.MODEL not in models or "qwen3:8b" not in models or meta["model"] != cases.model_id():
            raise SystemExit("Check Route C models and embedding digest before running the demo.")
    names = [NEO4J_DATABASE]
    if GRAPHRAG_DATABASE:
        if GRAPHRAG_DATABASE.lower() == NEO4J_DATABASE.lower():
            raise SystemExit("Configure a separate document graph for GraphRAG.")
        names.append(GRAPHRAG_DATABASE)
    else:
        print("GraphRAG disabled: GRAPHRAG_DATABASE unset.")
    pending = set(names)
    started = set()
    deadline = time.monotonic() + 120
    while pending and time.monotonic() < deadline:
        try:
            states = {r["name"]: r["currentStatus"] for r in db.list_databases()}
            for name in sorted(pending):
                state = states.get(name.lower())
                if state is None:
                    raise SystemExit(f"Database {name} missing. See the README import instructions.")
                if state == "offline" and name not in started:
                    with db.driver().session(database="system") as session:
                        session.run("START DATABASE $name", name=name).consume()
                    started.add(name)
                if state == "online" and db.ping(name):
                    pending.remove(name)
                    print(f"Neo4j ready: {name}")
        except (ServiceUnavailable, SessionExpired):
            pass  # Docker may still be starting Neo4j.
        if pending:
            time.sleep(2)
    if pending:
        raise SystemExit("Databases unavailable: " + ", ".join(sorted(pending)))


if __name__ == "__main__":
    main()
