# Phase 2C — Simplification Audit

Per [phase1_decision.md](phase1_decision.md): Outcome C — remove intent-aware direction selection.

---

## Files touched

| File | Net Δ lines | Change category |
|---|---:|---|
| `reasoner.py` | −43 | direction selector + intent extraction removed |
| `reasoning/law_enforcer.py` | −2, signature change | `intent` param removed; Law 1 unconditional |
| `extraction/prompt_templates.py` | −7 | `get_reasoning_intent_prompt()` removed (unused) |
| `domain_prompts.json` | −1 | `reasoning.intent_analysis_prompt` removed (was unused; reasoner uses an inline prompt) |
| `tools/analyze_evaluation.py` | −23 | intent distribution table, surprise-detection, `_intent_label()` all removed |
| `graph/compilation_cache.py` | net 0; docstring update | docstring no longer references `intent_analysis_prompt` |

**Total:** `7 files, 42 insertions, 98 deletions = −56 net lines` (`git diff --shortstat`).

---

## What was removed in detail

### 1. `reasoner.py`

**Direction selection (lines ~117 of v7.11):**
```python
# REMOVED:
direction = "both" if intent == "root_cause" else "forward"
# REPLACED WITH inline literal:
subgraph = self._traversal.get_subgraph(sorted(entry_node_ids), "both")
```

**Intent extraction from `_analyze_query` prompt:**
```python
# REMOVED line from the LLM JSON spec:
"- 'intent': (root_cause, fix, alternative, explanation)\n"
```

**`_coerce_analysis` intent normalization (8 lines):**
```python
# REMOVED:
intent = raw.get("intent")
if isinstance(intent, dict):
    raw["intent"] = next(iter(intent.keys()), "explanation")
elif intent is None:
    raw["intent"] = "explanation"
elif not isinstance(intent, str):
    raw["intent"] = str(intent)
```

**`ask()` intent variable + result/callback fields:**
- `intent = analysis.get("intent", "explanation")` — removed.
- `result["intent"]` — kept as literal stub `"removed_in_v7.12"` for backward-compat in downstream eval JSONs.
- `trace_callback({"intent": ..., ...})` — `"intent"` key dropped from the trace payload.

**Docstring**: reasoner module docstring updated to reflect v7.12 simplification; references to v7.11 Phase 2 revert removed.

### 2. `reasoning/law_enforcer.py`

**Public API change (`enforce`):**
```python
# Before (v7.11):
def enforce(self, nodes, edges, intent: str, query, entry_node_ids=None): ...
# After (v7.12):
def enforce(self, nodes, edges, query, entry_node_ids=None): ...
```

Callers updated: `reasoner.py:135` was the only caller.

**Private helper (`_is_hardcoded_violation`):**
```python
# Before:
if intent == "root_cause" and relation == "causes" and src["_rank"] > 1:
    return True
# After:
if relation == "causes" and src["_rank"] > 1:
    return True
```

Law 1 is now unconditional. Behaviorally equivalent to v7.11 because every v7.11 query had `intent == "root_cause"`. Code comment updated to record the change.

### 3. `extraction/prompt_templates.py`

`get_reasoning_intent_prompt()` was unused (only callsite was in v7.11's Phase 2 prompt-loading attempt, also reverted). Removed entirely.

### 4. `domain_prompts.json`

`reasoning.intent_analysis_prompt` key removed. This key was added in v7.11 Phase 2 but never wired up — the reasoner uses an inline prompt in `_analyze_query`. Removal is a no-op at runtime.

### 5. `tools/analyze_evaluation.py`

- `_intent_label()` helper — removed.
- "Intent distribution" line in per-folder section — removed.
- "Intent classified as:" line in per-question rendering — removed.
- "Surprise: every question classified as `X` intent" detection in `_detect_one_surprise` — removed.

Smoke-tested by re-rendering `logs/v7.11/eval/mechanics.json` through `_format_folder_section`; no traceback. Historical eval JSONs (which still have `"intent": "root_cause"` per-question fields) are parsed but the intent value is now ignored.

### 6. `graph/compilation_cache.py`

Module docstring and `_compute_compilation_version` docstring updated to drop the `intent_analysis_prompt` reference. Hash computation logic unchanged — still excludes the entire `reasoning` subtree from the extraction-relevance fingerprint.

---

## API surface deltas

| Caller / consumer | Field/method that changed | Effect |
|---|---|---|
| `cli/query_runner.py:272` | reads `result["intent"]` | Receives literal stub `"removed_in_v7.12"` instead of an LLM label. Continues to write to per-question JSON output. |
| Per-question JSON output schema (`q["intent"]`) | string | Was a label like `"root_cause"`; now the literal `"removed_in_v7.12"`. Historical JSONs are still readable by the analyzer. |
| `LawEnforcer.enforce()` signature | dropped `intent` positional arg | Caller (`reasoner.py`) updated. No other callers. |
| `IRPrompts.get_reasoning_intent_prompt()` | method removed | Had no callers; safe deletion. |

The trace-callback payload also dropped the `intent` key. The only known consumer is `cli_runner.run_batch_queries` (passes a callback that records traversal metadata for debug logs); it does not read the `intent` key.

---

## Functions / classes deleted entirely

- `IRPrompts.get_reasoning_intent_prompt()` — full method.
- `tools/analyze_evaluation._intent_label()` — full function.

No other top-level deletions.

---

## What was deliberately KEPT

- **`intent` field in per-question JSON output**: kept as the literal string `"removed_in_v7.12"`. This makes Outcome C visible in any eval JSON written under v7.12, and lets historical v7.10/v7.11 JSONs (with real intent labels) parse through the same tools unchanged.
- **`functional_role` extraction in `_analyze_query`**: still used by `_traversal.get_entry_nodes` for role-bias scoring. Untouched.
- **`entities` extraction**: still drives entry-node selection. Untouched.
- **Law 2 in `_is_hardcoded_violation`** (radiation × mechanical_logic affinity): not intent-dependent, untouched.
- **Structured-laws path** (`_is_structured_law_violation`): not intent-dependent, untouched.

---

## Smoke test

```
$ python3 main.py --path ./dataset_v7 --keep-graph --query "What is the dot product of vectors [2, 3] and [4, 1]?"
[!] ANSWER:
The dot product of vectors [2, 3] and [4, 1] is calculated by multiplying corresponding components and summing them: (2×4) + (3×1) = 8 + 3 = 11.

### Final Answer
```yaml
value: 11.0
unit: ""
```
```

VEC-Q2 pass on single-query path. Ready for Phase 3 full re-baseline.
