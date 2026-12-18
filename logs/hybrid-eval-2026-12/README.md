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
4. **The 46 qualitative answers (FPGA, mechanics, and the rest) are not scored.** A blind review by two judges from different model families is still to do.

## Files

- `graph/`, `rag/`, `hybrid/`: per-question JSON (answer, score, retrieved files, graph edges used).
- `scripts/compare.py`: the score table. `scripts/run_all.sh`: the run.
