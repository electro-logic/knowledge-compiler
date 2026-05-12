# v7.11 Phase 0 — cleanup-pass non-persistence diagnosed

**Initial framing (wrong):** "Drift resolved 314/457 → 266/436."
**Corrected framing:** No drift exists. The 266/436 was an ephemeral post-cleanup state; the deterministic-from-artifacts state is 314/457 and matches v7.10.

## Snapshots

|                  | live (pre-v7.11) | cold rebuild reported | post-Phase-1b (current) |
|------------------|---:|---:|---:|
| Nodes            | 314 | 266 | 314 |
| Edges            | 457 | 436 | 457 |
| Match to v7.10 BASELINE | ✅ | ✗ (cleanup result) | ✅ |

## What actually happened

The Phase 0 cold rebuild ran `--clean --densify`. The `--densify` flag triggers a cleanup pass that merges duplicate nodes. The cold rebuild log explicitly reports:

```
Duplicate groups merged : 44
Total Nodes:      266
Total Edges:      436
```

So cleanup merged 44 duplicate groups (mostly `concept_*` LLM-extracted entity names that have atomic-file equivalents under hierarchical IDs), reducing 314 → 266.

**But cleanup is not persistent across `--keep-graph` link phases.** Each subsequent `python main.py --keep-graph --batch ...` invocation:

1. Skips the SQLite/Qdrant wipe (per `--keep-graph`).
2. Runs the compile phase (all 127 dataset + 8 glossary artifacts hit cache; no LLM call).
3. Runs the link phase, which UPSERTs all artifact nodes back into SQLite.
4. The link phase does NOT know which nodes were previously merged. It re-inserts them.

So the "merged duplicates" come back on the next build. The 266/436 state requires re-running `--densify` (or equivalent cleanup) every time.

## Where the 48 "extras" come from

8 glossary `.md` files in the corpus go through full LLM extraction (cache-warm in v7.11 because v7.10 already ran them). Glossary extraction produces `concept_*`, `pattern_*`, `failure_*` style entity nodes — LLM-named, not hierarchical-ID-named like atomic files.

When the cold rebuild runs, the 8 glossaries produce ~50 LLM-extracted nodes. The 127 atomic files produce their own hierarchical nodes. The combined set has 314 nodes total. Many of the LLM-named nodes are semantic duplicates of atomic nodes (e.g. `concept_newtons_second_law` vs atomic `02.01.0004_newtons_second_law`). Cleanup merges these pairs, dropping to 266.

## Implications

1. **No information was lost across v7.6.6 → v7.10.** The "drift" I attributed in the initial Phase 0 doc was a misreading. The 314/457 graph state has been the deterministic reference all along.

2. **v7.10 BASELINE measurements stand.** v7.10 was measured against 314/457 (no cleanup run between build and eval), which is the deterministic state.

3. **v7.11 Phase 1b measurements are valid but against a different state.** Phase 1b ran the 6-folder eval against 266/436 (cleanup state). The next `--keep-graph` operation (the Phase 2 canaries) restored 314/457. Phase 1b's 32/32 numeric + 5/6 keyword + 31/32 unit_match results were achieved on the cleaner graph.

4. **For Phase 3 apples-to-apples comparison with v7.10**, eval should run against 314/457 (the deterministic post-link state). Phase 1b results aren't directly comparable to v7.10 BASELINE because the graph differs.

## What's actually needed for v7.12+

The cleanup persistence issue is a real architectural gap. Options:

- **Persistent cleanup state.** Have the cleanup pass write its merge decisions to a sidecar file; the link phase consults it and skips re-introducing merged nodes.
- **Cleanup runs on every link.** Make cleanup idempotent and run it automatically at the end of every link phase (cheap if there's nothing to merge).
- **Atomic-vs-LLM resolution at extraction.** Detect during the link phase whether an LLM-extracted node has a hierarchical-ID twin and skip the LLM version.

All are non-trivial. Out of scope for v7.11. Flag for v7.12 architecture work.

## Snapshot file retention

- `data/knowledge_compiler.db.pre_v7_11_backup` — the original live state (314/457, identical to the current state — no real drift).
- `data/qdrant_data.pre_v7_11_backup/` — corresponding Qdrant snapshot.

Can be deleted in v7.12 cleanup. Retaining for the v7.11 sprint to preserve the option of restoring to the pre-cold-rebuild state if needed.
