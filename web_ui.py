"""
Knowledge Compiler Enterprise Dashboard v6.7
"""
import json
import os
import sqlite3
from typing import Dict, List, Set, Any

import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network

from extraction.prompt_templates import IRPrompts
from glossary_loader import GlossaryLoader
from graph.sqlite_store import SQLiteGraphStore
from llm_client import get_llm
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from vector.embeddings import OllamaEmbeddingModel
from vector.qdrant_store import QdrantVectorStore

# ─── Config ──────────────────────────────────────────────────────────────────

DB_DIR = "./data"
DATASET_DIR = "./dataset_local"
EXTRACTION_MODEL = "phi4:14b"
REASONER_MODEL = "deepseek-r1:14b"
EMBEDDING_MODEL = "mxbai-embed-large"

# Edge colors keyed by relation type
RELATION_COLORS: Dict[str, str] = {
    "causes":      "#f59e0b",
    "fixes":       "#10b981",
    "prevents":    "#34d399",
    "mitigates":   "#6ee7b7",
    "contradicts": "#ef4444",
    "depends_on":  "#8b5cf6",
    "part_of":     "#6366f1",
    "similar_to":  "#64748b",
    "implements":  "#06b6d4",
    "enables":     "#0ea5e9",
    "increases":   "#f97316",
    "decreases":   "#22c55e",
    "trades_off":  "#a855f7",
    "used_in":     "#94a3b8",
}

NODE_COLORS: Dict[str, str] = {
    "concept": "#3b82f6",
    "pattern": "#10b981",
    "failure": "#ef4444",
}

INTENT_COLORS: Dict[str, str] = {
    "root_cause":  "#ef4444",
    "fix":         "#10b981",
    "alternative": "#f59e0b",
    "explanation": "#3b82f6",
}

# ─── Page setup ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Knowledge Compiler",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
/* Base */
.stApp { background-color: #0f172a; color: #e2e8f0; }
[data-testid="stSidebar"] { background-color: #0f172a; border-right: 1px solid #1e293b; }
[data-testid="stSidebar"] section { padding-top: 1rem; }

/* Chat bubbles */
.stChatMessage { border-radius: 10px; border: 1px solid #1e293b; margin-bottom: 6px; }

/* Buttons */
.stButton > button { width: 100%; border-radius: 8px; transition: 0.15s; }

/* Conflict banner */
.conflict-banner {
    background: linear-gradient(135deg, #450a0a, #7f1d1d);
    border: 1px solid #ef4444;
    border-radius: 8px;
    padding: 10px 14px;
    margin-bottom: 10px;
    color: #fca5a5;
    font-size: 0.88em;
}

/* Intent badge */
.intent-badge {
    display: inline-block;
    padding: 2px 9px;
    border-radius: 20px;
    font-size: 0.72em;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    vertical-align: middle;
    margin-left: 6px;
}

/* Legend dots */
.ldot { display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:4px; vertical-align:middle; }
.lrect { display:inline-block; width:16px; height:5px; border-radius:2px; margin-right:4px; vertical-align:middle; }

/* Tab label */
.stTabs [data-baseweb="tab"] { color: #94a3b8 !important; }
.stTabs [aria-selected="true"] { color: #38bdf8 !important; }
</style>
""", unsafe_allow_html=True)


# ─── System init (cached singleton) ──────────────────────────────────────────

@st.cache_resource
def load_system():
    sqlite_path = os.path.join(DB_DIR, "knowledge_compiler.db")
    qdrant_path = os.path.join(DB_DIR, "qdrant_data")

    try:
        lexicon = ""
        glossary_path = os.path.join(DATASET_DIR, "glossary.md")
        if os.path.exists(glossary_path):
            lexicon = GlossaryLoader(glossary_path).load_lexicon(
                strip_comments=True, terms_only=False
            )

        extraction_llm = get_llm(
            provider="ollama", model=EXTRACTION_MODEL, context_window=6144
        )
        reasoning_llm = get_llm(
            provider="ollama", model=REASONER_MODEL, context_window=8192
        )
        embedding = OllamaEmbeddingModel(model_name=EMBEDDING_MODEL)
        prompt_manager = IRPrompts(config_path="./domain_prompts.json")

        graph_store = SQLiteGraphStore(db_path=sqlite_path)

        try:
            vector_store = QdrantVectorStore(
                embedding_model=embedding, storage_path=qdrant_path
            )
        except Exception as q_err:
            if "already accessed" in str(q_err):
                st.error(
                    "Qdrant is locked by another process. "
                    "Close all other instances of the app and retry."
                )
                st.stop()
            raise q_err

        # extractor=None is fine for web_ui — we only run reasoning, not ingestion
        compiler = KnowledgeCompiler(
            extractor=None, graph_store=graph_store, vector_store=vector_store
        )
        reasoner = ReasoningEngine(
            llm_client=reasoning_llm,
            analysis_llm_client=extraction_llm,
            compiler=compiler,
            prompt_manager=prompt_manager,
        )
        return graph_store, reasoner, lexicon

    except Exception as err:
        st.error(f"**Initialization failed:** {err}")
        if st.button("Clear cache and retry"):
            st.cache_resource.clear()
            st.rerun()
        st.stop()


# ─── Data helpers ─────────────────────────────────────────────────────────────

@st.cache_data(ttl=30)
def load_graph_data(db_path: str):
    """Reads nodes and edges from SQLite. Cached for 30 s so the graph stays fresh."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute("SELECT id, type, data FROM nodes")
    nodes: Dict[str, dict] = {}
    for nid, ntype, raw in cur.fetchall():
        meta = json.loads(raw) if raw else {}
        meta["_type"] = ntype
        nodes[nid] = meta

    cur.execute(
        "SELECT id, source, target, relation, weight, citation_count, data FROM edges"
    )
    edges: List[dict] = []
    for eid, src, tgt, rel, wt, cites, raw in cur.fetchall():
        edges.append({
            "id": eid, "source": src, "target": tgt,
            "relation": rel, "weight": float(wt), "citations": int(cites),
            "meta": json.loads(raw) if raw else {},
        })

    conn.close()
    return nodes, edges


def compute_statistics(nodes: dict, edges: list, raw_stats: dict) -> dict:
    type_counts: Dict[str, int] = {}
    domain_counts: Dict[str, int] = {}
    for meta in nodes.values():
        t = meta.get("_type", "concept")
        type_counts[t] = type_counts.get(t, 0) + 1
        d = meta.get("domain", "digital_logic")
        domain_counts[d] = domain_counts.get(d, 0) + 1

    rel_counts: Dict[str, int] = {}
    for e in edges:
        r = e["relation"]
        rel_counts[r] = rel_counts.get(r, 0) + 1

    top_edges = sorted(edges, key=lambda x: (x["citations"], x["weight"]), reverse=True)[:15]

    return {
        "type_counts": type_counts,
        "domain_counts": domain_counts,
        "rel_counts": rel_counts,
        "top_edges": top_edges,
        "raw": raw_stats,
    }


# ─── Graph builder ────────────────────────────────────────────────────────────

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
) -> str:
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

        desc = meta.get("description") or meta.get("problem") or meta.get("symptom") or ""
        tooltip = (
            f"<b style='color:#38bdf8'>{label}</b><br>"
            f"<span style='color:#94a3b8'>Type:</span> {ntype.title()}<br>"
            f"<span style='color:#94a3b8'>Layer:</span> {meta.get('layer', '—')}<br>"
            f"<span style='color:#94a3b8'>Domain:</span> {ndomain}<br>"
            f"<span style='color:#94a3b8'>Role:</span> {meta.get('functional_role') or '—'}"
            + (
                f"<hr style='border-color:#334155;margin:6px 0'>"
                f"<span style='color:#cbd5e1'>{desc[:140]}{'…' if len(desc) > 140 else ''}</span>"
                if desc else ""
            )
        )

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
        )
        added_ids.add(nid)

    for e in edges:
        src, tgt = e["source"], e["target"]
        if src not in added_ids or tgt not in added_ids:
            continue

        is_active = (src, tgt) in highlight_edge_set
        if show_only_path and not is_active:
            continue

        rel = e["relation"]
        base_color = RELATION_COLORS.get(rel, "#64748b")
        scope = e["meta"].get("context_scope", "Universal")
        reasoning = e["meta"].get("reasoning", "")
        prov = (
            f"<b style='color:#facc15'>{rel}</b><br>"
            f"Weight: <b>{e['weight']:.3f}</b> &nbsp;|&nbsp; Citations: <b>{e['citations']}</b><br>"
            f"Scope: <span style='color:#fb923c'>{scope}</span>"
            + (f"<hr style='border-color:#334155;margin:6px 0'>"
               f"<i style='color:#94a3b8'>{reasoning[:160]}{'…' if len(reasoning) > 160 else ''}</i>"
               if reasoning else "")
        )

        width = min(10.0, max(1.5, e["weight"] * 2.5)) + (3.5 if is_active else 0)
        net.add_edge(
            src, tgt,
            label=rel if show_labels else "",
            title=prov,
            color={
                "color": "#facc15" if is_active else base_color + "cc",
                "highlight": "#facc15",
            },
            width=width,
            arrows="to",
            prov_html=prov,
        )

    html = net.generate_html()

    # Focus animation JS
    focus_js = ""
    if focus_target:
        focus_js = (
            f'network.focus("{focus_target}", '
            f'{{ scale: 1.8, animation: {{ duration: 900, easingFunction: "easeInOutQuad" }} }});'
            f'network.selectNodes(["{focus_target}"]);'
        )

    inject_js = f"""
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
                content.innerHTML  = node.title || "<b>" + node.label + "</b>";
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
    html = html.replace("</script>", f"{inject_js}\n</script>", 1)
    # Upgrade vis.js to current stable (the old CDN link is 404)
    html = (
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
    return html


# ─── Legend helper ────────────────────────────────────────────────────────────

def _dot(color: str, label: str, rect: bool = False) -> str:
    cls = "lrect" if rect else "ldot"
    return f"<span class='{cls}' style='background:{color}'></span>{label}"


def legend_html() -> str:
    parts = [
        _dot(NODE_COLORS["concept"], "Concept"),
        _dot(NODE_COLORS["pattern"], "Pattern"),
        _dot(NODE_COLORS["failure"], "Failure"),
        "<span style='color:#475569;margin:0 6px'>│</span>",
        _dot(RELATION_COLORS["causes"],      "causes",      rect=True),
        _dot(RELATION_COLORS["fixes"],       "fixes",       rect=True),
        _dot(RELATION_COLORS["contradicts"], "contradicts", rect=True),
        _dot(RELATION_COLORS["depends_on"],  "depends_on",  rect=True),
        _dot(RELATION_COLORS["prevents"],    "prevents",    rect=True),
    ]
    return (
        "<div style='font-size:0.8em;color:#cbd5e1;margin-bottom:8px;"
        "display:flex;gap:10px;flex-wrap:wrap;align-items:center'>"
        + " ".join(parts) + "</div>"
    )


# ─── Main ─────────────────────────────────────────────────────────────────────

graph_store, reasoner, lexicon = load_system()

# Session state defaults
_defaults = {
    "messages": [], "highlight_nodes": [], "highlight_edges": [],
    "mentions": [], "intent": None, "focus_target": None, "has_conflict": False,
}
for _k, _v in _defaults.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🧠 Knowledge Compiler")
    st.caption("v6.7 · Grounded Authority Engine")
    st.divider()

    st.markdown("**View**")
    is_fullscreen  = st.toggle("Fullscreen Explorer", value=False)
    show_only_path = st.toggle("Isolate Reasoning Path", value=False)
    show_labels    = st.toggle("Show Edge Labels", value=False)

    st.markdown("**Filter Nodes**")
    selected_types = st.multiselect(
        "Types", ["concept", "pattern", "failure"],
        default=["concept", "pattern", "failure"],
        label_visibility="collapsed",
    )
    all_domains = [
        "digital_logic", "fpga_fabric", "asic_design",
        "aerospace_hardware", "mechanical_logic",
    ]
    selected_domains = st.multiselect(
        "Domains", all_domains, default=all_domains,
        label_visibility="collapsed",
    )
    search_query = st.text_input(
        "Search", "", placeholder="Node name or ID…",
        label_visibility="collapsed",
    ).lower()

    st.divider()
    st.markdown("**Physics Engine**")
    gravity    = st.slider("Gravity",       -200, -10, -60, 10)
    spring_len = st.slider("Spring Length",   50, 300, 130, 10)

    st.divider()
    col_a, col_b = st.columns(2)
    if col_a.button("🗑 Clear Chat"):
        for _k in ["messages", "highlight_nodes", "highlight_edges", "mentions"]:
            st.session_state[_k] = []
        st.session_state.has_conflict = False
        st.rerun()
    if col_b.button("♻ Reset"):
        st.cache_resource.clear()
        st.cache_data.clear()
        st.session_state.clear()
        st.rerun()

    if st.session_state.messages:
        chat_export = "\n\n".join(
            f"**{'You' if m['role'] == 'user' else 'Engine'}:** {m['content']}"
            for m in st.session_state.messages
        )
        st.download_button(
            "📥 Export Chat", chat_export,
            file_name="kc_session.md", mime="text/markdown",
            use_container_width=True,
        )

    st.divider()
    try:
        raw_stats = graph_store.get_connectivity_stats()
        sc1, sc2 = st.columns(2)
        sc1.metric("Nodes", raw_stats["total_nodes"])
        sc2.metric("Edges", raw_stats["total_edges"])
        sc1.metric("Connected", raw_stats["connected_count"])
        sc2.metric("Isolated", raw_stats["isolated_count"])
        ratio = (
            raw_stats["connected_count"] / raw_stats["total_nodes"]
            if raw_stats["total_nodes"] > 0 else 0
        )
        st.progress(ratio, text=f"Saturation {ratio:.0%}")
    except Exception:
        st.warning("Graph metrics unavailable")


# ─── Page header ─────────────────────────────────────────────────────────────

st.markdown("## Knowledge Compiler — Grounded Authority Dashboard")
st.divider()

if is_fullscreen:
    col_graph, col_chat = st.columns([1, 0])
else:
    col_graph, col_chat = st.columns([1.6, 1], gap="large")


# ─── Graph column ─────────────────────────────────────────────────────────────

with col_graph:
    tab_graph, tab_stats = st.tabs(["🕸 Knowledge Graph", "📊 Statistics"])

    nodes_data, edges_data = load_graph_data(graph_store.db_path)

    # ── Explorer tab ──────────────────────────────────────────────────────────
    with tab_graph:
        st.markdown(legend_html(), unsafe_allow_html=True)

        graph_html = build_graph_html(
            nodes_data, edges_data,
            selected_types, selected_domains,
            search_query, show_only_path,
            st.session_state.highlight_nodes,
            st.session_state.highlight_edges,
            st.session_state.focus_target,
            gravity, spring_len, show_labels,
        )
        components.html(graph_html, height=700, scrolling=False)

    # ── Statistics tab ────────────────────────────────────────────────────────
    with tab_stats:
        try:
            gstats = compute_statistics(
                nodes_data, edges_data,
                graph_store.get_connectivity_stats(),
            )
            raw = gstats["raw"]

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total Nodes",  raw["total_nodes"])
            m2.metric("Total Edges",  raw["total_edges"])
            m3.metric("Density",      f"{raw['density']:.4f}")
            sat = raw["connected_count"] / max(raw["total_nodes"], 1)
            m4.metric("Saturation",   f"{sat:.1%}")

            st.divider()
            r1, r2 = st.columns(2)

            with r1:
                st.markdown("**Node Types**")
                if gstats["type_counts"]:
                    st.bar_chart(gstats["type_counts"], color="#3b82f6")

                st.markdown("**Domains**")
                if gstats["domain_counts"]:
                    st.bar_chart(gstats["domain_counts"], color="#8b5cf6")

            with r2:
                st.markdown("**Edge Relation Types**")
                if gstats["rel_counts"]:
                    st.bar_chart(gstats["rel_counts"], color="#f59e0b")

            st.divider()
            st.markdown("**Top Consensus Edges**")
            if gstats["top_edges"]:
                rows = []
                for e in gstats["top_edges"]:
                    sn = nodes_data.get(e["source"], {}).get("name", e["source"])
                    tn = nodes_data.get(e["target"], {}).get("name", e["target"])
                    rows.append({
                        "Source":    sn,
                        "Relation":  e["relation"],
                        "Target":    tn,
                        "Weight":    round(e["weight"], 3),
                        "Citations": e["citations"],
                        "Context":   e["meta"].get("context_scope", "Universal"),
                    })
                st.dataframe(rows, use_container_width=True, hide_index=True)

            if raw["isolated_count"] > 0:
                with st.expander(
                    f"⚠ {raw['isolated_count']} Isolated Nodes (no edges — consider rebuilding with --densify)"
                ):
                    for nid in raw["isolated_node_ids"]:
                        name = nodes_data.get(nid, {}).get("name", nid)
                        st.caption(f"• {name}  `{nid}`")

        except Exception as e:
            st.error(f"Statistics error: {e}")


# ─── Chat column ──────────────────────────────────────────────────────────────

if not is_fullscreen:
    with col_chat:
        st.subheader("💬 Reasoning Engine")

        # Conflict alert banner
        if st.session_state.has_conflict:
            st.markdown(
                "<div class='conflict-banner'>"
                "⚠️ <strong>Domain Conflict Detected</strong> — "
                "The last answer required cross-domain arbitration. "
                "See the Traversal Audit for the full provenance trace."
                "</div>",
                unsafe_allow_html=True,
            )

        # Entry-point chips
        if st.session_state.mentions:
            st.caption("📍 Reasoning Entry Points — click to focus graph")
            chip_cols = st.columns(min(len(st.session_state.mentions), 4))
            for i, nid in enumerate(st.session_state.mentions[:4]):
                label = nodes_data.get(nid, {}).get(
                    "name", nid.split("_", 1)[-1].replace("_", " ").title()
                )
                if chip_cols[i].button(f"🔍 {label[:15]}", key=f"chip_{nid}", help=nid):
                    st.session_state.focus_target = nid
                    st.rerun()

        chat_box = st.container(height=530, border=True)
        with chat_box:
            if not st.session_state.messages:
                st.info(
                    "Engine grounded. Enter a query to perform intent-aware "
                    "graph traversal and synthesis."
                )

            for msg in st.session_state.messages:
                if msg["role"] == "user":
                    st.chat_message("user").markdown(msg["content"])
                else:
                    with st.chat_message("assistant"):
                        st.markdown(msg["content"])
                        trace = msg.get("trace", {})
                        if trace.get("edges"):
                            intent = trace.get("intent", "explanation")
                            bc = INTENT_COLORS.get(intent, "#64748b")
                            st.markdown(
                                f"<span class='intent-badge' style='"
                                f"background:{bc}22;color:{bc};border:1px solid {bc}44'>"
                                f"{intent.replace('_', ' ')}</span>",
                                unsafe_allow_html=True,
                            )
                            with st.expander("🔍 Traversal Audit"):
                                st.caption(
                                    f"Intent: **{intent.upper()}** · "
                                    f"{len(trace['edges'])} active pathways"
                                )
                                for src, tgt in trace["edges"][:12]:
                                    sn = nodes_data.get(src, {}).get("name", src)
                                    tn = nodes_data.get(tgt, {}).get("name", tgt)
                                    st.markdown(
                                        f"<div style='font-size:0.8em;color:#94a3b8;"
                                        f"font-family:monospace'>• {sn} ➔ {tn}</div>",
                                        unsafe_allow_html=True,
                                    )

        if prompt := st.chat_input("Query the physics-aware knowledge graph…"):
            st.session_state.focus_target = None
            st.session_state.messages.append({"role": "user", "content": prompt})
            st.rerun()

        # Process the pending user message
        if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
            pending = st.session_state.messages[-1]["content"]
            with chat_box.chat_message("assistant"):
                with st.spinner("Traversing knowledge graph…"):
                    result = reasoner.ask(pending, lexicon=lexicon)

                answer_edges = result.get("edges", [])
                st.session_state.highlight_nodes  = result.get("nodes", [])
                st.session_state.highlight_edges  = answer_edges
                st.session_state.mentions         = result.get("mentions", [])
                st.session_state.intent           = result.get("intent", "unknown")

                # Flag conflict if any edge in the reasoning path is a 'contradicts' edge
                active_pairs = {(e[0], e[1]) for e in answer_edges}
                st.session_state.has_conflict = any(
                    e["relation"] == "contradicts"
                    and (e["source"], e["target"]) in active_pairs
                    for e in edges_data
                )

                with chat_box.chat_message("assistant"):
                    st.markdown(result["answer"])

            st.session_state.messages.append({
                "role": "assistant",
                "content": result["answer"],
                "trace": {
                    "edges":  answer_edges,
                    "intent": result.get("intent", "unknown"),
                },
            })
            st.rerun()
