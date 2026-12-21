"""Ollama client helpers: chat (qwen3:8b) and embeddings (bge-m3)."""

from __future__ import annotations

import os
import re
import time
from functools import lru_cache

import numpy as np


def _sanitize_no_proxy() -> None:
    """Make localhost HTTP calls immune to shell proxy configuration.

    Proxy tools often export ``NO_PROXY=localhost,127.0.0.1,::1,[::1]``; recent httpx versions
    fail to parse ``[::1]`` and raise ``InvalidURL`` when the ollama client is created. Shells
    (especially Git Bash profiles) may also export HTTP(S)_PROXY / ALL_PROXY without a matching
    NO_PROXY, routing localhost traffic into a proxy that may not even be running. This app
    only ever talks to localhost (Ollama on 11434; Neo4j speaks Bolt), so every proxy variable
    is dropped and the NO_PROXY entry list is cleaned of bracketed IPv6 items.
    """
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        os.environ.pop(key, None)
    for key in ("NO_PROXY", "no_proxy"):
        value = os.environ.get(key)
        if not value:
            continue
        kept = [
            item.strip()
            for item in value.split(",")
            if item.strip() and "[" not in item and not item.strip().startswith("::")
        ]
        os.environ[key] = ",".join(kept)


_sanitize_no_proxy()

import ollama  # noqa: E402  (must come after the NO_PROXY cleanup)

from .config import EMBED_MODEL, LLM_MODEL, OLLAMA_HOST  # noqa: E402

_THINK_RE = re.compile(r"<think>.*?</think>", re.S)
_CODE_RE = re.compile(r"```[\w-]*\s*\n(.*?)```", re.S)


@lru_cache(maxsize=None)
def _client() -> ollama.Client:
    # trust_env=False: Ollama is local, so ignore proxy configuration from BOTH the shell environment
    # and the Windows system proxy (registry). A system proxy answers localhost calls with 502.
    return ollama.Client(host=OLLAMA_HOST, trust_env=False, timeout=120)


def infer(call, **kwargs):
    """Retry once if a local model worker exits while serving a request."""
    try:
        return call(**kwargs)
    except ollama.ResponseError as exc:
        if "process has terminated" not in str(exc).lower():
            raise
        time.sleep(1)
        return call(**kwargs)


def version() -> str | None:
    """Server version via GET /api/version (the 0.6.x client no longer exposes a helper)."""
    try:
        import httpx

        # trust_env=False: never route the localhost probe through a shell-configured proxy
        return httpx.get(f"{OLLAMA_HOST.rstrip('/')}/api/version", timeout=5, trust_env=False).json().get("version")
    except Exception:  # noqa: BLE001
        return None


def models() -> list[str]:
    try:
        return [m.model for m in _client().list().models]
    except Exception:  # noqa: BLE001
        return []


def chat(
    prompt: str,
    system: str | None = None,
    think: bool = False,
    temperature: float = 0.0,
    model: str | None = None,
    max_tokens: int | None = None,
) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    options: dict = {"temperature": temperature}
    if max_tokens:
        options["num_predict"] = max_tokens
    resp = infer(_client().chat, model=model or LLM_MODEL, messages=messages, think=think, options=options)
    text = (resp["message"]["content"] or "").strip()
    # Safety net in case a model emits <think> blocks despite think=False
    return _THINK_RE.sub("", text).strip()


def extract_code(text: str) -> str:
    """Return the first fenced code block, or the text unchanged if there is none."""
    m = _CODE_RE.search(text)
    return (m.group(1) if m else text).strip()


def embed(texts: list[str], model: str | None = None, batch: int = 16) -> np.ndarray:
    vectors: list[list[float]] = []
    for i in range(0, len(texts), batch):
        resp = infer(_client().embed, model=model or EMBED_MODEL, input=texts[i : i + batch])
        vectors.extend(resp["embeddings"])
    return np.asarray(vectors, dtype=np.float32)


def normalize(mat: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


def top_k(question_vec: np.ndarray, mat: np.ndarray, k: int = 5) -> list[tuple[int, float]]:
    """Cosine-similarity top-k; returns [(index, score)]."""
    sims = normalize(mat) @ normalize(question_vec.reshape(1, -1))[0]
    idx = np.argsort(-sims)[:k]
    return [(int(i), float(sims[i])) for i in idx]
