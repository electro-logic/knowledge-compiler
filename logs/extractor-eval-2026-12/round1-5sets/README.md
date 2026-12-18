# Extractor review, round 1 (5 sets)

- **Date:** 2026-12-18.
- **Reviewer:** Claude Fable 5.2, asked by hand in a subscription chat. There is no usage record, and the app version was not noted.
- **Bundle:** the first, 5-set version of `../review_prompt.md`. That file has since been rebuilt with 7 sets and reshuffled labels; the key for this round is in [key.json](key.json).
- **Input:** the geometry and topology glossary of `dataset_v7`, 28 terms. Each set holds one model's unique extracted relations.

**Caveat:** the reviewer is the same model as set A, and from the same family as set E, so it may favour them. An independent non-Anthropic review is still to do.

## Result

| set | model | relations | correct | wrong direction | wrong type | unsupported | trivial | % correct | extraction cost |
|---|---|---|---|---|---|---|---|---|---|
| A | Claude Fable 5.2 | 48 | 45 | 1 | 2 | 0 | 0 | 93.8% | $0.45 (batch) |
| C | DeepSeek-V4.1-Flash-1214 (API id `deepseek-flash`) | 81 | 73 | 3 | 2 | 1 | 2 | 90.1% | $0.03 |
| E | Claude Sonnet 5.5 | 102 | 91 | 3 | 8 | 0 | 0 | 89.2% | $0.19 (batch) |
| B | Qwen4-35B-A3B Compact | 67 | 47 | 3 | 16 | 1 | 0 | 70.1% | local |
| D | Gemma 4 12B QAT | 29 | 18 | 3 | 8 | 0 | 0 | 62.1% | local |

### The reviewer's most serious systematic error per model

| model | error |
|---|---|
| Fable | mishandles how curvature relates to the geometries; little topology coverage |
| DeepSeek | redundant or empty edges: the same pair under two types, a self-loop, vague targets |
| Sonnet | invents ad hoc nodes and emits both directions or types for one pair, so the graph contradicts itself |
| Qwen | uses `similar_to` and `part_of` as catch-alls for "is a property of" |
| Gemma | misuses `implements` (6 of 29); reverses `part_of` for the right triangle and its sides |

## Cross-checks

**Claude Opus 5.5's own pass** (the session's assistant, the same day, before seeing this review), counted as correct out of unique relations:

| model | % correct |
|---|---|
| DeepSeek | ≈ 89% |
| Qwen | ≈ 77% |
| Gemma | ≈ 62% |

**Against the 36 relations hand-written in the atomic files:**

| model | exact match (same pair and type) | pairs found |
|---|---|---|
| Gemma | 6 | 16 |
| Qwen | 11 | 18 |
| DeepSeek | 11 | 20 |
| Sonnet | 14 | 23 |
| Fable | 14 | 18 |
| phi-4, archived v7 run (prompts truncated) | 0 | 4 |
| phi-4 on today's prompts | 0 | 3 |

## Raw review

The reviewer's verdicts are in [review.txt](review.txt).
