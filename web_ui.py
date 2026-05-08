"""
Knowledge Compiler Enterprise Dashboard — entry point (v6.9).

This file owns only page configuration, sidebar controls, session-state
initialisation, and top-level layout routing.  All heavy logic lives in ui/.
"""
import streamlit as st

from ui.constants import RELATION_COLORS
from ui.styles import inject_css, legend_html
from ui.system import load_system, load_graph_data, get_distinct_domains
from ui.graph_view import build_graph_html
from ui.stats_view import render_stats_tab
from ui.chat_view import render_chat_panel
from ui.cleanup_view import render_cleanup_tab
from ui.review_view import render_review_tab

# ── Page config (must be first Streamlit call) ────────────────────────────────

st.set_page_config(
    page_title="Knowledge Compiler",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()

# ── System boot ───────────────────────────────────────────────────────────────

graph_store, reasoner, lexicon = load_system()

# ── Data load (must run before sidebar so the domain filter is dynamic) ───────

nodes_data, edges_data = load_graph_data(graph_store.db_path)

# ── Session state defaults ────────────────────────────────────────────────────

_DEFAULTS = {
    "messages":        [],
    "highlight_nodes": [],
    "highlight_edges": [],
    "mentions":        [],
    "intent":          None,
    "focus_target":    None,
    "has_conflict":    False,
}
for _k, _v in _DEFAULTS.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 🧠 Knowledge Compiler")
    st.caption("v6.9 · Grounded Authority Engine")
    st.divider()

    st.markdown("**Layout**")
    layout_preset = st.radio(
        "layout", ["Balanced", "Wide Graph", "Wide Chat"],
        index=0, horizontal=True, label_visibility="collapsed",
    )
    _RATIOS = {"Balanced": [1, 1], "Wide Graph": [1.7, 1], "Wide Chat": [1, 1.7]}

    is_fullscreen  = st.toggle(
        "Hide Chat Panel", value=False, key="hide_chat",
        help="Collapse the right-hand Reasoning Engine column. "
             "The Manual Review tab also exposes an in-tab button for this.",
    )
    show_only_path = st.toggle("Isolate Reasoning Path",  value=False)
    show_labels    = st.toggle("Show Edge Labels",        value=False)
    color_by_tier  = st.toggle("Color Edges by Bridge Tier", value=False)

    st.markdown("**Filter Nodes**")
    selected_types = st.multiselect(
        "Types", ["concept", "pattern", "failure"],
        default=["concept", "pattern", "failure"],
        label_visibility="collapsed",
    )
    # v6.8: domains derived from the actual loaded graph, not hardcoded.
    _all_domains = get_distinct_domains(nodes_data)
    selected_domains = st.multiselect(
        "Domains", _all_domains, default=_all_domains,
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
            width='stretch',
        )

    st.divider()
    try:
        raw_stats = graph_store.get_connectivity_stats()
        sc1, sc2 = st.columns(2)
        sc1.metric("Nodes",     raw_stats["total_nodes"])
        sc2.metric("Edges",     raw_stats["total_edges"])
        sc1.metric("Connected", raw_stats["connected_count"])
        sc2.metric("Isolated",  raw_stats["isolated_count"])
        ratio = (
            raw_stats["connected_count"] / raw_stats["total_nodes"]
            if raw_stats["total_nodes"] > 0 else 0
        )
        st.progress(ratio, text=f"Saturation {ratio:.0%}")
    except Exception:
        st.warning("Graph metrics unavailable")

# ── Full-screen graph mode (no chat column) ───────────────────────────────────

if is_fullscreen:
    tab_graph, tab_stats, tab_cleanup, tab_review = st.tabs([
        "🕸 Knowledge Graph", "📊 Statistics", "🧹 Dataset Cleanup", "🔍 Manual Review",
    ])
    with tab_graph:
        st.markdown(legend_html(color_by_tier=color_by_tier), unsafe_allow_html=True)
        graph_html = build_graph_html(
            nodes_data, edges_data,
            selected_types, selected_domains,
            search_query, show_only_path,
            st.session_state.highlight_nodes,
            st.session_state.highlight_edges,
            st.session_state.focus_target,
            gravity, spring_len, show_labels,
            color_by_tier=color_by_tier,
        )
        st.iframe(graph_html, height=720)
    with tab_stats:
        render_stats_tab(nodes_data, edges_data, graph_store)
    with tab_cleanup:
        render_cleanup_tab(nodes_data, edges_data, dataset_root="dataset_v7")
    with tab_review:
        render_review_tab(nodes_data)
    st.stop()

# ── Split layout: graph + chat ────────────────────────────────────────────────

col_graph, col_chat = st.columns(_RATIOS[layout_preset], gap="medium")

with col_graph:
    tab_graph, tab_stats, tab_cleanup, tab_review = st.tabs([
        "🕸 Knowledge Graph", "📊 Statistics", "🧹 Dataset Cleanup", "🔍 Manual Review",
    ])

    with tab_graph:
        st.markdown(legend_html(color_by_tier=color_by_tier), unsafe_allow_html=True)
        graph_html = build_graph_html(
            nodes_data, edges_data,
            selected_types, selected_domains,
            search_query, show_only_path,
            st.session_state.highlight_nodes,
            st.session_state.highlight_edges,
            st.session_state.focus_target,
            gravity, spring_len, show_labels,
            color_by_tier=color_by_tier,
        )
        st.iframe(graph_html, height=680)

    with tab_stats:
        render_stats_tab(nodes_data, edges_data, graph_store)

    with tab_cleanup:
        render_cleanup_tab(nodes_data, edges_data, dataset_root="dataset_v7")

    with tab_review:
        render_review_tab(nodes_data)

with col_chat:
    render_chat_panel(reasoner, lexicon, nodes_data, edges_data)
