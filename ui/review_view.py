"""
Manual Review tab renderer.

Auto-discovers every `logs/v*/` subdir that has an `eval/` or `raw/` directory
of per-question `--report-json` output, lets the user pick which baseline to
review (default: newest), and persists verdict + score + tags + notes per
baseline at `logs/<baseline>/manual_reviews.json` via atomic writes.

The persistence file is keyed by `<file_stem>::<question_id>`; missing keys
mean unreviewed. Each baseline gets its own reviews file, so switching
baselines doesn't mix judgments across runs.

The "Show entry nodes in graph" button reuses the v6.8 graph view's
`focus_target` / `highlight_nodes` session-state mechanism — no graph-view
changes required.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import streamlit as st


# ── Baseline discovery ────────────────────────────────────────────────────────

_LOGS_ROOT = Path("logs")


def _scan_baselines() -> List[Dict[str, Any]]:
    """Find every `logs/v*/` subdir with per-question JSONs under `eval/` or
    `raw/`. Returns newest-first (lex-sorted descending — works for the
    current v7.6.x → v7.8 set; revisit if v7.10 lands).

    Each entry: `{"name": "v7.8", "raw_dir": Path, "reviews_path": Path}`.
    """
    out: List[Dict[str, Any]] = []
    if not _LOGS_ROOT.is_dir():
        return out
    for vdir in sorted(_LOGS_ROOT.glob("v*"), reverse=True):
        if not vdir.is_dir():
            continue
        for sub_name in ("eval", "raw"):
            sub = vdir / sub_name
            if sub.is_dir() and any(sub.glob("*.json")):
                out.append({
                    "name": vdir.name,
                    "raw_dir": sub,
                    "reviews_path": vdir / "manual_reviews.json",
                })
                break
    return out


# ── Constants ─────────────────────────────────────────────────────────────────

VERDICT_OPTIONS = ["correct", "partial", "wrong", "skip"]
VERDICT_LABELS = {
    "correct": "✓ Correct",
    "partial": "⚠ Partial",
    "wrong":   "✗ Wrong",
    "skip":    "⊘ Skip",
}

# Predefined tags from the patterns observed during the v7.7 evaluation.
# Free-text additions are accepted via the "Custom tag" input.
PREDEFINED_TAGS = [
    "extraction artifact",
    "right answer wrong reasoning",
    "missed contradiction",
    "hedging when should arbitrate",
    "trace doesn't match answer",
    "wrong numeric value",
    "good cross-domain composition",
    "noisy traversal but correct synthesis",
    "low-quality citation",
    "missing entry node",
    "needs corpus addition",
]


# ── Public entry point ────────────────────────────────────────────────────────

def _toggle_hide_chat() -> None:
    """Button callback. Runs before widgets re-instantiate, so it may safely
    mutate the `hide_chat` key that the sidebar toggle is bound to."""
    st.session_state.hide_chat = not bool(st.session_state.get("hide_chat", False))


def render_review_tab(nodes_data: Dict[str, Any]) -> None:
    """Top-level renderer; called once per Streamlit re-run from web_ui.py."""

    title_col, toggle_col = st.columns([4, 1])
    with title_col:
        st.markdown("### 🔍 Manual Review")
    with toggle_col:
        chat_hidden = bool(st.session_state.get("hide_chat", False))
        btn_label = "▶ Show chat" if chat_hidden else "◀ Hide chat"
        st.button(
            btn_label,
            key="rv_toggle_chat",
            on_click=_toggle_hide_chat,
            use_container_width=True,
            help="Collapse the Reasoning Engine column for more review space.",
        )

    baselines = _scan_baselines()
    if not baselines:
        st.warning(
            "No baselines found. Expected `logs/v*/eval/*.json` or "
            "`logs/v*/raw/*.json` from a `--report-json` run."
        )
        return

    # Default: newest (index 0). Persist user's choice across reruns.
    names = [b["name"] for b in baselines]
    default_name = st.session_state.get("rv_baseline", names[0])
    if default_name not in names:
        default_name = names[0]
    selected_name = st.selectbox(
        "Baseline",
        names,
        index=names.index(default_name),
        key="rv_baseline",
        help="Pick which evaluation run to review. Defaults to the newest.",
    )
    baseline = next(b for b in baselines if b["name"] == selected_name)
    raw_dir = baseline["raw_dir"]
    reviews_path = baseline["reviews_path"]

    # When the user switches baseline, drop the stale currently-selected
    # question key so the list re-initialises to the new baseline's first
    # pending question instead of an Error-not-found state.
    if st.session_state.get("rv_last_baseline") != selected_name:
        st.session_state.rv_last_baseline = selected_name
        st.session_state.pop("rv_current_key", None)

    st.caption(f"Reading `{raw_dir}` · reviews → `{reviews_path}`")

    questions = _load_all_questions(raw_dir)
    if not questions:
        st.warning(f"No questions found in `{raw_dir}`.")
        return

    reviews = _load_reviews(reviews_path)

    col_list, col_detail = st.columns([1, 4], gap="medium")
    with col_list:
        _render_question_list(questions, reviews)
    with col_detail:
        _render_current_question(questions, reviews, nodes_data, reviews_path)


# ── Loading / persistence ─────────────────────────────────────────────────────

@st.cache_data(ttl=10)
def _load_all_questions(raw_dir: Path) -> List[Dict[str, Any]]:
    """Load every question across all per-question JSONs in deterministic
    file order.

    Question IDs (`q["id"]`) are not globally unique — e.g. `Q9` appears in
    both `complex_analysis.json` and `linear_algebra.json`. We attach a stable
    `_review_key = "<file_stem>::<qid>"` that is used for widget keys, session
    state, and the persistence map. Display still uses the bare `id`.

    `raw_dir` is a cache key — switching baselines uses a different entry.
    """
    out: List[Dict[str, Any]] = []
    for path in sorted(raw_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        folder_label = path.stem.replace("_questions", "").replace("_", " ")
        run_ts = data.get("run_timestamp", "")
        commit = data.get("git_commit", "")
        for q in data.get("questions", []):
            q = dict(q)
            q["_folder"] = folder_label
            q["_eval_run"] = run_ts
            q["_git_commit"] = commit
            q["_review_key"] = f"{path.stem}::{q.get('id', '')}"
            out.append(q)
    return out


def _load_reviews(reviews_path: Path) -> Dict[str, Any]:
    if reviews_path.exists():
        try:
            return json.loads(reviews_path.read_text(encoding="utf-8"))
        except Exception:
            return _init_reviews()
    return _init_reviews()


def _init_reviews() -> Dict[str, Any]:
    return {
        "evaluation_run": "",
        "git_commit": "",
        "reviewer": os.environ.get("USER", "anonymous"),
        "last_updated": "",
        "reviews": {},
    }


def _save_reviews(
    reviews: Dict[str, Any],
    eval_run: str,
    git_commit: str,
    reviews_path: Path,
) -> None:
    """Atomically rewrite the reviews JSON (tmp file + rename)."""
    reviews["evaluation_run"] = eval_run
    reviews["git_commit"] = git_commit
    reviews["last_updated"] = datetime.now(timezone.utc).isoformat()
    reviews_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = reviews_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(reviews, indent=2), encoding="utf-8")
    tmp.replace(reviews_path)


# ── Sidebar: question list + filters + progress ───────────────────────────────

def _render_question_list(
    questions: List[Dict[str, Any]],
    reviews: Dict[str, Any],
) -> None:
    n_total = len(questions)
    n_reviewed = sum(1 for q in questions if q["_review_key"] in reviews["reviews"])
    pct = n_reviewed / n_total if n_total else 0.0

    st.metric("Progress", f"{n_reviewed} / {n_total}", f"{pct:.0%} reviewed")
    st.progress(pct)
    st.divider()

    st.caption("Filters")
    show_reviewed = st.checkbox("Show reviewed", value=True, key="rv_show_reviewed")
    show_pending = st.checkbox("Show pending", value=True, key="rv_show_pending")

    folders = sorted({q["_folder"] for q in questions})
    folder_filter = st.multiselect(
        "Folders", folders, default=folders,
        placeholder="Filter by folder",
        label_visibility="collapsed",
        key="rv_folder_filter",
    )
    type_filter = st.radio(
        "Type", ["All", "Numeric", "Qualitative"],
        horizontal=True, label_visibility="collapsed",
        key="rv_type_filter",
    )
    outcome_filter = st.radio(
        "Auto-result",
        ["All", "PASS", "FAIL"],
        horizontal=True,
        key="rv_outcome_filter",
        help="Filters by the eval-time auto-result. "
             "Restricting to PASS or FAIL hides qualitative questions "
             "(which have no auto-result).",
    )

    filtered: List[Dict[str, Any]] = []
    for q in questions:
        is_reviewed = q["_review_key"] in reviews["reviews"]
        if is_reviewed and not show_reviewed:
            continue
        if not is_reviewed and not show_pending:
            continue
        if q["_folder"] not in folder_filter:
            continue
        if type_filter == "Numeric" and not q.get("is_numeric"):
            continue
        if type_filter == "Qualitative" and q.get("is_numeric"):
            continue
        if outcome_filter != "All":
            if not q.get("is_numeric"):
                continue
            passed = bool(q.get("passes_numeric_check"))
            if outcome_filter == "PASS" and not passed:
                continue
            if outcome_filter == "FAIL" and passed:
                continue
        filtered.append(q)

    st.caption(f"Showing {len(filtered)} of {n_total}")

    # Default selection: first pending, else first overall.
    if "rv_current_key" not in st.session_state and questions:
        first_pending = next(
            (q for q in questions if q["_review_key"] not in reviews["reviews"]),
            questions[0],
        )
        st.session_state.rv_current_key = first_pending["_review_key"]

    for q in filtered:
        rkey = q["_review_key"]
        qid = q.get("id", "")
        verdict = reviews["reviews"].get(rkey, {}).get("verdict")
        icon = VERDICT_LABELS.get(verdict, "—")
        is_current = rkey == st.session_state.get("rv_current_key")

        topic = q.get("topic", "")
        if len(topic) > 28:
            topic = topic[:26] + "…"
        label = f"{icon} {qid} — {topic}"

        if st.button(
            label,
            key=f"rv_select_{rkey}",
            type=("primary" if is_current else "secondary"),
            use_container_width=True,
        ):
            st.session_state.rv_current_key = rkey
            st.rerun()


# ── Main panel: question detail + review form ─────────────────────────────────

def _render_current_question(
    questions: List[Dict[str, Any]],
    reviews: Dict[str, Any],
    nodes_data: Dict[str, Any],
    reviews_path: Path,
) -> None:
    current_key = st.session_state.get("rv_current_key")
    if not current_key:
        st.info("Select a question from the list to begin.")
        return

    current = next((q for q in questions if q["_review_key"] == current_key), None)
    if not current:
        st.error(f"Question {current_key} not found.")
        return

    current_id = current.get("id", "")
    existing_review = reviews["reviews"].get(current_key, {})

    # Always-full-width header
    st.markdown(f"#### `{current_id}` — {current.get('topic', '')}")
    st.caption(f"Folder: {current['_folder']}")

    # When chat is collapsed, the detail panel is wide enough to show the
    # question and the review form side-by-side. Otherwise stack vertically.
    chat_hidden = bool(st.session_state.get("hide_chat", False))

    if chat_hidden:
        col_q, col_form = st.columns([3, 2], gap="medium")
        with col_q:
            _render_question_block(current, current_key)
        with col_form:
            _render_review_form(
                current, current_id, current_key, existing_review,
                reviews, questions, reviews_path,
            )
    else:
        _render_question_block(current, current_key)
        st.divider()
        _render_review_form(
            current, current_id, current_key, existing_review,
            reviews, questions, reviews_path,
        )


def _render_question_block(current: Dict[str, Any], current_key: str) -> None:
    """Question text, auto-result metrics, answer, trace expander, focus button."""
    st.markdown("**Question:**")
    st.info(current.get("question_text", ""))

    if current.get("is_numeric"):
        col_a, col_b, col_c = st.columns(3)
        col_a.metric(
            "Expected",
            f"{current.get('expected_value')} {current.get('expected_unit', '') or ''}".strip(),
        )
        extracted = current.get("extracted_value")
        extracted_unit = current.get("extracted_unit") or ""
        if extracted is None:
            extracted_label = "—"
        else:
            extracted_label = f"{extracted} {extracted_unit}".strip()
        method = current.get("scoring_method", "?")
        col_b.metric("Extracted", extracted_label, help=f"scoring: {method}")
        passed = current.get("passes_numeric_check")
        col_c.metric("Auto-result", "✅ PASS" if passed else "❌ FAIL")
        unit_match = current.get("unit_match")
        if unit_match:
            st.caption(f"Unit match (WARN-only): `{unit_match}`")
    else:
        st.caption("**Type:** qualitative — manual review only")

    st.markdown("**Answer:**")
    answer = current.get("answer_text", "")
    if answer:
        st.markdown(f"> {answer}")
    else:
        st.markdown("*(no answer)*")

    with st.expander(f"Trace details ({current.get('edges_used_count', 0)} edges)"):
        col1, col2 = st.columns(2)
        col1.metric("Compute time", f"{current.get('compute_time_seconds', 0):.1f}s")
        col2.metric("Entry nodes", str(len(current.get("entry_nodes", []))))

        entry_nodes = current.get("entry_nodes", [])
        if entry_nodes:
            st.caption("Entry nodes:")
            st.code("\n".join(entry_nodes), language=None)

        trace_edges = current.get("trace_edges", []) or []
        if trace_edges:
            top = sorted(trace_edges, key=lambda e: e.get("weight", 0), reverse=True)[:10]
            st.caption("Top edges by weight:")
            for e in top:
                rel = e.get("relation", "")
                w = e.get("weight", 0) or 0
                tier = e.get("bridge_tier", "")
                st.markdown(
                    f"- `{e.get('source', '')}` —[{rel}]→ `{e.get('target', '')}` "
                    f"(w={w:.2f}, {tier})"
                )

    if st.button("📊 Show entry nodes in graph", key=f"rv_focus_{current_key}"):
        entry_nodes = current.get("entry_nodes", [])
        if entry_nodes:
            st.session_state.focus_target = entry_nodes[0]
            st.session_state.highlight_nodes = list(entry_nodes)
            st.rerun()


def _render_review_form(
    current: Dict[str, Any],
    current_id: str,
    current_key: str,
    existing_review: Dict[str, Any],
    reviews: Dict[str, Any],
    questions: List[Dict[str, Any]],
    reviews_path: Path,
) -> None:
    """Verdict buttons, score, tags, notes, and Save & Next / Next / Clear."""
    st.markdown("##### Your review")

    pending_state_key = f"rv_pending_verdict_{current_key}"
    pending_verdict = st.session_state.get(
        pending_state_key, existing_review.get("verdict")
    )

    st.caption("Verdict")
    # 2×2 grid keeps button labels readable when the form sits in the narrower
    # 40% inner column (chat-hidden side-by-side layout).
    row1 = st.columns(2)
    row2 = st.columns(2)
    grid = [row1[0], row1[1], row2[0], row2[1]]
    for i, v in enumerate(VERDICT_OPTIONS):
        is_selected = pending_verdict == v
        if grid[i].button(
            VERDICT_LABELS[v],
            key=f"rv_verdict_{current_key}_{v}",
            type=("primary" if is_selected else "secondary"),
            use_container_width=True,
        ):
            st.session_state[pending_state_key] = v
            st.rerun()

    if pending_verdict:
        st.caption(f"Pending: **{VERDICT_LABELS[pending_verdict]}**")

    score = st.slider(
        "Score (0–5, optional)",
        min_value=0, max_value=5,
        value=existing_review.get("score", 3),
        key=f"rv_score_{current_key}",
        help="0 = unusable, 5 = excellent. Optional refinement of the verdict.",
    )

    tags = st.multiselect(
        "Tags",
        PREDEFINED_TAGS,
        default=existing_review.get("tags", []),
        key=f"rv_tags_{current_key}",
        help="Common patterns. Helps spot recurring issues across the corpus.",
    )

    custom_tag = st.text_input(
        "Custom tag (optional)",
        key=f"rv_custom_tag_{current_key}",
        placeholder="Add a one-off tag if no preset fits",
    )
    final_tags = list(tags)
    if custom_tag and custom_tag.strip() and custom_tag.strip() not in final_tags:
        final_tags.append(custom_tag.strip())

    notes = st.text_area(
        "Notes",
        value=existing_review.get("notes", ""),
        key=f"rv_notes_{current_key}",
        height=100,
        placeholder="Free-form observations. Be specific.",
    )

    col_save, col_next, col_clear = st.columns([2, 1, 1])

    if col_save.button("💾 Save & Next", type="primary", use_container_width=True,
                       key=f"rv_save_{current_key}"):
        if not pending_verdict:
            st.warning("Pick a verdict first (Correct / Partial / Wrong / Skip).")
        else:
            reviews["reviews"][current_key] = {
                "question_id": current_id,
                "verdict": pending_verdict,
                "score": score,
                "tags": final_tags,
                "notes": notes,
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
            }
            _save_reviews(reviews, current["_eval_run"], current["_git_commit"], reviews_path)
            st.session_state.pop(pending_state_key, None)

            next_key = _find_next_pending(questions, reviews, current_key)
            if next_key:
                st.session_state.rv_current_key = next_key
            _load_all_questions.clear()
            st.rerun()

    if col_next.button("⏭ Next", use_container_width=True,
                       key=f"rv_next_{current_key}"):
        next_key = _find_next_pending(questions, reviews, current_key)
        if next_key:
            st.session_state.rv_current_key = next_key
            st.rerun()
        else:
            st.toast("No more pending questions.", icon="✅")

    if col_clear.button("🗑 Clear", use_container_width=True,
                        key=f"rv_clear_{current_key}"):
        if current_key in reviews["reviews"]:
            del reviews["reviews"][current_key]
            _save_reviews(reviews, current["_eval_run"], current["_git_commit"], reviews_path)
            st.session_state.pop(pending_state_key, None)
            _load_all_questions.clear()
            st.rerun()


# ── Navigation helper ─────────────────────────────────────────────────────────

def _find_next_pending(
    questions: List[Dict[str, Any]],
    reviews: Dict[str, Any],
    current_key: str,
) -> Optional[str]:
    """Next unreviewed _review_key after current_key, wrapping; None if all done."""
    keys = [q["_review_key"] for q in questions]
    try:
        idx = keys.index(current_key)
    except ValueError:
        return None
    for q in questions[idx + 1:]:
        if q["_review_key"] not in reviews["reviews"]:
            return q["_review_key"]
    for q in questions[:idx]:
        if q["_review_key"] not in reviews["reviews"]:
            return q["_review_key"]
    return None
