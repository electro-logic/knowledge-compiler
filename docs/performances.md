# Knowledge Compiler — Performance Notes

Findings from a code read-through during the v7.13 cross-pillar playground sprint
(2026-05-13). Two of the findings have been addressed in v7.13 (per-term glossary
cache + GPU residency check). The remaining items are documented for future
work; this document records what was observed so future readers can pick the
highest-value targets without re-doing the investigation.

> **December 2026:** measurements on the current LM Studio setup are in
> [December 2026 measurements](#december-2026-measurements-lm-studio-rtx-3060-12-gb).
> Everything else below describes the v7.13 code with Ollama and `phi4:14b`.

> **v7.13 status update (end of day, 2026-05-13)**: items #1 (glossary cache
> invalidation) and #2 (Phi4 CPU-offload visibility) are now addressed. See
> `docs/CHANGELOG.md` §"Added — ingestion optimizations". Items #3-#5 remain
> as-described and become the next-most-attractive targets if the corpus grows
> past ~500 atomic files.

---

## Symptom that triggered this read

Adding 3 new atomic markdown files + 1 glossary line in 3 separate glossaries,
then running:

```bash
python main.py --path ./dataset_v7 --keep-graph --densify
```

The relink ran for 15+ minutes still in the glossary phase, before being
killed for unrelated reasons. Expected: ~5 min for an incremental relink with
3 new atomic files.

**Root cause of the 15-min delay**: each modified glossary file's hash changed,
so the compilation cache missed for those 3 glossaries, triggering full LLM
re-extraction of every term in each glossary (3-5 phi4:14b chunks per glossary,
~30-90 s per chunk). The cache key is the whole-file hash, so a one-line
addition to a 30-term glossary re-extracts all 30 terms.

This is not a bug — the cache must invalidate when content changes — but the
cache granularity is at the file level, which makes incremental glossary
edits expensive even when only one term was added.

---

## Findings

### 1. Glossary cache is whole-file, not per-term  ✅ FIXED in v7.13

**Location**: [`graph/compilation_cache.py`](../graph/compilation_cache.py),
[`cli/ingestion.py`](../cli/ingestion.py)

The original compilation cache key for prose-markdown files (including
glossaries) was derived from the file's SHA-256 hash. Adding one entry to
`glossary.md` changed the hash → cache miss → the entire glossary was
re-chunked and re-extracted by `phi4:14b`. A single-line edit to a 30-term
glossary triggered a 5-10 min LLM re-extraction (longer if phi4 was
partially CPU-offloaded).

**v7.13 fix**: per-term cache. Each `**Term**: definition` line is hashed
independently. On a glossary file-cache miss, the new code path
(`_compile_glossary_with_term_cache`) parses the glossary into terms,
diffs against the cached term-hash map, re-extracts only the changed/new
terms via single-term LLM calls, and merges the cached + freshly-extracted
batches into one combined IRBatch.

**Cost profile after the fix**:
- First run on a modified glossary (term cache empty): ~same cost as the
  old whole-file path, possibly slightly slower due to per-call HTTP
  overhead with 30 small calls instead of 1-3 medium ones. The cache is
  populated as a side effect.
- Subsequent single-line glossary edits: ~3-5 sec per changed term
  instead of 5-10 min for the whole glossary.

**Storage**: `data/compiled/{dataset}/{glossary_stem}.terms.json` is
written alongside the existing `.kir.json`. The whole-file artifact is
still produced so the link phase (which consumes a single combined
IRBatch) sees no change.

**Backward compatibility**: when no `.terms.json` exists for a glossary
(first ever run, or after `--clean`), the per-term path treats every term
as new and proceeds normally. No migration needed.

### 2. `_is_deterministic_path` rebuilds the node-id map per cache-miss file

**Location**: [`cli/ingestion.py:344`](../cli/ingestion.py#L344)

```python
is_det = _is_deterministic_path(p, _make_loader_registry(dataset_path))
```

`_make_loader_registry` constructs a fresh `AtomicMarkdownLoader`. The
loader's `_get_node_id_map` ([`ingestion/atomic_md_loader.py:272`](../ingestion/atomic_md_loader.py#L272))
is lazily built on first `load()` call and **does a recursive
`rglob("*.md")` over the entire dataset, parsing every YAML
frontmatter** to populate the int→string id map.

For each cache-MISS atomic file, this rebuild runs once. With 130 atomic
files in the corpus, that's 130 file reads + YAML parses per cache-miss
file. For 3 new atomic files: 3 × 130 = 390 redundant scans.

The cost is bounded for the playground (3 new files) but is O(N²) in the
worst case (full rebuild of all atomic files, e.g. after a corpus
refactor or `--clean` run).

**Possible future fix**: cache the `AtomicMarkdownLoader` instance for
the duration of a single `process_ingestion_queue` call (or for the
whole `main.py` invocation). The map is invariant across the entire
relink — there's no need to rebuild it per file.

### 3. `Canonicalizer.check_alias_conflicts` is O(N²) per dataset phase

**Location**: [`pipeline/compile.py:103`](../pipeline/compile.py#L103) and
[`graph/canonicalizer.py:103`](../graph/canonicalizer.py#L103)

In `compile_atomic_batch`, every node in the incoming IRBatch triggers
`canon.check_alias_conflicts`, which loops over
`graph_store.get_all_nodes()` and parses each existing node's `data`
JSON to extract its alias set.

For a full atomic-file dataset phase: each of N atomic files calls
`get_all_nodes()` once → N rows returned → N JSON parses per call →
**N × N = N² JSON parses total**. For the current corpus
(N = 130): ~16,900 JSON parses per relink.

Per parse the cost is small (~200 µs Python), so total is ~3 s — not
catastrophic, but the design is O(N²) and will degrade as the corpus
grows. At N = 500 it would be ~50 s; at N = 1000, ~3 min.

**Possible future fix**: build an alias→node-id index once at the start
of the dataset phase (one pass over `get_all_nodes`) and look up
conflicts in O(1) per alias. SQLite or a Python dict both work.

### 4. Per-file Qdrant upserts, not batched across the dataset phase

**Location**: [`pipeline/compile.py:191-192`](../pipeline/compile.py#L191-L192)

```python
if all_nodes:
    self.graph_store.upsert_nodes_batch(all_nodes, dataset_name=self.dataset_name)
    self.vector_store.upsert_nodes_batch(all_nodes)
```

`_process_and_commit_batch` is called once per file in the link phase
([`cli/ingestion.py:373-390`](../cli/ingestion.py#L373-L390)). Each call
upserts only the nodes from that single file (typically 1-3 nodes for
atomic files). Qdrant local mode commits each transaction to its
backing SQLite store.

For 127 atomic files: 127 separate Qdrant transactions instead of one
combined upsert. Per-transaction fixed cost (fsync, commit overhead) is
~50-100 ms in local mode → ~6-13 s of pure transaction overhead per
relink, even when all embeddings are cache hits.

**Possible future fix**: aggregate the dataset phase into one combined
batch upsert at the end. Trade-off: loses the per-file tqdm progress
bar's granularity, and a single bad file would block the whole batch
from committing.

### 5. Per-glossary `process_ingestion_queue` calls

**Location**: [`main.py:268-276`](../main.py#L268-L276)

```python
for scope, gp in glossaries:
    cli_runner.process_ingestion_queue(paths=[gp], ...)
```

8 sequential calls, each instantiating its own loader registry and
running its own compile + link + ontology cycle. The per-call setup
overhead is small (each loader is cheap to construct since glossaries
are prose, not atomic), but the loop is sequential and serializes
otherwise-independent work.

**Possible future fix**: process all glossaries in a single
`process_ingestion_queue` call, with the per-scope assignment passed
through as a per-file metadata field rather than a function parameter.
Would also let the link phase batch all glossary upserts together.

---

## Cost ranking (rough, on the v7.13 corpus, phi4 fully GPU-resident)

| Hot path | Wall-clock impact | When it bites | Status |
|---|---|---|---|
| Glossary cache invalidation (#1) | 5-10 min per modified glossary, drops to ~3-5 sec per changed term | Any glossary edit, even one line | ✅ v7.13 |
| Phi4 CPU-offload (VRAM pressure) | 5-10x slowdown | Concurrent GPU use (e.g. ComfyUI) | ✅ surfaced by v7.13 GPU check |
| `check_alias_conflicts` O(N²) (#3) | ~3 s today, scales as N² | Every dataset phase relink | open |
| Per-file Qdrant upserts (#4) | ~6-13 s | Every dataset phase relink | open |
| `_is_deterministic_path` rebuilds (#2) | ~1 s per cache-miss atomic file | Cache-miss atomic ingestion | open |
| Per-glossary loop overhead (#5) | < 1 s per glossary | Every relink | open |

After v7.13, the dominant cost (glossary cache invalidation) drops by
2-3 orders of magnitude on incremental edits. The remaining items are
in the few-seconds-per-relink range and remain candidates for future
work if the corpus grows past ~500 atomics.

---

## Operational tips for the current code (no optimizations needed)

- **Adding atomic files only**: skip glossary edits. The atomic files
  carry their own definitions in the YAML frontmatter and prose body.
  Relink will run in ~1-2 min instead of 15-30 min.
- **Adding/editing prose docs (PDFs, prose markdown)**: glossary edits
  are useful here, because the LLM uses the glossary as a vocabulary
  hint during extraction. Accept the re-extraction cost.
- **Bulk glossary refresh**: use `--recompile` once for the whole
  corpus rather than letting the cache invalidate piecemeal across
  multiple sessions. The total LLM time is the same but you only
  pay it once.
- **Concurrent GPU users (ComfyUI etc.)**: close GPU-heavy apps
  before a relink. Phi4 needs 10.86 GB of VRAM to fully resident;
  partial CPU offload causes a 5-10x slowdown. Verify with:
  ```bash
  curl -s http://localhost:11434/api/ps | jq '.models[] | {name, size_vram, size, on_gpu_pct: (.size_vram / .size * 100)}'
  ```
  Look for `on_gpu_pct: 100`. (Ollama only. With LM Studio, `lms ps` and
  `nvidia-smi` show the same: a model that does not fit refuses to load
  instead of silently spilling to the CPU.)

---

## December 2026 measurements (LM Studio, RTX 3060 12 GB)

Measured on the geometry and topology glossary (28 terms), with a cold
cache. The times cover the extraction calls only.

| setup | extraction time |
|---|---|
| Gemma 4 12B QAT, Vulkan engine, 1 request at a time | 308 s |
| same, Vulkan, 2 slots + `KC_TERM_WORKERS=2` | 187 s |
| same, CUDA 13 engine, 1 at a time | 266 s |
| same, CUDA 13, 2 slots | 152 s |
| DeepSeek-V4.1-Flash-1214 (hosted API, `deepseek-flash`), 4 workers | ~4 min, 13 queries included; $0.03 |

- **Parallel slots** help the most. LM Studio's `--context-length` is one
  pool shared by every slot, so size it at about 12k tokens per slot:
  full-corpus extraction prompts are about 11.3k tokens.
- **Engine:** the CUDA build of llama.cpp was 14-19% faster than Vulkan.
  Updating LM Studio can reset the selected engine to a CPU or Vulkan
  build.
- **Gemma 4 reasoning:** with its default reasoning on, Gemma 4 spends the
  whole output budget thinking and returns nothing. `lmstudio.env` turns
  it off.
- **Full cold build of `dataset_v7`** with Gemma 4, one request at a time:
  about 42 minutes, and all 13 bundled questions were answered (7-11 s
  each). It produced 256 nodes, against 345 for the May 2026 phi-4
  artifacts linked the same way. The 464 nodes in the archived v7 database
  are not a fair comparison: that graph was never re-merged (56 duplicate
  groups, 64 ids) and kept 55 nodes from older builds. With the same
  pipeline, Gemma 4 produced about a quarter fewer nodes than phi-4.
- **Build from the compiled artifacts** (the `dataset-v7-compiled`
  release), CUDA engine: 143 s for the link, the duplicate merge, densify
  and all 13 bundled questions (8-11 s each). All 163 artifacts were
  reused, and no extraction call was made. Result: 345 nodes, 532 edges
  (548 before densify).
- **phi-4 today:** it no longer fits fully on a 12 GB card next to a
  desktop session's GPU use (about 1.7 GB). Loaded with `--gpu 0.85` it
  ran at about 13 tokens/s and extracted the glossary in 487 s.

---

## Out of scope here (not investigated)

- The Streamlit UI's startup cost and per-query latency.
- The graph densification pass (`compiler.densify_graph`) — not
  inspected. May have similar O(N²) patterns.
- The `merge_duplicate_nodes` pass — only runs on `--cleanup` or full
  build, not on this relink path.
- Cold-rebuild path (no cache, full LLM extraction). Different
  performance regime; this document is about incremental relinks.
