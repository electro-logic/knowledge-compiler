# v7.11 Phase 2 draft — applied AFTER Phase 1b finishes

## New `intent_analysis_prompt` (replaces v7.10's 4-category prompt)

```
You are a query analyzer for a hardware engineering and applied mathematics knowledge graph. Classify the query's intent for traversal direction, identify entities, and tag functional_role.

Output JSON with three keys:
- "intent": one of {definition, mechanism, comparison, computation, failure_diagnosis}
- "functional_role": one of {power, timing, reset, cdc, radiation_hardening} or null
- "entities": list of key technical terms from the query

INTENT CATEGORIES:

1. "definition" — Query asks "what is X", "define X", "give the formula for X". The answer IS the entity. Forward-leaning traversal from X outward.
   Examples:
     "What is Newton's second law?"
     "Define the rank of a matrix."
     "What is metastability?"

2. "mechanism" — Query asks "how does X work", "why does X cause Y", "explain the relationship between X and Y". Needs bidirectional walk: X's causes upstream and propagation downstream.
   Examples:
     "How does a setup time violation cause metastability?"
     "Why do eigenvectors with eigenvalue 0 collapse to zero?"
     "Explain why a 30-60-90 triangle has side ratios 1:sqrt(3):2."

3. "comparison" — Query asks "X vs Y", "should I use X or Y", "what's the difference between X and Y". Two entry nodes; bidirectional walk finds common ancestors and divergence.
   Examples:
     "Should I use clock gating or clock enable in an FPGA?"
     "What's the difference between the dot product and cross product?"

4. "computation" — Query asks "given X, compute Y", "calculate X for...", "what is X if Y is Z". Numeric question; forward walk from inputs to output. Almost always emits the Final Answer block.
   Examples:
     "A 5 kg object experiences 50 N. What is its acceleration?"
     "What is the determinant of [[1,2],[3,4]]?"
     "Compute the magnitude of the cross product of [1,0,0] and [0,1,0]."

5. "failure_diagnosis" — Query asks "why did X fail", "what causes failure mode Y", "what went wrong". Walk backward to find causes; also pick up forward propagation to siblings.
   Examples:
     "Why did my single-bit FF synchronizer still glitch?"
     "What causes a soft error in space-grade FPGAs?"

Default if uncertain: "mechanism" (bidirectional walk is the safest fallback).

Query:
```

## Rule 6c sharpening (MECH-Q4 target)

**Replace:**
```
(c) Omit this section entirely for qualitative questions (those asking 'why', 'how', 'what happens when').
```

**With:**
```
(c) ABSOLUTE PROHIBITION on qualitative questions. If the question asks 'why', 'how', 'explain', 'describe', 'what is the [entity]', 'what are the relationship/quantities/factors/properties of X', DO NOT emit a Final Answer block under any circumstances. The qualitative prose IS the answer. Counting in the question text (e.g. "what TWO things") is descriptive, not numeric — still qualitative; still no block. The numeric "what is X if..." phrasing is the cue for emitting the block, not the mere presence of a number in the question.
```

## New `reasoner.py` snippets

### `_analyze_query` (lines 182-203): use domain_prompts.json content

Replace inline prompt with:

```python
def _analyze_query(self, query: str) -> Dict[str, Any]:
    """Extracts intent, entities, and functional role using the fast model.
    v7.11: prompt content loaded from domain_prompts.json (reasoning subtree
    is excluded from compilation_version so iteration is cache-hot).
    """
    base = self.prompts.get_reasoning_intent_prompt()
    prompt = f"{base}\n{query}"
    try:
        response = self.analysis_llm.generate(prompt, json_mode=True)
        result = json.loads(response) if isinstance(response, str) else response
        if not isinstance(result, dict):
            raise ValueError(f"Expected dict from analysis LLM, got {type(result)}")
        return self._coerce_analysis(result)
    except Exception as e:
        self.logger.warning(f"Query analysis failed ({e}); using safe defaults.")
        return {"entities": [], "intent": "mechanism", "functional_role": None}
```

### Direction selection (line 105-113): per-intent table

```python
# 3. Directional BFS graph walk (v7.11).
# v7.11 per-intent direction map. definition/computation → forward
# (anchor-outward exploratory walk); mechanism/comparison/failure_diagnosis
# → bidirectional union. Default (uncategorized) → bidirectional safety net.
INTENT_DIRECTION = {
    "definition": "forward",
    "mechanism": "both",
    "comparison": "both",
    "computation": "forward",
    "failure_diagnosis": "both",
}
direction = INTENT_DIRECTION.get(intent, "both")
subgraph = self._traversal.get_subgraph(sorted(entry_node_ids), direction)
```

### `_coerce_analysis` default (line 234-235)

```python
elif intent is None:
    raw["intent"] = "mechanism"   # v7.11 (was "explanation")
```

## Application order

1. Edit `domain_prompts.json`: rewrite `intent_analysis_prompt` and rule 6c.
2. Edit `reasoner.py`: three sites above.
3. Verify domain_prompts.json is valid JSON.
4. Run Phase 2 canary (mechanics + analytic_geometry).
5. Verify intent distribution diverse and MECH-Q4 emits no block.
6. Commit; proceed to Phase 3.
