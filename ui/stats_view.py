"""
Statistics tab renderer for the Knowledge Compiler dashboard.

Displays node/domain/relation distribution charts, top consensus edges,
and an isolated-node expander. All data comes from the pre-computed
statistics dict returned by ui.system.compute_statistics().
"""
import streamlit as st

from ui.system import compute_statistics


def render_stats_tab(nodes_data: dict, edges_data: list, graph_store) -> None:
    """Renders the full Statistics tab content inside the active Streamlit tab."""
    try:
        raw_stats = graph_store.get_connectivity_stats()
        stats = compute_statistics(nodes_data, edges_data, raw_stats)
    except Exception as e:
        st.error(f"Statistics error: {e}")
        return

    raw = stats["raw"]

    # ── Top metrics row ───────────────────────────────────────────────────────
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Nodes", raw["total_nodes"])
    m2.metric("Total Edges", raw["total_edges"])
    m3.metric("Density",     f"{raw['density']:.4f}")
    sat = raw["connected_count"] / max(raw["total_nodes"], 1)
    m4.metric("Saturation",  f"{sat:.1%}")

    st.divider()

    # ── Charts row ────────────────────────────────────────────────────────────
    r1, r2 = st.columns(2)

    with r1:
        st.markdown("**Node Types**")
        if stats["type_counts"]:
            st.bar_chart(stats["type_counts"], color="#3b82f6")

        st.markdown("**Domains**")
        if stats["domain_counts"]:
            st.bar_chart(stats["domain_counts"], color="#8b5cf6")

    with r2:
        st.markdown("**Edge Relation Types**")
        if stats["rel_counts"]:
            st.bar_chart(stats["rel_counts"], color="#f59e0b")

    # ── Top consensus edges table ─────────────────────────────────────────────
    st.divider()
    st.markdown("**Top Consensus Edges**")
    if stats["top_edges"]:
        rows = []
        for e in stats["top_edges"]:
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

    # ── Isolated nodes expander ───────────────────────────────────────────────
    if raw["isolated_count"] > 0:
        with st.expander(
            f"⚠ {raw['isolated_count']} Isolated Nodes "
            "(no edges — consider rebuilding with --densify)"
        ):
            for nid in raw["isolated_node_ids"]:
                name = nodes_data.get(nid, {}).get("name", nid)
                st.caption(f"• {name}  `{nid}`")
