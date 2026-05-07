"""
Dataset Cleanup tab renderer (v6.8).

Runs `tools/yaml_linter.py --json` as a subprocess, parses the structured
findings, and renders an actionable filterable list. Each row offers a
"Focus" action that selects the affected node in the graph view.

The linter result is cached in session state so the subprocess only runs on
initial load and on explicit "Re-run linter" clicks. The full 4-panel editor
that's planned for a later sprint will reuse the same finding-list pattern.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st


def render_cleanup_tab(nodes_data: dict, edges_data: list, dataset_root: str) -> None:
    """Top-level renderer; called once per Streamlit re-run from web_ui.py."""

    col_actions, col_summary = st.columns([1, 3])
    with col_actions:
        if st.button("🔄 Re-run linter", use_container_width=True):
            st.session_state.pop("_lint_findings", None)
            st.session_state.pop("_lint_summary", None)
            st.session_state.pop("_lint_error", None)
            st.rerun()

    findings, summary, lint_err = _get_or_run_linter(dataset_root)

    if lint_err:
        with col_summary:
            st.error(f"Linter invocation failed: {lint_err}")
        return

    with col_summary:
        if summary or findings:
            errs = sum(1 for f in findings if f.get("severity") == "error")
            warns = sum(1 for f in findings if f.get("severity") == "warning")
            passed = summary.get("passed", 0)
            failed = summary.get("failed", 0)
            total = passed + failed
            st.markdown(
                f"**{errs}** errors · **{warns}** warnings · "
                f"linter: **{passed}/{total}** files passing"
            )

    if not findings:
        st.success("No linter findings — corpus is clean. ✨")
        return

    # ── Filter controls ───────────────────────────────────────────────────────
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        severity_filter = st.multiselect(
            "Severity",
            ["error", "warning"],
            default=["error", "warning"],
        )
    with col_f2:
        file_filter = st.text_input(
            "File contains",
            placeholder="e.g. linear_algebra",
        )
    with col_f3:
        message_filter = st.text_input(
            "Message contains",
            placeholder="e.g. context_scope",
        )

    filtered = [
        f for f in findings
        if f.get("severity") in severity_filter
        and (not file_filter or file_filter.lower() in f.get("file_path", "").lower())
        and (not message_filter or message_filter.lower() in f.get("message", "").lower())
    ]

    st.caption(f"Showing **{len(filtered)}** of {len(findings)} findings.")

    if not filtered:
        st.info("No findings match the active filters.")
        return

    # Pre-build slug→node_id map once per render so per-row resolution is cheap.
    slug_index = _build_slug_index(nodes_data)

    for i, finding in enumerate(filtered):
        _render_finding_row(i, finding, nodes_data, slug_index)


# ── Linter integration ────────────────────────────────────────────────────────

def _get_or_run_linter(
    dataset_root: str,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Optional[str]]:
    """Returns (findings, summary, error_message). Result is cached in session state."""
    if "_lint_findings" in st.session_state:
        return (
            st.session_state._lint_findings,
            st.session_state._lint_summary,
            st.session_state.get("_lint_error"),
        )

    findings: List[Dict[str, Any]] = []
    summary: Dict[str, Any] = {}
    err_msg: Optional[str] = None

    with st.spinner("Running linter…"):
        try:
            result = subprocess.run(
                [
                    sys.executable, "tools/yaml_linter.py",
                    "--dataset", dataset_root, "--json",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.stdout.strip():
                data = json.loads(result.stdout)
                findings = data.get("findings", []) or []
                summary = data.get("summary", {}) or {}
            else:
                err_msg = (
                    "Linter produced no output. "
                    f"stderr: {(result.stderr or '').strip()[:200]}"
                )
        except subprocess.TimeoutExpired:
            err_msg = "Linter timed out after 60 seconds."
        except json.JSONDecodeError as e:
            err_msg = f"Linter output was not valid JSON: {e}"
        except Exception as e:
            err_msg = f"{type(e).__name__}: {e}"

    st.session_state._lint_findings = findings
    st.session_state._lint_summary = summary
    st.session_state._lint_error = err_msg
    return findings, summary, err_msg


# ── Finding row rendering ─────────────────────────────────────────────────────

def _render_finding_row(
    idx: int,
    finding: Dict[str, Any],
    nodes_data: Dict[str, Any],
    slug_index: Dict[str, str],
) -> None:
    """Single-row rendering with severity icon, file path, message, and actions."""
    severity = finding.get("severity", "warning")
    icon = "🔴" if severity == "error" else "🟡"

    file_path = finding.get("file_path", "")
    message = finding.get("message", "")

    target_node_id = _try_resolve_node(file_path, slug_index)

    with st.container(border=True):
        col_text, col_actions = st.columns([5, 1])

        with col_text:
            short_path = _shorten_path(file_path)
            st.markdown(
                f"{icon} **{short_path}**" if short_path else f"{icon} _(global finding)_"
            )
            st.caption(message)

        with col_actions:
            if target_node_id:
                if st.button("Focus", key=f"cleanup_focus_{idx}", use_container_width=True):
                    st.session_state.focus_target = target_node_id
                    st.rerun()
            if file_path and st.button(
                "Show path", key=f"cleanup_path_{idx}", use_container_width=True
            ):
                st.session_state[f"_show_path_{idx}"] = True

        if st.session_state.get(f"_show_path_{idx}"):
            st.code(file_path, language=None)


# ── Helpers ───────────────────────────────────────────────────────────────────

# An atomic file's basename looks like "01.01.02.0405_dot_product.md".
# The leading numeric prefix is followed by an underscore and the slug suffix
# we want to match against KIR string IDs.
_ATOMIC_STEM_RE = re.compile(r"^\d{2}(?:\.\d{2}){0,2}\.\d{4}_(.+)$")


def _build_slug_index(nodes_data: Dict[str, Any]) -> Dict[str, str]:
    """Maps slug-suffix → node_id for atomic files.

    Node IDs in this graph look like "concept_dot_product" / "pattern_..." /
    "failure_...". The slug suffix from the file name (e.g. "dot_product") is
    a substring of the node_id, so we index by the trailing slug part.
    """
    out: Dict[str, str] = {}
    for nid in nodes_data.keys():
        # Strip the leading "concept_" / "pattern_" / "failure_" prefix.
        for prefix in ("concept_", "pattern_", "failure_"):
            if nid.startswith(prefix):
                out[nid[len(prefix):]] = nid
                break
    return out


def _try_resolve_node(
    file_path: str,
    slug_index: Dict[str, str],
) -> Optional[str]:
    """Best-effort mapping from a finding's file_path to a node_id.

    The match is approximate: glossaries, files where the slug got
    canonicalized via merge, and global findings without a file_path will
    return None — Focus button just doesn't appear in those cases.
    """
    if not file_path:
        return None
    stem = Path(file_path).stem  # e.g. "01.01.02.0405_dot_product"
    m = _ATOMIC_STEM_RE.match(stem)
    if m is None:
        return None
    slug = m.group(1)
    if slug in slug_index:
        return slug_index[slug]
    # Fallback: try suffix match (handles canonical-name drift).
    for known_slug, nid in slug_index.items():
        if known_slug.endswith(slug) or slug.endswith(known_slug):
            return nid
    return None


def _shorten_path(file_path: str) -> str:
    """Returns the last 3 path segments so the row stays readable."""
    if not file_path:
        return ""
    parts = Path(file_path).parts
    if len(parts) <= 3:
        return file_path
    return "/".join(parts[-3:])
