# Hybrid RAG + graph evaluation (December 2026)

- **Date:** 2026-12-18. Branch `hybrid-rag-graph`, merged into `main`.
- **Question:** does adding the graph *on top of* RAG retrieval help, where graph mode on its own tied or lost (v7.13, v7.14)?
- **Answering model:** Gemma 4 12B QAT in LM Studio (CUDA engine), the same model in all three modes. Response cache off.
- **Graph:** the 345-node graph linked from the `dataset-v7-compiled` release (phi-4 extraction, May 2026).
- **Questions:** the 82-question v7.13 benchmark plus the 5 v7.14 cross-pillar sub-questions, 87 in all. Of these, 41 have an automatically scored answer: 35 numeric, 6 keyword.

## The three modes

| mode | context given to the model |
|---|---|
| graph | v7.13 graph mode: entry nodes, BFS walk, evidence matrix of edges (`main.py --batch`) |
| rag | the 10 most similar atomic files, the v7.13 baseline prompt (`tools/hybrid_rag_graph.py --mode rag`) |
| hybrid | the same 10 files, plus up to 30 typed graph edges around them (conflicts first) and up to 3 linked files that retrieval missed (`--mode hybrid`) |

`rag` and `hybrid` run through the same script with the same prompt; the graph block is the only difference.

## Result (automatic scoring)

| mode | numeric | keyword | total | avg time |
|---|---|---|---|---|
| graph | 10/35 | 5/6 | 15/41 | 9.2 s |
| rag | 31/35 | 5/6 | 36/41 | 11.3 s |
| **hybrid** | **32/35** | **6/6** | **38/41** | 13.9 s |

Per folder: `python scripts/compare.py`.

**What it shows:**
1. **Hybrid beat RAG by 2 questions**, and both came from the graph:
   - GEO-Q3 (side opposite 30° with hypotenuse 10). RAG answered 1.0. The hybrid answered 5.0, after the graph added the *Sine Function* file, which retrieval had missed.
   - VEC-Q15 (keyword "origin"). Answered correctly only with the graph context.

   That is the intended mechanism. But 2 of 41 is within noise, so this is a direction, not a verdict.
2. **The cross-pillar test was not rescued.** RAG and hybrid both got 1 of 3 numeric sub-questions. They answered Q1 (τ) correctly and missed Q4 and Q5, which need τ from part 1; the questions are asked one at a time.
3. **Graph mode alone fell to 15/41 with this model.** Its evidence matrix holds edges but no definitions, and Gemma obeys "use ONLY the evidence". So it says the graph lacks the result: for "what is i²?" it scored 0 of 6 in complex analysis. The May runs scored higher because deepseek-r1 ignored that rule and answered from its own knowledge.
4. **The 46 qualitative answers are scored by the blind four-judge review below.**

## Blind four-judge review of the 46 qualitative answers

**Setup:**
- For each question, the three answers were shuffled under the labels A, B and C (fixed seed; the key is in `judge/key.json`).
- Each answer was rated 0–3 for technical correctness and completeness, against the rubric in `scripts/judge.py`.
- Four judges from four model families rated every answer:

| judge | route | cost |
|---|---|---|
| DeepSeek-V4.1-Flash-1214 | DeepSeek API | < $0.01 |
| Claude Fable 5.2 | Anthropic batch API | $0.42 |
| Gemini 4 Argon (`google/gemini-4-argon`) | OpenRouter | $0.30 |
| Grok 4.7 (`x-ai/grok-4.7`) | OpenRouter | $0.87 |

**Mean score (0–3):**

| mode | DeepSeek | Fable | Gemini | Grok |
|---|---|---|---|---|
| graph | 1.15 | 1.07 | 1.11 | 1.04 |
| rag | 2.87 | 2.80 | 2.87 | 2.65 |
| **hybrid** | **2.93** | **2.87** | **2.91** | **2.74** |

- **Every judge ranks the modes the same way:** hybrid, then RAG, then graph alone.
- **Graph mode alone declined to answer** 17–18 times per judge.
- **Best answer picked:**

  | judge | hybrid | RAG | tie |
  |---|---|---|---|
  | DeepSeek | 12 | 3 | 31 |
  | Fable | 13 | 5 | 28 |
  | Gemini | 8 | 3 | 35 |
  | Grok | 15 | 4 | 26 |

- **The judges agreed closely:** all four were within 1 point of each other on 135 of 138 answer ratings.
- **Per question,** summing all four judges, the hybrid was better on 10 questions, RAG on 2, and 34 were equal (two-sided sign test p = 0.039). Each judge on its own also favours the hybrid: DeepSeek 5 to 1, Fable 4 to 1, Gemini 3 to 1, Grok 6 to 2.
- **Combined with the automatic scores** (2 hybrid wins, 0 losses), the hybrid beat RAG on 12 questions and lost 2 (p = 0.013).
- **RAG's wins:** one is on a malformed question, whose text is only "[Expected reason: It does not contain the zero vector (origin).]", a parsing leftover.

**Caveats:**
1. **One answering model** (Gemma 4 12B) on one small, clean corpus.
2. **The effect is small:** most wins are by one point, on a 3-point scale where RAG is already near the top.
3. **Graph-mode answers are recognisable** as a group: 31 of 46 say "the knowledge graph does not contain…". The judges were not told which system wrote which answer, and hybrid and RAG answers rarely name their source (4 and 8 of 46).
4. **Agreement between judges is not correctness.** Four strong models agreeing shows the ratings are stable across model families, not that they are right.

**Conclusion:** adding graph edges and linked files on top of RAG retrieval gave a small but consistent improvement, confirmed by four independent judges. Using the graph *instead of* retrieval was much worse with a model that follows the evidence rule. Neither finding tests the conflicting-sources case the project was designed for.

## Files

- `graph/`, `rag/`, `hybrid/`: per-question JSON (answer, score, retrieved files, graph edges used).
- `scripts/compare.py`: the automatic score table. `scripts/run_all.sh`: the run.
- `scripts/judge.py` and `judge/`: the blind review items, the key, all four judges' raw replies (`or_*` are the OpenRouter judges) and `summary.txt`.
