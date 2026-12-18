# Knowledge Compiler — Specification for a Rebuild

*Written 2026-12-18, after the project closed. It is meant as the brief for a rebuild from scratch, for example by a frontier model such as Claude Fable 5.2, with DeepSeek-V4.1-Flash-1214 or a strong local model as the extractor.*

This document has three parts:
- what the v3–v8 work established, with evidence;
- which ideas are worth keeping;
- an order of work that tests the central claim before building the machinery around it.

Read the results honestly. The graph **tied or lost** to plain RAG wherever it was tested. Those tests used clean, authored corpora. The case it was designed for, sources that contradict each other, was **never tested**. "Good idea, bad execution" is a hypothesis, not a finding. The first milestone below exists to settle it cheaply.

---

## 1. The claim to test

> On a corpus whose sources disagree depending on context, an answer built from a typed, weighted knowledge graph is more often correct about *which source applies*, and more often traceable to its sources, than an answer from embedding retrieval over the same documents.

A typical question: "Should I use clock gating on an FPGA?" The ASIC literature says yes and the FPGA literature says no. A good answer names the conflict, applies the right context, and shows which sources it used.

If the graph doesn't win here, it has no reason to exist, and RAG with a good prompt is the product.

## 2. What the previous work established

| finding | evidence |
|---|---|
| On clean corpora, naive RAG tied the graph: 32/32 numeric for both, keyword 6/6 for RAG vs 4/6, and RAG 44% faster. | `logs/v7.13_validation/COMPARISON.md` |
| The graph lost a cross-pillar test it was designed for: RAG won 3 of 4 sub-questions. Graph mode's entry-node selection never started near the bridge atomics (0 of 4 bridges fired), while embedding retrieval found them. | `logs/v7.14/REPORT.md` |
| Graph-mode answers filled gaps from the model's own knowledge, despite "use ONLY the evidence". | v7.14 report; the GEO-Q4 example in the README |
| The extractors of the time could not produce relations. phi-4 fell from 0.83 relations per node on authored prose to 0.36 on noisy PDFs, so the output was a glossary, not a graph. | `docs/v8/CLOSING.md` |
| Extractors are much better now. On one glossary: Fable 5.2 93.8% correct, DeepSeek-V4.1-Flash-1214 90.1% ($0.03), Sonnet 5.5 89.2%, Qwen4-35B-A3B 70.1%, Gemma 4 12B 62.1%. phi-4 matched none of the hand-written relations. | `logs/extractor-eval-2026-12/` |
| The benchmark could not tell modes apart: only 38 of 82 questions were scored, and the numeric ones sat at the ceiling for both modes. | v7.13 comparison |
| Features that were documented but not working: the build-time ontology validator (unused since v6.3) and the per-claim provenance trace (a TODO, never built). | `graph/ontology_validator.py`, `reasoning/evidence.py` |
| Graph state drifted. An incrementally updated database held 464 nodes, where a clean link of the same artifacts gives 345: duplicates never re-merged, plus leftovers from older builds. | `docs/performances.md` |
| Pre-registered pass/fail bars produced the most useful results, including an honest near-miss (18.7% against a 20% bar). | v7.13 onward |

## 3. Ideas worth keeping

These worked, or are cheap and sound:

1. **Compile and link.** Each source compiles to an inspectable artifact: a `.kir.json` with nodes, typed relations and a header recording source hash and compiler version. A link step builds the store from artifacts alone.
   - Staleness is decided by content hash plus a hash of the extraction prompts and schema.
   - Expensive LLM extraction then runs once per change, a build is reproducible, and two extractors can be diffed file by file.
2. **Curated atomic files.** Markdown files with YAML frontmatter (node, layer, typed outgoing relations with confidence and a written reason), parsed with no LLM. They are the ground truth and the regression set for extractors.
3. **Typed relations with reasons.** `depends_on`, `causes`, `fixes`, `contradicts`, and so on. Each carries a confidence, a context scope and one sentence of reasoning, so it can be audited.
4. **Consensus weights.** `weight = min(1, confidence × source_multiplier + 0.05 × (sources − 1))`, with multipliers by source type (primary 1.0, secondary 0.85, tertiary 0.70). Simple, explainable and reproducible.
5. **`contradicts` as a first-class relation**, shown to the answering model before other evidence.
6. **A structured answer contract.** Numeric answers end with a `### Final Answer` YAML block, so scoring is deterministic. This worked well.
7. **A log of every LLM call** (prompt, response, model, tokens) and a response cache keyed by model, prompt and prompt version.
8. **Per-term glossary caching.** Editing one term re-extracts one term.

## 4. What to do differently

1. **Retrieval: RAG first, graph second.** Retrieve source passages by embedding, as RAG does, then expand with graph neighbours and typed edges, conflicts first. Don't make the graph walk responsible for finding the starting point. A first version of this hybrid is `tools/hybrid_rag_graph.py`; its results are in §8.
2. **Provenance that is enforced, not requested.**
   - Every evidence item gets an id.
   - The answer must cite ids per claim.
   - A checker rejects or flags claims without a citation, and citations of ids that weren't supplied.
   - "Not in the evidence" is a valid, scored answer.
3. **Relations-first extraction with a strong model.** Use DeepSeek-V4.1-Flash-1214 or Claude through the batch API, with a strict JSON schema.
   - Validate every relation against the schema and the domain laws at build time, in one place, with tests.
   - Check new extractors against the atomic files as a regression set.
4. **Entity resolution as a named step.** It merges duplicates (56 groups in `dataset_v7`) and logs what it merged.
5. **Clean builds only.** The store is always rebuilt from artifacts. There is no incremental mutation of the graph, so its state can't drift.
6. **Fewer, generic rules.** Replace the hard-coded FPGA > ASIC arbitration with context-scope matching: an edge applies when its context matches the question's. Keep the 7-layer causality ranks only if a test shows they help.
7. **Evaluation in the same harness as the product.** RAG, hybrid and graph run through one runner with one scorer.
   - Qualitative answers are scored by a blind judge against a rubric written before the run.
   - A non-Anthropic judge is used as a cross-check when the extractor or answerer is Claude.

## 5. The corpus

The existing datasets were written with the models of the time. A new one should be built for the claim in §1:

- **Freeze the test first.** Write the questions, expected answers and rubric, and keep them away from whoever writes the corpus. A model that sees the questions writes the answers into the files.
- **Have Fable write the atomic files**, including *deliberately conflicting sources*: the same topic from several contexts (ASIC vs FPGA, Euclidean vs non-Euclidean, textbook vs errata), each with its scope.
- **Add noisy sources too:** PDFs and prose with layout noise, so extraction is tested where it failed before.
- **Remember that a better corpus also improves RAG.** It is a fair test bed, not an advantage for the graph.

## 6. Models (December 2026)

| role | choice | notes |
|---|---|---|
| extraction | DeepSeek-V4.1-Flash-1214 (API id `deepseek-flash`) | 90% correct for $0.03 per glossary; the API reports no version |
| extraction reference / corpus writing | Claude Fable 5.2, Sonnet 5.5 (batch API, half price) | most accurate; use as a reference and to write corpora |
| local answering | Qwen4-35B-A3B, Gemma 4 12B (LM Studio) | Gemma 4 needs reasoning off for JSON tasks |
| embeddings | mxbai-embed-large or better, local | check that the server serves the model you asked for |

LM Studio specifics are in `docs/getting_started.md`: one context pool shared by the parallel slots, and the CUDA engine is about 15% faster than Vulkan.

## 7. Order of work, with kill criteria

Fix each bar before running anything.

1. **Milestone 0: the decisive test (days, not weeks).**
   - Build the conflict corpus and the frozen question set from §5.
   - Extract with DeepSeek, and answer each question three ways: RAG, hybrid, graph context.
   - Score with the blind judge.
   - **Kill bar, example:** if the hybrid does not beat RAG by at least 10 points on the conflict questions, stop and ship RAG with a good prompt.
2. **Milestone 1: provenance.** Enforced citations, with a checker. Bar: at least 95% of claims carry a valid citation, with no loss of accuracy compared with milestone 0.
3. **Milestone 2: compile and link,** with artifacts, caching and clean builds, once the representation has proved itself.
4. **Milestone 3: scale and noise.** PDFs, more domains, and local extractors measured against the atomic regression set.

Add nothing from §3 until the milestone that needs it.

## 8. Hybrid experiment results (December 2026)

Run on 2026-12-18, with Gemma 4 12B answering in all three modes, on the 87 v7.13 and v7.14 questions (41 scored automatically). Details: [`logs/hybrid-eval-2026-12/`](../logs/hybrid-eval-2026-12/README.md).

| mode | scored correct |
|---|---|
| graph only | 15/41 |
| RAG | 36/41 |
| **RAG + graph (hybrid)** | **38/41** |

What it means for a rebuild:
- **The graph is useful as an addition to retrieval, not as a replacement.** Both extra hybrid wins came from the graph: a linked file retrieval had missed, and typed edges. But 2 of 41 is within noise.
- **Graph-only answers fail with an instruction-following model.** Edges without definitions don't carry enough content. With Gemma, which obeys "use only the evidence", graph mode lost 21 questions RAG answered. Its earlier ties with RAG depended on a model that ignored the rule.
- **Cross-pillar chains are still not solved** by any mode. They need the computation to carry across steps, which is the case for the executable layer in [FUTURE_IDEAS.md](FUTURE_IDEAS.md).
- **The qualitative half agrees.** The 46 unscored answers were reviewed blind by four judges from four model families: DeepSeek-V4.1-Flash-1214, Fable 5.2, Gemini 4 Argon and Grok 4.7. All four ranked hybrid > RAG > graph alone, with means of 2.74–2.93, 2.65–2.87 and 1.04–1.15. Per question, the hybrid was better on 10 and worse on 2 (p = 0.039). Across both halves, it beat RAG on 12 questions and lost 2 (p = 0.013).
- **So the graph's measured value so far is a small, consistent gain as an addition to retrieval.** It is not yet the decisive advantage the conflict test in §7 asks for.
