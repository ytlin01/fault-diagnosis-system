"""Run Text2Cypher over the example questions and print Cypher, row counts, errors and latency.

Usage (project root):  uv run python scripts/eval_text2cypher.py [--think] [--only 3]
"""

from __future__ import annotations

import argparse
import json
import time

from kgv1demo import text2cypher
from kgv1demo.config import NEO4J_DATABASE, PROMPTS_DIR


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--think", action="store_true", help="enable qwen3 thinking mode")
    parser.add_argument("--only", type=int, default=None, help="run only the N-th example question")
    args = parser.parse_args()

    questions = json.loads((PROMPTS_DIR / f"questions_{NEO4J_DATABASE}.json").read_text(encoding="utf-8"))
    if args.only:
        questions = [questions[args.only - 1]]

    ok = 0
    started = time.perf_counter()
    for i, q in enumerate(questions, start=1):
        print(f"\n{'=' * 78}\n[{i}] {q}")
        t = time.perf_counter()
        r = text2cypher.generate(q, think=args.think)
        print(f"--- Cypher ({r.gen_seconds}s gen, {r.exec_seconds}s exec, {len(r.attempts)} attempt(s))")
        print(r.cypher)
        for a in r.attempts[:-1]:
            print(f"    (failed attempt: {a.error})")
        if r.error:
            print(f"--- ERROR: {r.error}")
        else:
            ok += 1
            print(f"--- {len(r.rows)} rows; columns={r.keys}")
            for row in r.rows[:5]:
                print("   ", row)
            if r.explanation:
                e = r.explanation
                print(f"--- analysis ({e.seconds}s)")
                print(f"    概述: {e.summary.replace(chr(10), ' ')}")
                print(f"    根因: {e.root_causes}")
                print(f"    方案: {e.solutions}")
    print(f"\nSUMMARY: {ok}/{len(questions)} executed successfully; total {time.perf_counter() - started:.1f}s")


if __name__ == "__main__":
    main()
