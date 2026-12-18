"""
Shared constants for the Knowledge Compiler web UI.

Centralising colors and model names here means a single edit propagates to
the graph renderer, chat panel, stats view, and sidebar simultaneously.
"""
from typing import Dict

from llm_client import (
    DEFAULT_EXTRACTION_MODEL, DEFAULT_REASONER_MODEL, DEFAULT_EMBEDDING_MODEL,
)

# ── Data paths ────────────────────────────────────────────────────────────────
DB_DIR = "./data"
DATASET_DIR = "./dataset_local"

# ── Model names ───────────────────────────────────────────────────────────────
EXTRACTION_MODEL = DEFAULT_EXTRACTION_MODEL   # env: KC_EXTRACTION_MODEL
REASONER_MODEL = DEFAULT_REASONER_MODEL       # env: KC_REASONER_MODEL
EMBEDDING_MODEL = DEFAULT_EMBEDDING_MODEL     # env: KC_EMBEDDING_MODEL

# ── Visual palette ────────────────────────────────────────────────────────────
RELATION_COLORS: Dict[str, str] = {
    "causes":       "#f59e0b",
    "fixes":        "#10b981",
    "prevents":     "#34d399",
    "mitigates":    "#6ee7b7",
    "contradicts":  "#ef4444",
    "depends_on":   "#8b5cf6",
    "part_of":      "#6366f1",
    "similar_to":   "#64748b",
    "implements":   "#06b6d4",
    "enables":      "#0ea5e9",
    "increases":    "#f97316",
    "decreases":    "#22c55e",
    "trades_off":   "#a855f7",
    "used_in":      "#94a3b8",
    "implies":      "#7c3aed",
}

# v6.8: bridge-tier coloring is an alternate edge palette toggled from the
# sidebar. Same-subdomain edges fade into neutral grey; cross-subdomain bridges
# are visible-but-not-loud cyan; cross-pillar bridges are attention-getting rose.
BRIDGE_TIER_COLORS: Dict[str, str] = {
    "same_subdomain":  "#64748b",
    "cross_subdomain": "#06b6d4",
    "cross_pillar":    "#f43f5e",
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
