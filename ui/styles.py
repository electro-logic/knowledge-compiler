"""
CSS injection and legend helpers for the Knowledge Compiler dashboard.

All visual styling lives here so the main web_ui.py entry point stays clean.
Update this file to retheme the dashboard without touching business logic.
"""
import streamlit as st

from ui.constants import NODE_COLORS, RELATION_COLORS, BRIDGE_TIER_COLORS

# ── CSS ───────────────────────────────────────────────────────────────────────

_CSS = """
<style>
/* Base */
.stApp { background-color: #0f172a; color: #e2e8f0; }
[data-testid="stSidebar"] { background-color: #0f172a; border-right: 1px solid #1e293b; }
[data-testid="stSidebar"] section { padding-top: 0.5rem; }

/* Compact page layout — remove Streamlit's default top padding */
.main .block-container {
    padding-top: 0.6rem !important;
    padding-bottom: 0.4rem !important;
    max-width: 100% !important;
}
h2, h3 { margin-top: 0.2rem !important; margin-bottom: 0.3rem !important; }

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
.ldot  { display:inline-block; width:9px;  height:9px; border-radius:50%; margin-right:4px; vertical-align:middle; }
.lrect { display:inline-block; width:16px; height:5px; border-radius:2px;  margin-right:4px; vertical-align:middle; }

/* Tab labels */
.stTabs [data-baseweb="tab"]     { color: #94a3b8 !important; }
.stTabs [aria-selected="true"]   { color: #38bdf8 !important; }
</style>
"""


def inject_css() -> None:
    """Injects the dashboard CSS into the Streamlit page."""
    st.markdown(_CSS, unsafe_allow_html=True)


# ── Legend ────────────────────────────────────────────────────────────────────

def _dot(color: str, label: str, rect: bool = False) -> str:
    cls = "lrect" if rect else "ldot"
    return f"<span class='{cls}' style='background:{color}'></span>{label}"


def legend_html(color_by_tier: bool = False) -> str:
    """Returns an HTML legend row for node types and key edge colours.

    When color_by_tier=True (v6.8 sidebar toggle), the relation legend swaps
    out for the three bridge_tier colours so the visual cue matches the graph.
    """
    parts = [
        _dot(NODE_COLORS["concept"], "Concept"),
        _dot(NODE_COLORS["pattern"], "Pattern"),
        _dot(NODE_COLORS["failure"], "Failure"),
        "<span style='color:#475569;margin:0 6px'>│</span>",
    ]
    if color_by_tier:
        parts.extend([
            _dot(BRIDGE_TIER_COLORS["same_subdomain"],  "same subdomain",  rect=True),
            _dot(BRIDGE_TIER_COLORS["cross_subdomain"], "cross subdomain", rect=True),
            _dot(BRIDGE_TIER_COLORS["cross_pillar"],    "cross pillar",    rect=True),
        ])
    else:
        parts.extend([
            _dot(RELATION_COLORS["causes"],      "causes",      rect=True),
            _dot(RELATION_COLORS["fixes"],       "fixes",       rect=True),
            _dot(RELATION_COLORS["contradicts"], "contradicts", rect=True),
            _dot(RELATION_COLORS["depends_on"],  "depends_on",  rect=True),
            _dot(RELATION_COLORS["prevents"],    "prevents",    rect=True),
        ])
    return (
        "<div style='font-size:0.8em;color:#cbd5e1;margin-bottom:8px;"
        "display:flex;gap:10px;flex-wrap:wrap;align-items:center'>"
        + " ".join(parts) + "</div>"
    )
