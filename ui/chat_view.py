"""
Chat panel renderer for the Knowledge Compiler dashboard.

Handles the full conversational interface: conflict banner, entry-point chips,
message history, assistant response rendering with intent badges and traversal
audit, and the pending-message processing loop.

Reads and writes st.session_state directly, which is the Streamlit-idiomatic
approach for cross-rerun state. All keys used are initialised in web_ui.py.
"""
from typing import Any, Dict, List

import streamlit as st

from ui.constants import INTENT_COLORS


def render_chat_panel(
    reasoner: Any,
    lexicon: str,
    nodes_data: Dict,
    edges_data: List,
) -> None:
    """Renders the complete chat panel inside the right column.

    Args:
        reasoner:    Initialised ReasoningEngine instance.
        lexicon:     Glossary string injected into reasoning prompts.
        nodes_data:  Node metadata dict from load_graph_data(), used for labels.
        edges_data:  Edge list from load_graph_data(), used for conflict detection.
    """
    st.subheader("💬 Reasoning Engine")

    _render_conflict_banner()
    _render_entry_chips(nodes_data)

    chat_box = st.container(height=600, border=True)

    with chat_box:
        if not st.session_state.messages:
            st.info(
                "Engine grounded. Enter a query to perform bidirectional "
                "graph traversal and synthesis."
            )
        for msg in st.session_state.messages:
            _render_message(msg, nodes_data)

    if prompt := st.chat_input("Query the physics-aware knowledge graph…"):
        st.session_state.focus_target = None
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.rerun()

    # Process the pending user message (last message is from user).
    if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
        _process_pending_query(chat_box, reasoner, lexicon, edges_data)


# ── Private helpers ───────────────────────────────────────────────────────────

def _render_conflict_banner() -> None:
    """Shows the red conflict banner when the last answer hit a domain conflict."""
    if st.session_state.get("has_conflict"):
        st.markdown(
            "<div class='conflict-banner'>"
            "⚠️ <strong>Domain Conflict Detected</strong> — "
            "The last answer required cross-domain arbitration. "
            "See the Traversal Audit for the full provenance trace."
            "</div>",
            unsafe_allow_html=True,
        )


def _render_entry_chips(nodes_data: Dict) -> None:
    """Renders clickable node chips that focus the graph on that node."""
    mentions = st.session_state.get("mentions", [])
    if not mentions:
        return

    st.caption("📍 Reasoning Entry Points — click to focus graph")
    chip_cols = st.columns(min(len(mentions), 4))
    for i, nid in enumerate(mentions[:4]):
        label = nodes_data.get(nid, {}).get(
            "name", nid.split("_", 1)[-1].replace("_", " ").title()
        )
        if chip_cols[i].button(f"🔍 {label[:15]}", key=f"chip_{nid}", help=nid):
            st.session_state.focus_target = nid
            st.rerun()


def _render_message(msg: Dict, nodes_data: Dict) -> None:
    """Renders a single chat message with optional intent badge and audit trail."""
    if msg["role"] == "user":
        st.chat_message("user").markdown(msg["content"])
        return

    with st.chat_message("assistant"):
        st.markdown(msg["content"])
        trace = msg.get("trace", {})
        if not trace.get("edges"):
            return

        # v7.12: intent classification removed (Outcome C). The trace dict
        # carries a stub like "removed_in_v7.12"; skip the badge for any
        # non-legacy value so historical traces still render the badge but
        # v7.12+ traces don't show a confusing "removed_in_v7 12" chip.
        intent = trace.get("intent", "")
        if isinstance(intent, str) and intent in INTENT_COLORS:
            bc = INTENT_COLORS[intent]
            st.markdown(
                f"<span class='intent-badge' style='"
                f"background:{bc}22;color:{bc};border:1px solid {bc}44'>"
                f"{intent.replace('_', ' ')}</span>",
                unsafe_allow_html=True,
            )

        # Programmatic provenance table — generated from the engine's edge list,
        # not from LLM output, so it is always accurate and never duplicated.
        trace_edges = trace.get("trace_edges", [])
        if trace_edges:
            with st.expander("📋 Provenance Trace"):
                rows = [
                    "| Source | Relation | Target | Weight |",
                    "|:---|:---|:---|:---:|",
                ]
                for e in trace_edges[:15]:
                    sn = nodes_data.get(e["source"], {}).get("name", e["source"])
                    tn = nodes_data.get(e["target"], {}).get("name", e["target"])
                    rel = e.get("relation", "").replace("_", " ")
                    w = f"{e.get('weight', 1.0):.2f}"
                    rows.append(f"| {sn} | {rel} | {tn} | {w} |")
                st.markdown("\n".join(rows))


def _process_pending_query(
    chat_box: Any,
    reasoner: Any,
    lexicon: str,
    edges_data: List,
) -> None:
    """Calls the reasoning engine for the pending user message and appends the result."""
    pending = st.session_state.messages[-1]["content"]

    with chat_box.chat_message("assistant"):
        with st.spinner("Traversing knowledge graph…"):
            try:
                result = reasoner.ask(pending, lexicon=lexicon)
            except Exception as e:
                st.error(f"Reasoning engine error: {e}")
                # Remove the pending user message so the UI doesn't loop.
                st.session_state.messages.pop()
                st.rerun()
                return

    answer_edges = result.get("edges", [])
    st.session_state.highlight_nodes = result.get("nodes", [])
    st.session_state.highlight_edges = answer_edges
    st.session_state.mentions = result.get("mentions", [])
    st.session_state.intent = result.get("intent", "unknown")

    # Raise the conflict flag if any active edge is a `contradicts` relation.
    active_pairs = {(e[0], e[1]) for e in answer_edges}
    st.session_state.has_conflict = any(
        e["relation"] == "contradicts"
        and (e["source"], e["target"]) in active_pairs
        for e in edges_data
    )

    st.session_state.messages.append({
        "role": "assistant",
        "content": result["answer"],
        "trace": {
            "edges":       answer_edges,
            "trace_edges": result.get("trace_edges", []),
            "intent":      result.get("intent", "unknown"),
        },
    })
    st.rerun()
