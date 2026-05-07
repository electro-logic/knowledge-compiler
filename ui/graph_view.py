"""
Interactive PyVis knowledge graph builder for the web UI.

Converts SQLite nodes and edges into a vis.js HTML network with:
- Colour-coded node types and relation types
- Node/edge click inspector overlay
- Optional focus animation on a target node
- Optional path-isolation mode (shows only the last reasoning path)

# TODO(v6.8): Add a "Conflict Explorer" rendering mode that dims all edges
# except `contradicts` pairs and their immediate neighbours, making the
# domain arbitration topology immediately legible.
"""
from typing import Any, Dict, List, Set

from pyvis.network import Network

from ui.constants import NODE_COLORS, RELATION_COLORS, BRIDGE_TIER_COLORS


def build_graph_html(
    nodes: dict,
    edges: list,
    selected_types: List[str],
    selected_domains: List[str],
    search_query: str,
    show_only_path: bool,
    highlight_nodes: List[str],
    highlight_edges: List[list],
    focus_target: str,
    gravity: int,
    spring_len: int,
    show_labels: bool,
    color_by_tier: bool = False,
) -> str:
    """Generates a self-contained vis.js HTML string from the graph data.

    Nodes outside selected_types/selected_domains are filtered. When
    show_only_path is True only nodes/edges from the last reasoning traversal
    are visible — useful for following a specific chain of causality.
    """
    net = Network(
        height="680px", width="100%",
        bgcolor="#0f172a", font_color="white",
        directed=True, notebook=False, cdn_resources="in_line",
    )
    net.force_atlas_2based(
        gravity=gravity, central_gravity=0.01,
        spring_length=spring_len, spring_strength=0.07, damping=0.5,
    )

    highlight_set: Set[str] = set(highlight_nodes)
    highlight_edge_set: Set[tuple] = {(e[0], e[1]) for e in highlight_edges}
    added_ids: Set[str] = set()

    _add_nodes(net, nodes, selected_types, selected_domains, search_query,
               show_only_path, highlight_set, added_ids)
    _add_edges(net, edges, added_ids, show_only_path, highlight_edge_set,
               show_labels, color_by_tier)

    html = net.generate_html()
    html = _inject_inspector(html, focus_target)
    html = _upgrade_vis_cdn(html)
    return html


# ── Private helpers ───────────────────────────────────────────────────────────

def _add_nodes(
    net: Network,
    nodes: dict,
    selected_types: List[str],
    selected_domains: List[str],
    search_query: str,
    show_only_path: bool,
    highlight_set: Set[str],
    added_ids: Set[str],
) -> None:
    for nid, meta in nodes.items():
        ntype = meta.get("_type", "concept")
        ndomain = meta.get("domain", "digital_logic")

        if ntype not in selected_types:
            continue
        if selected_domains and ndomain not in selected_domains:
            continue

        label = meta.get("name", nid.split("_", 1)[-1].replace("_", " ").title())
        if search_query and search_query not in label.lower() and search_query not in nid.lower():
            continue

        is_active = nid in highlight_set
        if show_only_path and not is_active:
            continue

        tooltip = _build_node_tooltip(label, meta, ntype, ndomain)
        base = NODE_COLORS.get(ntype, "#64748b")
        net.add_node(
            nid, label=label,
            size=38 if is_active else 22,
            borderWidth=5 if is_active else 1,
            color={
                "background": base,
                "border": "#facc15" if is_active else "#1e293b",
                "highlight": {"background": base, "border": "#facc15"},
            },
            font={"size": 13, "color": "white"},
            title=tooltip,
            prov_html=tooltip,
        )
        added_ids.add(nid)


def _add_edges(
    net: Network,
    edges: list,
    added_ids: Set[str],
    show_only_path: bool,
    highlight_edge_set: Set[tuple],
    show_labels: bool,
    color_by_tier: bool,
) -> None:
    for e in edges:
        src, tgt = e["source"], e["target"]
        if src not in added_ids or tgt not in added_ids:
            continue

        is_active = (src, tgt) in highlight_edge_set
        if show_only_path and not is_active:
            continue

        rel = e["relation"]
        if color_by_tier:
            tier = e["meta"].get("bridge_tier", "same_subdomain")
            base_color = BRIDGE_TIER_COLORS.get(tier, "#64748b")
        else:
            base_color = RELATION_COLORS.get(rel, "#64748b")
        tooltip = _build_edge_tooltip(e)
        width = min(10.0, max(1.5, e["weight"] * 2.5)) + (3.5 if is_active else 0)

        net.add_edge(
            src, tgt,
            label=rel if show_labels else "",
            title=tooltip,
            color={
                "color": "#facc15" if is_active else base_color + "cc",
                "highlight": "#facc15",
            },
            width=width,
            arrows="to",
            prov_html=tooltip,
        )


def _build_node_tooltip(label: str, meta: dict, ntype: str, ndomain: str) -> str:
    desc = meta.get("description") or meta.get("problem") or meta.get("symptom") or ""
    si_unit = meta.get("si_unit")
    base = (
        f"<b style='color:#38bdf8'>{label}</b><br>"
        f"<span style='color:#94a3b8'>Type:</span> {ntype.title()}<br>"
        f"<span style='color:#94a3b8'>Layer:</span> {meta.get('layer', '—')}<br>"
        f"<span style='color:#94a3b8'>Domain:</span> {ndomain}<br>"
        f"<span style='color:#94a3b8'>Role:</span> {meta.get('functional_role') or '—'}"
    )
    if si_unit:
        base += (
            f"<br><span style='color:#94a3b8'>Unit:</span> "
            f"<code style='color:#fbbf24'>{si_unit}</code>"
        )
    if desc:
        snippet = desc[:140] + ("…" if len(desc) > 140 else "")
        base += (
            "<hr style='border-color:#334155;margin:6px 0'>"
            f"<span style='color:#cbd5e1'>{snippet}</span>"
        )
    return base


def _build_edge_tooltip(e: dict) -> str:
    rel = e["relation"]
    scope = e["meta"].get("context_scope", "Universal")
    reasoning = e["meta"].get("reasoning", "")
    bridge_tier = e["meta"].get("bridge_tier", "same_subdomain")
    causality_type = e["meta"].get("causality_type")
    tier_label = bridge_tier.replace("_", " ")
    base = (
        f"<b style='color:#facc15'>{rel}</b><br>"
        f"Weight: <b>{e['weight']:.3f}</b> &nbsp;|&nbsp; Citations: <b>{e['citations']}</b><br>"
        f"Scope: <span style='color:#fb923c'>{scope}</span><br>"
        f"Tier: <span style='color:#a78bfa'>{tier_label}</span>"
    )
    if causality_type:
        base += (
            f" &nbsp;|&nbsp; Causality: "
            f"<span style='color:#34d399'>{causality_type}</span>"
        )
    if reasoning:
        snippet = reasoning[:160] + ("…" if len(reasoning) > 160 else "")
        base += (
            "<hr style='border-color:#334155;margin:6px 0'>"
            f"<i style='color:#94a3b8'>{snippet}</i>"
        )
    return base


def _inject_inspector(html: str, focus_target: str) -> str:
    """Injects the floating inspector overlay and click-event JS into the HTML."""
    focus_js = ""
    if focus_target:
        focus_js = (
            f'network.focus("{focus_target}", '
            f'{{scale: 1.8, animation: {{duration: 900, easingFunction: "easeInOutQuad"}}}});'
            f'network.selectNodes(["{focus_target}"]);'
        )

    inject_js = f"""
    function kcHtmlTitle(html) {{
        var container = document.createElement("div");
        container.innerHTML = html;
        return container;
    }}
    nodes.forEach(function(n) {{
        if (typeof n.title === "string") {{
            nodes.update({{id: n.id, title: kcHtmlTitle(n.title)}});
        }}
    }});
    edges.forEach(function(e) {{
        if (typeof e.title === "string") {{
            edges.update({{id: e.id, title: kcHtmlTitle(e.title)}});
        }}
    }});
    network.once("afterDrawing", function() {{ {focus_js} }});
    network.on("click", function(params) {{
        var overlay  = document.getElementById("kc-overlay");
        var content  = document.getElementById("kc-content");
        var title_el = document.getElementById("kc-title");
        if (params.edges.length === 1 && params.nodes.length === 0) {{
            var edge = edges.get(params.edges[0]);
            if (edge && edge.prov_html) {{
                title_el.innerHTML = "Edge Provenance";
                content.innerHTML  = edge.prov_html;
                overlay.style.display = "block";
            }}
        }} else if (params.nodes.length === 1) {{
            var node = nodes.get(params.nodes[0]);
            if (node) {{
                title_el.innerHTML = "Node Inspector";
                content.innerHTML  = node.prov_html || "<b>" + node.label + "</b>";
                overlay.style.display = "block";
            }}
        }} else {{
            overlay.style.display = "none";
        }}
    }});
    """

    overlay_html = """
    <div id="kc-overlay" style="
        display:none; position:absolute; top:14px; right:14px; width:300px;
        background:rgba(15,23,42,0.97); border:1px solid #3b82f6; border-radius:12px;
        padding:16px; color:#f8fafc; font-family:system-ui,sans-serif; font-size:13px;
        line-height:1.6; z-index:9999;
        box-shadow:0 8px 32px rgba(0,0,0,0.85); backdrop-filter:blur(10px);">
      <div style="font-size:13px; font-weight:700; color:#38bdf8;
                  border-bottom:1px solid #1e293b; padding-bottom:8px; margin-bottom:10px;"
           id="kc-title">Inspector</div>
      <div id="kc-content"></div>
      <button onclick="document.getElementById('kc-overlay').style.display='none'"
        style="margin-top:14px; width:100%; padding:7px; background:#1d4ed8;
               border:none; border-radius:6px; color:white; cursor:pointer; font-weight:600;">
        Close
      </button>
    </div>
    """

    html = html.replace("<body>", f"<body>\n{overlay_html}")
    # Inject before the LAST </script> — that's the one PyVis emits after
    # drawGraph(); has run, so `nodes`, `edges`, and `network` are defined as
    # globals at that point. Targeting the first </script> lands inside a
    # tiny helper block at the top of the file, before any of them exist.
    last_close = html.rfind("</script>")
    if last_close != -1:
        html = html[:last_close] + inject_js + "\n" + html[last_close:]
    return html


def _upgrade_vis_cdn(html: str) -> str:
    """Replaces the dead vis.js 4.16.1 CDN URLs with the current unpkg ones."""
    return (
        html
        .replace(
            "https://cdnjs.cloudflare.com/ajax/libs/vis/4.16.1/vis.css",
            "https://unpkg.com/vis-network/styles/vis-network.min.css",
        )
        .replace(
            "https://cdnjs.cloudflare.com/ajax/libs/vis/4.16.1/vis.min.js",
            "https://unpkg.com/vis-network/standalone/umd/vis-network.min.js",
        )
    )
