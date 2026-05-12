# Knowledge Compiler v7.13 — Baseline RAG Comparison

**Purpose.** Test the architectural-value claim that motivated v7.6.0 → v7.12 — that the structured knowledge graph (entry-node selection, bidirectional traversal, law enforcement, evidence-matrix synthesis) adds value over naive retrieval-augmented generation on the same atomic corpus.

This is the comparison that 17 internal releases never ran. It closes the question regardless of where the numbers land.

**Method.** The 82-question benchmark was run in two modes against the same atomic corpus, same synthesis model (`deepseek-r1:14b`), same scorer (`tools/_score_helpers.py`), same Final Answer Block contract, same embedding model (`mxbai-embed-large`).

| Variable | Graph (v7.12) | RAG (v7.13) |
|---|---|---|
| Atomic corpus | 127 markdown files (`dataset_v7/`) | same |
| Embedding model | `mxbai-embed-large` | same |
| Synthesis model | `deepseek-r1:14b` | same |
| Scorer | `tools/_score_helpers.score_numeric` + `score_keyword` | same |
| Final-Answer contract | rule 6 of `domain_prompts.json` | same (verbatim) |
| Retrieval surface | `data/qdrant_data/` (graph-node metadata payloads, ~600-char dense_content) | `data/qdrant_rag_baseline/` (raw atomic body, frontmatter-stripped, first 1800 chars indexed) |
| Context fed to synthesis | structured evidence matrix + arbitration rules + conflicts section + bridge tiers | 10 retrieved atomic bodies, concatenated, no graph scaffolding |
| Traversal | bidirectional BFS, per-tier decay, law enforcement | none |

The only ablated variable is the **context the synthesis model sees** when answering a query. Everything else is held constant.

A note on retrieval surfaces. The existing graph-mode Qdrant collection (`data/qdrant_data/`) indexes graph-node metadata payloads — aggregations of `name + description + problem/solution`, truncated at 1500 chars, with consensus-boosting and importance multipliers applied at score time. That is itself a graph-compiled artifact. To make the ablation honest — to test "what if we had no graph at all and just embedded the source markdown?" — the RAG path uses a separate collection at `data/qdrant_rag_baseline/` indexed only over the raw atomic bodies (YAML frontmatter stripped, first 1800 chars per file fed to the embedder to fit mxbai's 512-token window, full body in the payload so synthesis sees uncropped context).

---

## TL;DR

**On this corpus and benchmark, the knowledge graph is decorative.**

RAG matches or beats graph mode on every aggregate metric. Numeric pass rate is at the 32/32 ceiling for both modes — the benchmark cannot discriminate on numeric scoring at all. RAG wins 6/6 keyword vs graph's 4/6 (and one of those 2 RAG wins is a scorer false-positive; the other is genuine). Latency: RAG is 44% faster per query (28.0s vs 49.7s avg). Per-question categorization: 36 both-pass, 0 graph-wins, 2 RAG-wins, 0 both-fail.

Against the pre-committed thresholds, the delta lands in **"Delta < 5% → architecture decorative on this corpus"**. This is not a failure of the graph machinery — Phase 0a-c of v7.12 already showed parts of it (intent-direction selection) were dead-weight and removed them. It is a finding about the corpus + benchmark: a hand-curated, dense, well-disambiguated atomic-markdown corpus is exactly the regime where naive RAG succeeds, because the disambiguation work the graph performs has already been done by the dataset author. The graph would plausibly earn its keep on noisy multi-source corpora with cross-domain contradictions (e.g. the ASIC-vs-FPGA clock-gating example from the README) — but the current benchmark doesn't include questions that test that, so this comparison cannot speak to it.

---

## Aggregate comparison

| Metric | Graph (v7.12) | RAG (k=10, v7.13) | Delta |
|---|---:|---:|---:|
| Total questions | 82 | 82 | — |
| Numeric pass | 32/32 (100%) | 32/32 (100%) | 0 |
| Keyword pass | 4/6 (67%) | 6/6 (100%) | **+2 for RAG** |
| Combined scored pass | 36/38 (94.7%) | 38/38 (100%) | +5.3 pp for RAG |
| Total compute | 4078s (~68 min) | 2297s (~38 min) | **-44% for RAG** |
| Avg latency / query | 49.7s | 28.0s | -21.7s for RAG |

The numeric ceiling. Numeric scoring saturated at 32/32 for both modes. With zero discrimination on the largest single source of pass/fail signal, the benchmark is structurally underpowered for this question. Even a 15% delta cannot manifest if both modes hit the ceiling — and they do, on every numeric folder.

---

## Per-folder breakdown

| Folder | Q | Numeric (G/R) | Keyword (G/R) | None | Avg latency (G / R) |
|---|---:|---:|---:|---:|---:|
| mechanics | 5 | 0/0 ⋅ 0/0 | 0/0 ⋅ 0/0 | 5 | 48.8s / 23.6s |
| analytic_geometry | 6 | 3/3 ⋅ 3/3 | 0/0 ⋅ 0/0 | 3 | 43.7s / 31.3s |
| geometry_and_topology | 13 | 6/6 ⋅ 6/6 | 0/0 ⋅ 0/0 | 7 | 50.4s / 25.5s |
| complex_analysis | 9 | 6/6 ⋅ 6/6 | 0/0 ⋅ 0/0 | 3 | 47.5s / 24.4s |
| fpga | 15 | 0/0 ⋅ 0/0 | 0/0 ⋅ 0/0 | 15 | 49.2s / 25.5s |
| linear_algebra | 34 | 17/17 ⋅ 17/17 | 4/6 ⋅ 6/6 | 11 | 51.5s / 31.1s |
| **Total** | **82** | **32/32 ⋅ 32/32** | **4/6 ⋅ 6/6** | **44** | **49.7s / 28.0s** |

Notes:
- 44 of 82 questions have `scoring_method=none` (no `expected_value` annotation in the question file). These are qualitative questions where the answer is prose — the comparison cannot score them against ground truth at all. They contribute to the latency averages but not to pass rates.
- The fpga folder (15 questions) and mechanics folder (5 questions) are entirely unscored — they were added as qualitative smoke tests, not as discrimination questions for the architecture comparison. Their inclusion in the benchmark dates to earlier sprints when the framing was "does the graph generate coherent multi-paragraph answers?", not "does the graph earn its keep on retrievable questions?".
- Together, those two folders account for 20 of the 82 questions (24%) and consume ~20 minutes of graph-mode compute time per run, while contributing zero signal to the comparison.

---

## Per-question categorization (38 scored questions)

| Category | Count |
|---|---:|
| Both pass | 36 |
| Graph wins (graph pass, RAG fail) | **0** |
| RAG wins (RAG pass, graph fail) | 2 |
| Both fail | 0 |

The 2 RAG-wins, both in linear_algebra keyword questions:

### VEC-Q15 (graph fail, RAG pass — *partial false positive*)

**Question.** "According to the foundational subspace test in linear algebra, what specific structural coordinate must be contained within a subset for it to qualify mathematically as a valid vector subspace?"

**Expected keyword.** `origin`

**Graph answer.** "...must contain the zero vector and be closed under both vector addition and scalar multiplication." — substring `origin` not present → fail.

**RAG answer.** "...a subset must contain the **zero vector** of the **origin**al vector space..." — substring `origin` matched as a prefix of `original` → pass.

This is a scorer artifact. The keyword scorer is a case-insensitive substring check (the cheapest possible keyword scorer), so `origin` inside `original` registers as a hit. Both modes' substantive answers are equivalent ("zero vector"); RAG happened to use the word `original` in a surrounding phrase. Charitably: this is a false positive on the scoring side, not a genuine architectural win.

### VEC-Q21 (graph fail, RAG pass — *genuine*)

**Question.** "Let v and w be non-zero vectors in R^3 with an included angle of theta. What is the value of the angle between the two vectors pr_w(v) and pr_v(w)?"

**Expected keyword.** `theta`

**Graph answer.** "The knowledge graph does not contain data regarding the angle between the projections of two vectors v and w onto each other. Therefore, it is not possible to determine this value based on the provided information." — refused to reason.

**RAG answer.** "The angle between the projections of vectors v and w onto each other remains equal to the original angle θ between them. Thus, φ = θ." — derived the identity from the underlying definition of projection in the retrieved atomic content.

This is the first finding worth flagging architecturally. Graph mode is constrained by synthesis-instruction 1: *"Use ONLY the facts present in the KNOWLEDGE GRAPH EVIDENCE table below. Do not add, imply, or cite any external knowledge. If a fact is not present, say so."* That rule, valuable for arbitrating cross-domain conflicts, here causes a refusal when the graph happens not to encode a derivable identity. The evidence matrix is a strict whitelist; the synthesis model isn't authorized to reason past it. RAG mode has no such constraint — it sees the raw atomic body of the projection-formula entry and the inner-product-angle entry, and the synthesis model composes them into the answer.

This is a real architectural tension, not a bug. The strict-whitelist rule is the same rule that lets graph mode refuse to make up clock-gating advice that isn't in the corpus. Loosening it would re-open the door to hallucination on the conflict-arbitration path. The trade-off is visible in this one question; on this benchmark it's a net cost.

### Where they tie (36 questions)

Both modes answer correctly on all 32 numeric questions and on 4 of 6 keyword questions. The ties are dominated by numeric questions where the Final Answer Block contract dictates the response structure entirely, and both modes' synthesis prompts include that contract verbatim. Whatever signal the graph adds for these questions is below the threshold of changing a value-correct answer to an value-incorrect one. Cross-corroboration: the v7.12 baseline showed 0 pass/fail transitions across the v7.10 → v7.11 → v7.12 evolution, despite per-query edge-count deltas of ±2-10 nodes (with five outliers up to ±287 edges) — synthesis is robust to retrieval-set variation in either mode.

---

## Latency

Graph mode pays an average **21.7s per query** for entry-node selection (phi4 entity extraction), BFS traversal, law enforcement, evidence-matrix construction, and the multi-section synthesis prompt that the matrix produces. RAG mode skips all of that: embed → retrieve → concatenate → generate.

| | Graph (s/q) | RAG (s/q) | Δ |
|---|---:|---:|---:|
| Retrieval | not separately measured | 0.0-1.4s (cached after first query) | — |
| Generation | bulk of compute (longer prompt → more tokens) | bulk of compute (shorter prompt → fewer tokens) | — |
| Total avg | 49.7 | 28.0 | -44% |

The per-folder latency split shows the most expensive graph-mode folder (linear_algebra at 51.5s/q) is also the most expensive RAG-mode folder (31.1s/q) — both modes spend more compute on longer-answer folders. The relative speedup (44%) is roughly uniform across folders.

---

## Interpretation against pre-committed thresholds

The thresholds were committed in the closing-work prompt before the comparison ran:

| Pre-committed threshold | Interpretation | This run |
|---|---|---|
| Graph beats RAG by ≥15% numeric accuracy | architecture justified, further investment defensible | **not satisfied** (delta = 0) |
| 5% ≤ delta < 15% | architecture partially justified, candidates for simplification exist | **not satisfied** (delta = 0) |
| Delta < 5% | **architecture decorative on this corpus** | **satisfied** (delta = 0 numeric, -5.3pp overall in favor of RAG) |
| Underpowered (ties dominate) | corpus or benchmark too small to discriminate | **also satisfied** (numeric is at ceiling; only 2 of 38 scored questions discriminate, both in RAG's favor) |

Both "delta < 5%" and "underpowered" apply. The honest reading is that **both are true and the numeric ceiling is the proximal cause of underpowered-ness.** With 32/32 saturation on the largest pass/fail signal, no graph architecture — no matter how good — could have shown a numeric win on this benchmark. The keyword scoring is too small a sample (6 questions) to carry the comparison alone, and within that sample one of the 2 RAG wins is a scorer false positive.

Two non-mutually-exclusive conclusions follow.

**Conclusion 1: On this corpus, naive RAG is sufficient.** The corpus is 127 hand-authored, glossary-protected atomic markdown files with curated YAML frontmatter, written by a single author with a coherent style. There are no cross-source contradictions in the corpus *as authored*. The graph machinery's most distinctive features — `contradicts` arbitration, the FPGA-vs-ASIC clock-gating example, the structured ontology laws — have nothing to act on. The disambiguation work the graph performs has already been done by the dataset author. A naive embedding index over the same content reproduces the answers.

**Conclusion 2: The benchmark cannot prove the architecture wrong.** The 32 numeric questions are direct applications of single concepts (F=ma, distance between two points, eigenvalue of a matrix). They are precisely the kind of question RAG handles well, because the relevant atomic file is unambiguous and the synthesis model can produce the answer once it sees the formula. A benchmark designed to test the graph machinery's claimed strengths — cross-domain conflict arbitration, multi-hop bridge-edge traversal, authority-language enforcement on `contradicts` edges — would need questions like "given an ASIC manual and an FPGA manual, when should I use clock gating?" and would need a multi-source corpus to make such a question even askable. The current benchmark has neither.

**The closing posture.** v7.12 already simplified the architecture in response to evidence (Phase 0c removed the intent-direction machinery because forward ⊂ both for every query). v7.13 extends that pattern at a larger scope: on this corpus + this benchmark, the graph machinery as a whole is in the same category — coherent, possibly correct in principle, demonstrably non-decisive in practice. The project ships feature-complete at v7.12 with this finding documented; the architecture remains available for future corpora where its trade-offs are differently priced.

---

## Methodological notes

- **k = 10**, single value. No sweep. A separate sweep at k ∈ {3, 5, 15, 20} could narrow the comparison further; that work is explicitly out of scope here.
- **No additional ablation variants.** No "no-phi4-entity" variant, no "graph-without-laws" variant. The single comparison is graph-mode-as-shipped vs RAG-as-described above.
- **No retrofitting of thresholds.** The pre-committed thresholds in the closing prompt were treated as the discipline gate. The "delta < 5%" cell would also have been chosen if RAG had matched graph mode exactly (0 = 0); the fact that RAG slightly outperforms graph in this run does not change the threshold reading.
- **No graph re-baseline.** [logs/v7.12/eval/*.json](../v7.12/eval/) is the comparison reference. v7.13 mode generated only the RAG side.
- **Cache disabled for both phases of the RAG run** (`CACHE_ENABLED=false`). Latency numbers are uncached. The v7.12 baseline run used the default cache settings; numeric pass/fail is cache-independent but latency comparisons are slightly favorable to RAG by an unknown small amount.

## Artifacts

- [logs/v7.13_validation/rag/*.json](rag/) — per-folder RAG-mode reports, schema-compatible with `logs/v7.12/eval/*.json`.
- [logs/v7.13_validation/rag/run.log](rag/run.log) — full driver log.
- [logs/v7.13_validation/rag/run_rag_baseline.sh](rag/run_rag_baseline.sh) — the driver script that produced the JSONs.
- [tools/baseline_rag_ablation.py](../../tools/baseline_rag_ablation.py) — the ablation runner (committed at `79ab69b`).
- [data/qdrant_rag_baseline/](../../data/qdrant_rag_baseline/) — the atomic-body Qdrant collection used for retrieval. 127 points, 1 per atomic markdown file.

This document closes the architectural-value question for the Knowledge Compiler project at its current scope.
