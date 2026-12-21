"""Build the RAG and GraphRAG indexes from the command line.

Usage (project root):  uv run python -m kgv1demo.build_index
"""

from __future__ import annotations

import time

from . import graphrag, rag


def main() -> None:
    started = time.perf_counter()
    try:
        count = rag.build_index()
        print(f"[RAG]      {count} chunks embedded and saved.")
    except rag.CorpusEmptyError as exc:
        print(f"[RAG]      skipped: {exc}")
    try:
        info = graphrag.build_index(progress=lambda msg: print(f"[GraphRAG] {msg}"))
        print(f"[GraphRAG] {info['communities']} communities ({info['source']}), {info['entities']} entities embedded.")
    except graphrag.GraphRAGNotConfiguredError as exc:
        print(f"[GraphRAG] skipped: {exc}")
    print(f"Done in {time.perf_counter() - started:.1f}s.")


if __name__ == "__main__":
    main()
