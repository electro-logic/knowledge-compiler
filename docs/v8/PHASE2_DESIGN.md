# Phase 2 — The decisive experiment: design and pre-committed thresholds

**Status**: DESIGN, written 2026-07-30 before the corpus exists, before any question is authored,
and before any Phase-2 run. Thresholds in §6 are **pre-committed** — they are fixed here, in
advance, precisely so that interpretation cannot drift to fit whatever the numbers turn out to be.
This is the discipline [COMPARISON.md](../../logs/v7.13_validation/COMPARISON.md) established and
the case study identifies as the project's most important learned lesson.

Blocked on: the Phase-1 verdict (which ingestion path), and a frozen embedder choice.

## 1. The question, stated so it can fail

Does the structured knowledge graph beat naive RAG **on the regime it was designed for** — a
noisy, multi-source corpus containing genuine cross-source contradictions?

Two prior runs answered "no" on a regime it was *not* designed for:

- **v7.13**: on the hand-curated atomic corpus, RAG tied or beat graph mode on every aggregate
  metric and ran 44% faster. But that corpus has no cross-source conflicts *as authored*, and
  numeric scoring sat at a 32/32 ceiling, so the benchmark could not discriminate.
- **v7.14**: on 4 cross-pillar questions built to need bridge edges, RAG won 3 of 4 and **zero of
  4 expected bridges fired** — because entry-node selection never anchored near them.

Phase 2 is the first test where the corpus contains what the machinery exists to arbitrate. If
the graph loses here, it loses on home turf and the v8-lite collapse is the honest conclusion.

## 2. Corpus

Sources are fixed and already on disk — see [PHASE2_SOURCES.md](PHASE2_SOURCES.md). The core is a
**three-way, mechanism-dependent disagreement** about clock gating (SNUG 2000 ASIC vs UG949
Xilinx-FPGA vs Quartus Intel-FPGA, with WP389 supplying vendor-neutral physics), plus Arria 10
device documentation that a second Intel document can corroborate or contradict.

**Ingestion path depends on Phase 1**, and this is the one variable Phase 2 inherits rather than
sets:

- Phase-1 kill bar cleared → ingest via the upgraded extractor (the original vision).
- Phase-1 kill bar missed → hand-author atomics from **the same passages**.

Either way the *content* is identical, so the graph-vs-RAG comparison is unaffected by which
branch we are in. What differs is what the run additionally tells us about extraction.

**Corpus hygiene requirements** (must hold before any question is answered):

1. Every atomic records its source document and authority scope in `sources` and `context_scope`.
2. Contradictions are authored as explicit `contradicts` edges between the *claims*, not glossed
   into a single reconciled atomic. If the corpus resolves the conflict for the reader, Phase 2
   repeats v7.13's mistake and measures nothing.
3. `tools/yaml_linter.py` and `tools/corpus_audit.py` clean before the run.

## 3. Questions (30–50)

Four classes. **The control classes are not optional** — without them, a graph win on conflict
questions cannot be distinguished from a general win, and that ambiguity would make the result
uninterpretable in exactly the way v7.13's was.

| class | n (target) | what it tests | example shape |
|---|---:|---|---|
| **A. Conflict arbitration** | 12–16 | authority hierarchy + context scope over `contradicts` edges | "Idle logic on an Arria 10 — clock-gate it or not, and by what mechanism?" |
| **B. Multi-hop causal chain** | 8–12 | traversal across ≥2 hops no single passage spans | "Why does a low-fanout clock enable end up *increasing* power?" |
| **C. Single-source control** | 8–12 | plain retrieval; graph should NOT win | "What is the UVLO threshold voltage?" |
| **D. Not-in-corpus control** | 4–6 | refusal discipline; punishes hallucination in both modes | a plausible question the corpus cannot answer |

Authoring rules, to avoid the traps the previous benchmarks fell into:

- **No name-dropping.** Questions must not quote the atomic's title, or retrieval becomes lexical
  and both modes ceiling out. This is the same masking discipline as the embedder bake-off.
- **Numeric answers must not be the only signal.** v7.13 saturated at 32/32 numeric; class A and
  B answers are judgments, so scoring leans on rubric keywords and a manual pass.
- **Every question gets its gold answer authored *before* any run**, including which source should
  win and why.

## 4. Held constant across modes

Same corpus, same embedder (frozen by the bake-off), same synthesis model, same scorer, same
Final Answer Block contract, same `k`. The **only** ablated variable is what the synthesis model
sees: structured evidence + arbitration context (graph) vs concatenated retrieved bodies (RAG).

**Pre-registered graph-mode changes**, already fixed in [KEEP_STRIP.md](KEEP_STRIP.md) §12 before
any Phase-2 data existed:

1. Embedding-seeded entry nodes — the mechanical fix for v7.14's diagnosed binding constraint.
   Without it, Phase 2 re-measures a known failure and tells us nothing new.
2. Softened evidence rule, identical wording in both modes' prompts.
3. Word-boundary keyword scoring, same scorer both modes.

Nothing else in graph mode is tuned. No new laws, no new weights, no bridge re-authoring.

## 5. Metrics

- **Primary**: accuracy on classes A+B (the discriminating set), scored against pre-authored gold
  with a rubric, blind-reviewed where judgment is required.
- **Secondary**: accuracy on C (expected tie) and D (refusal rate — a mode that answers a
  not-in-corpus question confidently is *worse*, not better).
- **Cost**: wall-clock per query, both modes.
- **Mechanism**: for every class-A/B question, whether the relevant `contradicts` edge or bridge
  was actually traversed. v7.14's most valuable finding came from traces, not scores — if the
  graph wins without the conflict edges firing, the win is not the graph's.

## 6. Pre-committed thresholds

Fixed now, before the corpus exists. On classes **A+B**, graph mode versus RAG:

| delta (graph − RAG, percentage points on A+B) | reading | consequence |
|---|---|---|
| **≥ +15 pp** | architecture justified on its home turf | v8 redesign proceeds; strip the KEEP_STRIP strip-list, rebuild around the proven arbitration/traversal core |
| **+5 to +15 pp** | partially justified | keep only the components whose traces show them carrying the win; strip the rest |
| **< +5 pp** | **decorative again, now on home turf** | collapse to v8-lite: atomic ingestion + linter + RAG + synthesis contract + eval tooling |
| ties dominate / A+B < 20 scored questions | underpowered | say so plainly, do not claim a result, expand and rerun |

Additional pre-committed rules, so the primary table cannot be rescued after the fact:

- **A graph win with no conflict/bridge edges traversed does not count as an architecture win.**
  It is a retrieval or prompt difference and will be reported as such.
- **Class C is a guardrail, not a win condition.** If graph mode beats RAG on single-source
  questions by more than it does on A+B, the effect is not arbitration and the A+B reading is
  suspect.
- **Class D punishes both modes symmetrically.** A confident wrong answer scores worse than a
  refusal, in either mode.
- No post-hoc threshold edits. If these turn out to be badly calibrated, that gets written down
  as a design error, not fixed by moving the line.

## 7. Anti-goals

- No new architecture features before the run. Phase 2 measures what exists plus the three
  pre-registered fixes.
- No corpus edits after questions are authored.
- No re-running until a preferred number appears. One run, reported.
- No quiet dropping of question classes that produce inconvenient results.

## 8. Why this can produce a negative result, and that being fine

The most likely outcome, on the evidence so far, is that RAG ties again — the v7.14 mechanism
finding suggests much of the graph's claimed value is duplicated by embedding retrieval over
well-written prose. If so, v8-lite is the answer and the project ends with an honest, measured
architecture decision rather than a nostalgic rollback. That is a successful Phase 2.

The result that would genuinely surprise: graph mode winning class A specifically, with traces
confirming `contradicts` edges fired, while class C ties. That is the shape of a real
architectural win, and it is exactly what this design is built to be able to detect.
