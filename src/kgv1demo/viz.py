"""Render nodes/relationships returned by a query as an interactive pyvis subgraph."""

from __future__ import annotations

import html
import re

from .config import PROJECT_ROOT

PALETTE = [
    "#4C78A8", "#F58518", "#54A24B", "#E45756", "#72B7B2", "#B279A2",
    "#9D755D", "#EECA3B", "#FF9DA6", "#79706E", "#BAB0AC", "#D4A6C8",
]
# Property keys tried in order to pick a human-readable node label
NAME_KEYS = ("name", "名称", "title", "label", "code", "编号", "型号", "id", "text")
# Keys that hold internal identifiers or provenance; only used as a last resort
_SKIP_KEY_RE = re.compile(r"(_id$|^id$|^source$|^validated$|^placeholder$|^order$)", re.I)


def _short(value, length: int = 26) -> str:
    s = str(value).replace("\n", " ")
    return s if len(s) <= length else s[: length - 1] + "…"


def node_label(n: dict) -> str:
    props = n.get("props", {})
    for k in NAME_KEYS:
        if k in props and props[k] not in (None, ""):
            return _short(props[k])
    # Prefer descriptive keys such as action_name / description over internal ids
    for k, v in props.items():
        if isinstance(v, str) and v.strip() and k.lower().endswith(("name", "名称", "title", "description", "描述")):
            return _short(v)
    for k, v in props.items():
        if isinstance(v, str) and v.strip() and not _SKIP_KEY_RE.search(k):
            return _short(v)
    for v in props.values():
        if isinstance(v, str) and v.strip():
            return _short(v)
    return f"{':'.join(n.get('labels', []) or ['节点'])}"


def node_title(n: dict) -> str:
    props = n.get("props", {})
    rows = "".join(
        f"<tr><td style='padding:2px 6px;color:#666'>{html.escape(str(k))}</td>"
        f"<td style='padding:2px 6px'>{html.escape(_short(v, 200))}</td></tr>"
        for k, v in props.items()
    )
    return f"<b>{html.escape(':'.join(n.get('labels', [])))}</b><table>{rows}</table>"


def pyvis_html(nodes: list[dict], rels: list[dict], height: int = 520, max_nodes: int = 150) -> str:
    """Self-contained HTML (vis.js inlined) so the graph also renders offline."""
    from pyvis.network import Network

    nodes = nodes[:max_nodes]
    ids = {n["id"] for n in nodes}
    rels = [r for r in rels if r["start"] in ids and r["end"] in ids]
    # in_line embeds vis.js into the HTML so the graph renders inside Streamlit without a CDN
    net = Network(
        height=f"{height}px", width="100%", directed=True, bgcolor="#ffffff", font_color="#222",
        cdn_resources="in_line",
    )
    label_groups: dict[str, int] = {}
    for n in nodes:
        group = (n.get("labels") or ["节点"])[0]
        label_groups.setdefault(group, len(label_groups) % len(PALETTE))
        net.add_node(
            n["id"],
            label=node_label(n),
            title=node_title(n),
            color=PALETTE[label_groups[group]],
            shape="dot",
            size=14,
        )
    for r in rels:
        net.add_edge(r["start"], r["end"], label=r["type"], arrows="to", font={"size": 9, "color": "#888"})
    net.set_options(
        '{"physics":{"barnesHut":{"gravitationalConstant":-9000,"springLength":120}},'
        '"edges":{"smooth":false,"color":{"color":"#bbb"}},"interaction":{"hover":true}}'
    )
    try:
        return net.generate_html(notebook=False)
    except Exception:  # noqa: BLE001
        # Fallback for pyvis versions without generate_html
        fallback = PROJECT_ROOT / "index" / "_last_graph.html"
        net.save_graph(str(fallback))
        return fallback.read_text(encoding="utf-8")
