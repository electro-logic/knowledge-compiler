"""Write the blind relation-review bundle: glossary + shuffled, anonymised relation sets.

Writes review_prompt.md (paste into the reviewer) and review_key.json (label -> model,
do not show the reviewer). Sets whose artifact is missing are skipped and reported.
Usage: make_bundle.py RUNS_DIR
"""
import glob
import json
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
# Directory holding one --db folder per extractor run (kc-<name>/compiled/...).
S = sys.argv[1] if len(sys.argv) > 1 else "runs"
OUT = REPO / "logs/extractor-eval-2026-12"
GLOSSARY = REPO / "dataset_v7/01_formal_sciences/01_mathematics/01_geometry_and_topology/glossary.md"
ARCHIVED_PHI4 = REPO / "data/compiled/dataset_v7/01_formal_sciences__01_mathematics__01_geometry_and_topology__glossary.md.kir.json"

RUNS = [
    (f"{S}/kc-cuda1", "Gemma 4 12B QAT (LM Studio, local)"),
    (f"{S}/kc-db-qwen", "Qwen4-35B-A3B Compact (Strata, local)"),
    (f"{S}/kc-ds", "DeepSeek-V4.1-Flash-1214 (API, deepseek-flash)"),
    (f"{S}/kc-sonnet-5-5", "Claude Sonnet 5.5 (batch API)"),
    (f"{S}/kc-fable-5-2", "Claude Fable 5.2 (batch API, effort medium)"),
    (f"{S}/kc-phi-4", "phi-4 Q4_K_M (LM Studio, today's prompts)"),
    (f"{S}/kc-phi-4-reasoning-plus", "phi-4-reasoning-plus Q4_K_M (LM Studio, today's prompts)"),
    (str(ARCHIVED_PHI4), "phi-4 (archived v7 run, May 2026, prompts truncated at 6144 tokens)"),
]


def artifact(path):
    if path.endswith(".json"):
        return path if Path(path).exists() else None
    hits = glob.glob(f"{path}/compiled/**/*glossary.md.kir.json", recursive=True)
    return hits[0] if hits else None


sets = []
for path, name in RUNS:
    f = artifact(path)
    if not f:
        print(f"skipped (no artifact): {name}", file=sys.stderr)
        continue
    d = json.load(open(f))
    b = d.get("batch", d)
    sets.append((name, sorted({(r["source"], r["relation"], r["target"]) for r in b["relations"]})))

rng = random.Random(20261218)
rng.shuffle(sets)
labels = "ABCDEFGH"[: len(sets)]
parts, key = [], {}
for lab, (name, rels) in zip(labels, sets):
    key[lab] = name
    rels = rels[:]
    rng.shuffle(rels)
    lines = [f"{lab}{i}. {s} --{r}--> {t}" for i, (s, r, t) in enumerate(rels, 1)]
    parts.append(f"### Set {lab} ({len(rels)} relations)\n" + "\n".join(lines))

prompt = f"""You are reviewing knowledge-graph relations extracted from a short geometry and topology glossary by {len(sets)} different extractors. The extractors are anonymous; judge each relation on its own merits.

Relation types (read "X --type--> Y" as a sentence about X):
- depends_on: X cannot be defined or stated without Y.
- part_of: X is a component or special case contained in Y.
- enables: Y follows from, or is made possible by, X.
- implements: X is a concrete procedure or realisation of Y.
- used_in: X is applied within Y.
- similar_to: X and Y are analogous, equivalent, or one generalises the other.
- contradicts: X and Y cannot both hold in the same setting.
- Any other type name is itself an error (wrong_type).

For EVERY relation give one verdict:
- correct: true, the right direction and a reasonable type;
- wrong_direction: true only with source and target swapped;
- wrong_type: the two concepts are related, but not like this;
- unsupported: false, or not supported by the glossary or standard mathematics;
- trivial: technically true but useless (a self-loop or a near-tautology).
Duplicates within a set have already been removed.

Output format, one line per relation, no other prose until the summary:
<id> <verdict> [optional note of at most 12 words]

After all relations, write a summary table: for each set, its count of each verdict and its % correct.
Then name the single most serious systematic error you saw in each set, in one line each.
If you are running out of space, shorten the notes rather than skipping relations.
Finish with the line END OF REVIEW.

## The glossary the relations were extracted from

{GLOSSARY.read_text()}

## The relation sets

""" + "\n\n".join(parts) + "\n"

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "review_prompt.md").write_text(prompt)
(OUT / "review_key.json").write_text(json.dumps(key, indent=1) + "\n")
n = sum(len(r) for _, r in sets)
print(f"{len(sets)} sets, {n} relations, {len(prompt)} chars (~{int(len(prompt) / 2.4)} tokens, Anthropic estimate)")
