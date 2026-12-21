"""Project settings: connection details and model names, read from .env at the project root."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

# Neo4j (Docker container kgv1-demo-neo4j; ports avoid the 7687/7474 already in use on this machine)
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://127.0.0.1:17687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "kgv1")  # knowledge graph used by Text2Cypher
NEO4J_HTTP = os.getenv("NEO4J_HTTP", "http://127.0.0.1:17474")
# Graph database used by GraphRAG; falls back to NEO4J_DATABASE (kgv1) when empty
GRAPHRAG_DATABASE = os.getenv("GRAPHRAG_DATABASE", "")

# Ollama
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:8b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")

INDEX_DIR = PROJECT_ROOT / "index"
PROMPTS_DIR = PROJECT_ROOT / "prompts"
CORPUS_DIR = PROJECT_ROOT / "corpus"  # historical documents for RAG (drop files here)
for _dir in (INDEX_DIR, PROMPTS_DIR, CORPUS_DIR):
    _dir.mkdir(exist_ok=True)
