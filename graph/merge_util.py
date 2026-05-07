"""
Post-processing graph cleanup for Knowledge Compiler.

Fixes two structural problems that LLM extraction commonly produces:
  1. Duplicate nodes — same concept extracted with different IDs across chunks
     (e.g. concept_pll vs concept_phase_locked_loop).  Duplicates fragment
     citations and edge weights, degrading BFS traversal quality.
  2. Self-loop edges — hallucinated relations where source == target.

Algorithm (merge_duplicate_nodes):
  - Groups nodes by normalised name (lowercase, collapse non-alphanumeric to space).
  - For each group with >1 member: elects the node with the most edges as canonical.
  - Redirects every edge that touches a non-canonical node to the canonical ID.
  - Merges source_files, sums citation_count, and re-runs Additive Bonus Consensus
    on weight for edges that now share the same (source, relation, target) triple.
  - Removes resulting self-loops.
  - Promotes functional_role and layer from non-canonical nodes if canonical lacks them.
  - Deletes all non-canonical duplicate nodes from the DB.

Schema resilience: edge SELECT/INSERT uses PRAGMA table_info(edges) so future
columns (bridge_tier, causality_type, etc.) are preserved automatically during
the wipe-and-reinsert deduplication pass.
"""
import json
import logging
import re
import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger("merge_util")


# ── Name normalisation ────────────────────────────────────────────────────────

def _normalise(name: str) -> str:
    """Lowercases and collapses all non-alphanumeric runs to a single space."""
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


# ── Consensus weight helper ───────────────────────────────────────────────────

def _consensus_weight(confidence: float, n_sources: int) -> float:
    """Additive Bonus Consensus (v7): weight = min(1.0, confidence + 0.05*(n-1))."""
    return min(1.0, confidence + 0.05 * (n_sources - 1))


# ── Main public function ──────────────────────────────────────────────────────

_NULL_SENTINELS = {"none", "null", "unknown", "n/a", "undefined", ""}


def remove_null_edges(db_path: str) -> int:
    """Deletes edges whose source or target is a null-sentinel string.

    Returns the number of edges removed.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id, source, target FROM edges")
    to_delete = [
        row[0] for row in cursor.fetchall()
        if str(row[1]).strip().lower() in _NULL_SENTINELS
        or str(row[2]).strip().lower() in _NULL_SENTINELS
    ]
    if to_delete:
        cursor.executemany("DELETE FROM edges WHERE id = ?", [(eid,) for eid in to_delete])
        conn.commit()
        logger.info(f"Removed {len(to_delete)} null-endpoint edges.")
    conn.close()
    return len(to_delete)


def merge_duplicate_nodes(db_path: str) -> Dict[str, Any]:
    """Merges duplicate nodes and removes self-loops in-place on *db_path*.

    Returns a summary dict with keys:
        groups_merged, nodes_removed, edges_redirected,
        edges_deduplicated, self_loops_removed.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # ── 1. Load all nodes ─────────────────────────────────────────────────────
    cursor.execute("SELECT id, name, type, layer, functional_role, domain, data FROM nodes")
    all_nodes = [dict(r) for r in cursor.fetchall()]

    # ── 2. Group by normalised name ───────────────────────────────────────────
    groups: Dict[str, List[Dict]] = {}
    for node in all_nodes:
        key = _normalise(node["name"] or node["id"])
        groups.setdefault(key, []).append(node)

    # ── 2b. Alias-driven group augmentation ──────────────────────────────────
    # A node's aliases list may contain the primary name of another node in a
    # different group — these are synonyms that name-normalisation alone misses
    # (e.g. 'PLL' as alias on a node named 'Phase-Locked Loop', where another
    # node is called 'PLL').
    node_by_id = {n["id"]: n for n in all_nodes}
    merge_directives: List[Tuple[str, str]] = []  # (src_key, dst_key)

    for node in all_nodes:
        try:
            data_dict = json.loads(node.get("data") or "{}")
            raw_aliases = data_dict.get("aliases", [])
        except (json.JSONDecodeError, TypeError):
            raw_aliases = []

        own_key = _normalise(node["name"] or node["id"])
        for alias in raw_aliases:
            alias_norm = _normalise(str(alias))
            if not alias_norm or alias_norm == own_key:
                continue
            if alias_norm in groups and own_key in groups:
                merge_directives.append((own_key, alias_norm))

    applied: Set[Tuple[str, str]] = set()
    for src_key, dst_key in merge_directives:
        if src_key == dst_key or src_key not in groups or dst_key not in groups:
            continue
        pair = (min(src_key, dst_key), max(src_key, dst_key))
        if pair in applied:
            continue
        applied.add(pair)
        existing_ids = {m["id"] for m in groups[dst_key]}
        for n in groups.pop(src_key):
            if n["id"] not in existing_ids:
                groups[dst_key].append(n)
                existing_ids.add(n["id"])
        logger.debug(f"Alias-driven merge: '{src_key}' → '{dst_key}'")

    duplicate_groups = {k: v for k, v in groups.items() if len(v) > 1}
    logger.info(f"Found {len(duplicate_groups)} duplicate groups covering "
                f"{sum(len(v) for v in duplicate_groups.values())} nodes.")

    # ── 3. Build redirect map: non-canonical → canonical ─────────────────────
    redirect: Dict[str, str] = {}  # old_id → canonical_id

    for key, members in duplicate_groups.items():
        # Elect canonical: node with most edges (highest connectivity).
        cursor.execute(
            "SELECT source AS nid, COUNT(*) AS cnt FROM edges WHERE source IN ({}) "
            "GROUP BY source UNION ALL "
            "SELECT target, COUNT(*) FROM edges WHERE target IN ({}) GROUP BY target".format(
                ",".join("?" * len(members)),
                ",".join("?" * len(members)),
            ),
            [m["id"] for m in members] * 2,
        )
        degree: Dict[str, int] = {}
        for row in cursor.fetchall():
            degree[row["nid"]] = degree.get(row["nid"], 0) + row["cnt"]

        canonical = max(members, key=lambda m: degree.get(m["id"], 0))

        # Promote functional_role / layer from siblings if canonical lacks them.
        needs_update = False
        for sibling in members:
            if sibling["id"] == canonical["id"]:
                continue
            redirect[sibling["id"]] = canonical["id"]
            if not canonical["functional_role"] and sibling["functional_role"]:
                canonical["functional_role"] = sibling["functional_role"]
                needs_update = True
            if (not canonical["layer"] or canonical["layer"] == "rtl") and sibling["layer"] not in (None, "rtl"):
                canonical["layer"] = sibling["layer"]
                needs_update = True

        if needs_update:
            data_dict = json.loads(canonical["data"])
            data_dict["functional_role"] = canonical["functional_role"]
            data_dict["layer"] = canonical["layer"]
            cursor.execute(
                "UPDATE nodes SET functional_role=?, layer=?, data=? WHERE id=?",
                (canonical["functional_role"], canonical["layer"],
                 json.dumps(data_dict), canonical["id"]),
            )

    nodes_removed_count = len(redirect)

    # ── 4. Load all edges (columns discovered dynamically to survive schema additions) ──
    edge_cols = [row[1] for row in cursor.execute("PRAGMA table_info(edges)")]
    cursor.execute(f"SELECT {', '.join(edge_cols)} FROM edges")
    all_edges = [dict(zip(edge_cols, row)) for row in cursor.fetchall()]

    # ── 5. Redirect edge endpoints ────────────────────────────────────────────
    edges_redirected = 0
    for edge in all_edges:
        new_src = redirect.get(edge["source"], edge["source"])
        new_tgt = redirect.get(edge["target"], edge["target"])
        if new_src != edge["source"] or new_tgt != edge["target"]:
            edge["source"] = new_src
            edge["target"] = new_tgt
            edges_redirected += 1

    # ── 6. Remove self-loops ──────────────────────────────────────────────────
    before_self = len(all_edges)
    all_edges = [e for e in all_edges if e["source"] != e["target"]]
    self_loops_removed = before_self - len(all_edges)

    # ── 7. Deduplicate edges sharing same (source, relation, target) ──────────
    # Merge by summing citations, unioning source_files, recomputing weight.
    canonical_edge: Dict[Tuple, Dict] = {}
    for edge in all_edges:
        key = (edge["source"], edge["relation"], edge["target"])
        if key not in canonical_edge:
            canonical_edge[key] = edge
        else:
            existing = canonical_edge[key]
            # Merge citations.
            existing["citation_count"] += edge["citation_count"]
            # Union source_files.
            try:
                sf_existing = set(json.loads(existing["source_files"] or "[]"))
                sf_new = set(json.loads(edge["source_files"] or "[]"))
                existing["source_files"] = json.dumps(sorted(sf_existing | sf_new))
            except (json.JSONDecodeError, TypeError):
                pass
            # Re-run consensus using the original confidence from the data blob.
            try:
                _d = json.loads(existing["data"])
                _confidence = float(_d.get("confidence", existing["weight"]))
            except (json.JSONDecodeError, TypeError, KeyError):
                _confidence = existing["weight"]
            try:
                _n_sources = len(json.loads(existing.get("source_files") or "[]"))
            except (json.JSONDecodeError, TypeError):
                _n_sources = max(1, existing["citation_count"])
            existing["weight"] = _consensus_weight(_confidence, max(1, _n_sources))
            # Update the data blob.
            try:
                d = json.loads(existing["data"])
                d["citation_count"] = existing["citation_count"]
                d["weight"] = existing["weight"]
                existing["data"] = json.dumps(d)
            except (json.JSONDecodeError, TypeError):
                pass

    deduped_edges = list(canonical_edge.values())
    edges_deduplicated = len(all_edges) - len(deduped_edges)

    # ── 8. Write merged edges back (dynamic columns — schema-resilient) ──────
    # Fill any missing columns with None so named-placeholder INSERT works even
    # for columns added after the edges were originally written.
    for _e in deduped_edges:
        for _col in edge_cols:
            _e.setdefault(_col, None)
    placeholders = ", ".join(f":{c}" for c in edge_cols)
    col_list_str = ", ".join(edge_cols)
    cursor.execute("DELETE FROM edges")
    cursor.executemany(
        f"INSERT INTO edges ({col_list_str}) VALUES ({placeholders})",
        deduped_edges,
    )

    # ── 9. Delete non-canonical nodes ─────────────────────────────────────────
    if redirect:
        cursor.executemany(
            "DELETE FROM nodes WHERE id = ?",
            [(old_id,) for old_id in redirect],
        )

    conn.commit()
    conn.close()

    summary = {
        "groups_merged":      len(duplicate_groups),
        "nodes_removed":      nodes_removed_count,
        "edges_redirected":   edges_redirected,
        "edges_deduplicated": edges_deduplicated,
        "self_loops_removed": self_loops_removed,
    }
    logger.info(f"Merge complete: {summary}")
    return summary


def print_merge_summary(summary: Dict[str, Any]) -> None:
    """Prints a human-readable summary of a merge_duplicate_nodes() run."""
    print("\n[CLEANUP] Graph merge results")
    print(f"  Duplicate groups merged : {summary['groups_merged']}")
    print(f"  Nodes removed           : {summary['nodes_removed']}")
    print(f"  Edges redirected        : {summary['edges_redirected']}")
    print(f"  Edges deduplicated      : {summary['edges_deduplicated']}")
    print(f"  Self-loops removed      : {summary['self_loops_removed']}")


def merge_explicit_pairs(db_path: str, pairs: List[Tuple[str, str]]) -> int:
    """Merges explicitly specified (keep_id, drop_id) node pairs.

    Redirects all edges touching drop_id to keep_id, removes resulting
    self-loops and duplicate (source, relation, target) triples, then
    deletes the drop_id node.  Returns the number of pairs merged.
    """
    if not pairs:
        return 0

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    merged = 0
    for keep_id, drop_id in pairs:
        cursor.execute("SELECT id FROM nodes WHERE id IN (?, ?)", (keep_id, drop_id))
        found = {r["id"] for r in cursor.fetchall()}
        if keep_id not in found or drop_id not in found:
            logger.warning(
                f"merge_explicit_pairs: skipping ({keep_id!r}, {drop_id!r}) — one or both nodes missing"
            )
            continue

        cursor.execute("UPDATE edges SET source=? WHERE source=?", (keep_id, drop_id))
        cursor.execute("UPDATE edges SET target=? WHERE target=?", (keep_id, drop_id))
        # Remove self-loops created by the merge
        cursor.execute("DELETE FROM edges WHERE source = target")
        # Deduplicate edges with identical (source, relation, target), keeping the one
        # with the highest weight so the best-evidence edge survives.
        cursor.execute("""
            DELETE FROM edges WHERE rowid NOT IN (
                SELECT rowid FROM (
                    SELECT rowid, MAX(weight)
                    FROM edges
                    GROUP BY source, relation, target
                )
            )
        """)
        cursor.execute("DELETE FROM nodes WHERE id=?", (drop_id,))
        merged += 1
        logger.info(f"merge_explicit_pairs: {drop_id!r} merged into {keep_id!r}")

    conn.commit()
    conn.close()
    return merged
