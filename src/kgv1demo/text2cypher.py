"""Text2Cypher: natural language -> Cypher -> validate -> execute -> (self-correct on error) -> grounded analysis."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from neo4j.exceptions import Neo4jError

from . import db, llm
from .config import NEO4J_DATABASE, PROMPTS_DIR

# Prompt content stays Chinese: the demo UI, data and questions are Chinese.
SYSTEM = "你是一位精通 Neo4j Cypher 的数据工程师，负责把业务人员的自然语言问题准确地翻译成 Cypher 查询。"

RULES = """规则：
1. 只输出一条 Cypher 查询，放在 ```cypher 代码块里，不要输出任何解释或多余文字。
2. 只能使用下方 Schema 中列出的节点标签、关系类型和属性名，不得臆造。
3. 对名称、描述等文本做匹配时优先使用 CONTAINS（可配合 toLower），避免精确等于导致查不到。
4. 返回明细列表的查询必须加 LIMIT（默认 25）；count 等聚合统计查询不需要。
5. RETURN 中的列请使用中文别名并用反引号包裹，例如 RETURN n.name AS `设备名称`，便于业务人员阅读。
6. 禁止任何写操作或管理命令（CREATE/MERGE/DELETE/SET/REMOVE/DROP/LOAD/CALL/USE）。
7. 属性值的格式参考示例值；不要假设 Schema 中不存在的属性。
8. 图中可能存在名称相同的重复节点；返回明细列表时请用 DISTINCT 去重（做数量统计时除外）。
9. 对于“故障→原因→解决方法”“组件→故障”这类关系问题，除了中文别名的属性列，还要把涉及的节点变量本身一并 RETURN（例如 RETURN f.name AS `故障`, c.description AS `原因`, f, c, a），以便绘制关系子图；纯统计查询不需要。"""

# Write/admin keywords (defense in depth; sessions are read-only anyway)
_WRITE_RE = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|LOAD\s+CSV|CALL|USE|FOREACH|INSERT|REPLACE|GRANT|DENY)\b",
    re.I,
)
# String literals are removed before the keyword check so values like 'SET UP' don't trigger it
_LITERAL_RE = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")
_AGG_RE = re.compile(r"\b(count|collect|sum|avg|min|max)\s*\(", re.I)


@dataclass
class Attempt:
    cypher: str
    error: str | None = None
    seconds: float = 0.0


@dataclass
class Explanation:
    """Grounded analysis of a query result: summary, suggested root causes, solutions, evidence."""

    summary: str = ""
    root_causes: list[str] = field(default_factory=list)
    solutions: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    raw: str = ""
    seconds: float = 0.0


@dataclass
class Text2CypherResult:
    question: str
    cypher: str
    rows: list[dict] = field(default_factory=list)
    keys: list[str] = field(default_factory=list)
    nodes: list[dict] = field(default_factory=list)
    rels: list[dict] = field(default_factory=list)
    attempts: list[Attempt] = field(default_factory=list)
    error: str | None = None
    gen_seconds: float = 0.0
    exec_seconds: float = 0.0
    explanation: Explanation | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


def load_examples(database: str | None = None) -> list[dict]:
    """Load few-shot examples for the database from prompts/fewshot_<db>.json (list of {q, cypher})."""
    path = PROMPTS_DIR / f"fewshot_{database or NEO4J_DATABASE}.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def build_prompt(
    question: str,
    database: str | None = None,
    previous: str | None = None,
    error: str | None = None,
) -> str:
    parts = [db.schema_text(database or NEO4J_DATABASE), ""]
    examples = load_examples(database)
    if examples:
        parts.append("参考示例：")
        for ex in examples:
            parts.append(f"问题: {ex['q']}\nCypher:\n```cypher\n{ex['cypher']}\n```")
        parts.append("")
    if previous and error:
        parts.append(
            f"你上一次生成的 Cypher：\n```cypher\n{previous}\n```\n在 Neo4j 中执行时报错：\n{error}\n"
            "请修正并重新输出完整的 Cypher。\n"
        )
    parts.append(f"用户问题：{question}\n请输出 Cypher：")
    return "\n".join(parts)


def forbidden_reason(cypher: str) -> str | None:
    """Reject write/admin clauses with a human-readable reason, or return None if clean."""
    m = _WRITE_RE.search(_LITERAL_RE.sub("''", cypher))
    return f"查询包含不允许的子句 {m.group(1)}" if m else None


def ensure_limit(cypher: str, default: int = 25) -> str:
    """Append a LIMIT to list queries that lack one; aggregations are left alone."""
    q = cypher.strip().rstrip(";")
    if re.search(r"\blimit\b", q, re.I) or _AGG_RE.search(q):
        return q
    return f"{q}\nLIMIT {default}"


def explain_error(cypher: str, database: str | None = None) -> str | None:
    """Syntax/type pre-check with EXPLAIN; the query is not actually executed."""
    try:
        db.run(f"EXPLAIN {cypher}", database=database)
        return None
    except Neo4jError as e:
        return e.message


def generate(
    question: str,
    think: bool = False,
    database: str | None = None,
    max_retries: int = 2,
    explain_result: bool = True,
) -> Text2CypherResult:
    t0 = time.perf_counter()
    prompt = build_prompt(question, database)
    attempts: list[Attempt] = []
    cypher, last_error = "", None
    for _ in range(max_retries + 1):
        t = time.perf_counter()
        raw = llm.chat(prompt, system=SYSTEM + "\n\n" + RULES, think=think)
        cypher = llm.extract_code(raw)
        attempt = Attempt(cypher=cypher, seconds=round(time.perf_counter() - t, 2))
        attempts.append(attempt)
        # Static checks first (forbidden clauses, EXPLAIN), then the real execution
        err = forbidden_reason(cypher) or explain_error(cypher, database)
        final, rows, keys, nodes, rels, exec_seconds = cypher, [], [], [], [], 0.0
        if err is None:
            final = ensure_limit(cypher)
            t_exec = time.perf_counter()
            try:
                rows, keys, nodes, rels = db.run_graph(final, database=database)
                # Queries usually return nodes without relationship variables; fetch edges among them
                if nodes and not rels:
                    rels = db.induced_edges([n["id"] for n in nodes], database=database)
                exec_seconds = round(time.perf_counter() - t_exec, 3)
            except Neo4jError as e:
                err = e.message
        if err is None:
            last_error = None
            break
        # Feed the error back so the model can repair its own query
        attempt.error = err
        last_error = err
        prompt = build_prompt(question, database, previous=cypher, error=err)
    gen_seconds = round(time.perf_counter() - t0 - exec_seconds, 2)
    if last_error:
        return Text2CypherResult(
            question=question, cypher=cypher, attempts=attempts, error=last_error, gen_seconds=gen_seconds
        )
    result = Text2CypherResult(
        question=question,
        cypher=final,
        rows=rows,
        keys=keys,
        nodes=nodes,
        rels=rels,
        attempts=attempts,
        gen_seconds=gen_seconds,
        exec_seconds=exec_seconds,
    )
    # Step 3: grounded analysis of the result (suggested root causes / solutions)
    if explain_result and rows:
        result.explanation = explain(question, result, think=think)
    return result


# ---------------------------------------------------------------------------
# Step 3: natural-language analysis of the result (suggested root causes / solutions)
# ---------------------------------------------------------------------------

EXPLAIN_PROMPT = """请只归纳给出的图谱查询结果。诊断关系均为候选，只描述图中记录的可能原因和处理参考，禁止确认现场根因或发出维修指令。缺少依据时请明确说明。

## 业务问题
{question}

## 查询结果（表格，共 {row_count} 行）
{rows}

## 查询结果中的关系（起点 -[关系类型]-> 终点）
{graph}

请按下面的格式输出（保留四个小标题，用“- ”列出要点）：

### 结果概述
（用 1 到 2 句话概括查询结果说明了什么）

### 建议根因
（基于结果中的“原因/故障/组件”信息给出建议根因；如果结果中没有原因信息，或本查询属于纯统计/结构查询不涉及根因，请写“- 本查询结果不包含根因信息”）

### 建议解决方案
（基于结果中的“解决方法/操作步骤”给出建议，可按步骤列出；如果没有，请写“- 本查询结果不包含解决方案信息”）

### 依据
（引用了哪些结果行或关系，简要列出）"""

_SECTIONS = (("结果概述", "summary"), ("建议根因", "root_causes"), ("建议解决方案", "solutions"), ("依据", "evidence"))
_HEADER_RE = re.compile(r"^(?:#{1,4}\s*|\*{1,2})?\s*(结果概述|建议根因|建议解决方案|依据)\s*[：:]?\*{0,2}\s*$")
_BULLET_RE = re.compile(r"^(?:-\s+|\*\s+|•\s+|\d+[.、)]\s*)")


def _format_rows(rows: list[dict], keys: list[str], max_rows: int = 25) -> str:
    """Result rows as a compact markdown table (node-valued columns are dropped)."""
    scalar_keys = [k for k in keys if not any(isinstance(r.get(k), dict) for r in rows)]

    def cell(v):
        s = str(v).replace("|", "\\|").replace("\n", " ")
        return s if len(s) <= 60 else s[:59] + "…"

    lines = ["| " + " | ".join(scalar_keys) + " |", "|" + "---|" * len(scalar_keys)]
    for r in rows[:max_rows]:
        lines.append("| " + " | ".join(cell(r.get(k, "")) for k in scalar_keys) + " |")
    return "\n".join(lines)


def _format_graph(nodes: list[dict], rels: list[dict], max_edges: int = 40) -> str:
    """Relationships among the returned nodes, rendered as readable triples."""
    from . import viz  # local import: viz has no dependency on this module

    names = {n["id"]: f"{(n.get('labels') or ['节点'])[0]}“{viz.node_label(n)}”" for n in nodes}
    lines = [f"{names[r['start']]} -[{r['type']}]-> {names[r['end']]}" for r in rels if r["start"] in names and r["end"] in names]
    return "\n".join(lines[:max_edges]) if lines else "（结果中不包含关系）"


def parse_explanation(text: str) -> Explanation:
    """Split the model's answer into its four sections; unparsable output is kept as the summary."""
    exp = Explanation(raw=text)
    current: str | None = None
    for line in text.splitlines():
        header = _HEADER_RE.match(line.strip())
        if header:
            current = dict(_SECTIONS)[header.group(1)]
            continue
        stripped = line.strip()
        if not stripped or current is None:
            continue
        item = _BULLET_RE.sub("", stripped).strip()
        if not item:
            continue
        if current == "summary":
            exp.summary = (exp.summary + "\n" + item).strip()
        elif _BULLET_RE.match(stripped) or not getattr(exp, current):
            getattr(exp, current).append(item)
        else:  # continuation line of the previous bullet
            getattr(exp, current)[-1] += " " + item
    if not (exp.summary or exp.root_causes or exp.solutions or exp.evidence):
        exp.summary = text.strip()
    return exp


def explain(question: str, result: Text2CypherResult, think: bool = False) -> Explanation:
    """Let the LLM read the query result and write a grounded root-cause / solution analysis."""
    t = time.perf_counter()
    prompt = EXPLAIN_PROMPT.format(
        question=question,
        row_count=len(result.rows),
        rows=_format_rows(result.rows, result.keys),
        graph=_format_graph(result.nodes, result.rels),
    )
    raw = llm.chat(prompt, think=think, temperature=0.2, max_tokens=700)
    exp = parse_explanation(raw)
    exp.seconds = round(time.perf_counter() - t, 2)
    return exp
