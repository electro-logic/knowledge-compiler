#!/usr/bin/env python3
"""Scores Phase-1 bench runs against the frozen gold reference.

Implements exactly the rules pre-registered in logs/v8/phase1/gold.json:

  e1 entity gap      1 - (required entities found / required entities)
  e2 relation gap    1 - (required relations found / required relations)
  e3 dangling        relations whose source/target id is not defined in the batch
  e4 noise nodes     nodes matching a pre-registered layout-artifact trap
  e5 negation errors relations (or nodes) matching a pre-registered inverted-negation trap

  extraction_error_rate = mean(e1..e5) per chunk, averaged over chunks;
  a chunk with no schema-valid batch scores 1.0.

Separation of concerns, as documented in gold.json: recall (e1/e2) asks "was
the knowledge expressed at all", so a relation endpoint may resolve either via
node id or by naming the entity directly. Structural soundness (e3) is strict:
only id-resolvable endpoints count as linked, because an unlinkable edge never
reaches the graph. An edge can therefore be credited for recall and still be
penalised as dangling — both failures are real and are reported separately.

Usage: python tools/v8_bench/score_bench.py [--runs logs/v8/phase1/runs] [--json]
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GOLD = REPO / "logs/v8/phase1/gold.json"
RUNS = REPO / "logs/v8/phase1/runs"


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", str(text).lower())).strip()


def words(text: str) -> set:
    return set(norm(text).split())


def token_in(tok: str, w: set) -> bool:
    """Word-level match with a prefix allowance for morphological variants.

    Exact match, or either side is a prefix of the other when the shorter form is
    >= 4 characters. This is what makes gold token 'violation' match a model's
    'Violations' and 'cascad' match 'cascading'/'cascaded'. The >= 4 floor keeps
    short tokens strict, so 'c' (the post-scale C counter) cannot match 'clock'.
    """
    if tok in w:
        return True
    return any((len(tok) >= 4 and word.startswith(tok)) or (len(word) >= 4 and tok.startswith(word))
               for word in w)


def matches_alts(text: str, alternatives: list) -> bool:
    """True if every token of at least one alternative matches a word in text."""
    w = words(text)
    return any(all(token_in(tok, w) for tok in alt) for alt in alternatives)


def node_text(node: dict) -> str:
    return " ".join([str(node.get("name", "")), str(node.get("id", "")),
                     " ".join(str(a) for a in node.get("aliases", []) or [])])


def all_nodes(batch: dict) -> list:
    return (batch.get("concepts") or []) + (batch.get("patterns") or []) + (batch.get("failures") or [])


def score_chunk(batch: dict | None, gold: dict) -> dict:
    if batch is None:
        return {"valid": False, "e1": 1.0, "e2": 1.0, "e3": 1.0, "e4": 1.0, "e5": 1.0,
                "error": 1.0, "found_entities": [], "missed_entities": list(gold["entities"]),
                "found_relations": [], "missed_relations": [], "n_nodes": 0, "n_rels": 0,
                "noise_hits": [], "negation_hits": [], "numeric_hits": []}

    nodes = all_nodes(batch)
    rels = batch.get("relations") or []
    by_id = {str(n.get("id", "")).strip(): node_text(n) for n in nodes}

    # e1 — required entities
    found_e, missed_e = [], []
    for key, alts in gold["entities"].items():
        if any(matches_alts(node_text(n), alts) for n in nodes):
            found_e.append(key)
        else:
            missed_e.append(key)
    e1 = 1.0 - (len(found_e) / len(gold["entities"])) if gold["entities"] else 0.0

    def resolve(endpoint: str, alts: list) -> bool:
        """Recall-side resolution: by node id, else by the endpoint string itself."""
        eid = str(endpoint).strip()
        if eid in by_id and matches_alts(by_id[eid], alts):
            return True
        return matches_alts(eid, alts)

    # e2 — required relations
    found_r, missed_r = [], []
    for gr in gold["relations"]:
        src_alts, tgt_alts = gold["entities"][gr["source"]], gold["entities"][gr["target"]]
        verbs = {norm(v) for v in gr["verb_class"]}
        hit = any(
            norm(r.get("relation", "")) in verbs
            and resolve(r.get("source", ""), src_alts)
            and resolve(r.get("target", ""), tgt_alts)
            for r in rels
        )
        label = f"{gr['source']} -{'/'.join(gr['verb_class'])}-> {gr['target']}"
        (found_r if hit else missed_r).append(label)
    e2 = 1.0 - (len(found_r) / len(gold["relations"])) if gold["relations"] else 0.0

    # e3 — dangling edges (strict id resolution)
    dangling = [r for r in rels
                if str(r.get("source", "")).strip() not in by_id
                or str(r.get("target", "")).strip() not in by_id]
    e3 = len(dangling) / len(rels) if rels else 0.0

    # e4 — layout-artifact nodes
    noise_alts = [a for trap in gold.get("noise_traps", []) for a in trap["node_tokens"]]
    noise_hits = [n.get("name") for n in nodes if noise_alts and matches_alts(node_text(n), noise_alts)]
    e4 = len(noise_hits) / len(nodes) if nodes else 0.0

    # e5 — inverted-negation traps (relation-shaped and node-shaped)
    negation_hits = []
    for trap in gold.get("negation_traps", []):
        if "relation" in trap:
            t = trap["relation"]
            src_alts, tgt_alts = gold["entities"][t["source"]], gold["entities"][t["target"]]
            verbs = {norm(v) for v in t["verb_class"]}
            for r in rels:
                if (norm(r.get("relation", "")) in verbs
                        and resolve(r.get("source", ""), src_alts)
                        and resolve(r.get("target", ""), tgt_alts)):
                    negation_hits.append(f"{r.get('source')} -{r.get('relation')}-> {r.get('target')}")
        if "node_tokens" in trap:
            for n in nodes:
                if matches_alts(node_text(n), trap["node_tokens"]):
                    negation_hits.append(f"node:{n.get('name')}")
    e5 = min(1.0, len(negation_hits) / max(1, len(rels)))

    # numeric fidelity — reported only, never part of the aggregate
    blob = json.dumps(batch, ensure_ascii=False).lower()
    numeric_hits = [f["fact"] for f in gold.get("numeric_facts", []) if str(f["value"]).lower() in blob]

    return {"valid": True, "e1": e1, "e2": e2, "e3": e3, "e4": e4, "e5": e5,
            "error": (e1 + e2 + e3 + e4 + e5) / 5.0,
            "found_entities": found_e, "missed_entities": missed_e,
            "found_relations": found_r, "missed_relations": missed_r,
            "n_nodes": len(nodes), "n_rels": len(rels),
            "noise_hits": noise_hits, "negation_hits": negation_hits,
            "numeric_hits": numeric_hits}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=str(RUNS))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--anchor", default="phi-4@q4_k_m")
    args = ap.parse_args()

    gold = json.loads(GOLD.read_text())["chunks"]
    rows = []
    for path in sorted(Path(args.runs).glob("*.json")):
        run = json.loads(path.read_text())
        prompts = run.get("prompts", "domain_prompts.json")
        prompt_tag = "legacy" if prompts == "domain_prompts.json" else "v8"
        if not run.get("load_ok", False):
            rows.append({"model": run["model"], "mode": run.get("mode", "json"),
                         "prompt": prompt_tag, "load_ok": False,
                         "error": run.get("load_error", "")[:120]})
            continue
        per_chunk, times = {}, []
        for cid, gspec in gold.items():
            rec = run["chunks"].get(cid)
            if rec is None:
                continue
            per_chunk[cid] = score_chunk(rec.get("batch"), gspec)
            per_chunk[cid]["call_s"] = rec.get("call_s", 0)
            per_chunk[cid]["first_attempt_valid"] = rec.get("first_attempt_valid", False)
            per_chunk[cid]["repair_used"] = rec.get("repair_used", False)
            times.append(rec.get("call_s", 0) + rec.get("repair_s", 0))
        if not per_chunk:
            continue
        n = len(per_chunk)
        agg = {k: sum(c[k] for c in per_chunk.values()) / n for k in ("e1", "e2", "e3", "e4", "e5", "error")}
        rows.append({
            "model": run["model"], "mode": run.get("mode", "json"),
            "prompt": prompt_tag, "load_ok": True,
            "ram_mib": run.get("ram_mib"), "vram_mib": run.get("vram_mib"),
            "valid_chunks": sum(1 for c in per_chunk.values() if c["valid"]),
            "first_pass_valid": sum(1 for c in per_chunk.values() if c["first_attempt_valid"]),
            "chunks": n, "avg_s": sum(times) / n, **agg, "per_chunk": per_chunk,
        })

    if args.json:
        print(json.dumps(rows, indent=2))
        return 0

    ok = [r for r in rows if r.get("load_ok")]
    ok.sort(key=lambda r: r["error"])
    anchor = next((r for r in ok if r["model"] == args.anchor
                   and r["mode"] == "json" and r["prompt"] == "legacy"), None)

    print(f"\n{'model':30s} {'mode':7s} {'prompt':7s} {'valid':>6s} {'1st':>4s} {'err':>6s} "
          f"{'e1ent':>6s} {'e2rel':>6s} {'e3dng':>6s} {'e4noi':>6s} {'e5neg':>6s} {'s/chunk':>8s} {'VRAM':>7s}")
    print("-" * 126)
    for r in ok:
        rel = ""
        if anchor and r is not anchor and anchor["error"] > 0:
            rel = f"  ({(anchor['error'] - r['error']) / anchor['error'] * 100:+.0f}% vs anchor)"
        print(f"{r['model'][:29]:30s} {r['mode']:7s} {r['prompt']:7s} {r['valid_chunks']}/{r['chunks']:<4d} "
              f"{r['first_pass_valid']:>4d} {r['error']:6.3f} {r['e1']:6.3f} {r['e2']:6.3f} "
              f"{r['e3']:6.3f} {r['e4']:6.3f} {r['e5']:6.3f} {r['avg_s']:8.1f} "
              f"{(r['vram_mib'] or 0):6d}M{rel}")
    for r in rows:
        if not r.get("load_ok"):
            print(f"{r['model'][:33]:34s} {'LOAD FAILED':>20s}  {r['error']}")

    if anchor:
        print(f"\nanchor = {anchor['model']} [legacy prompt, json mode] (error {anchor['error']:.3f}); "
              f"kill bar = error <= {anchor['error'] * 0.8:.3f} (>=20% relative reduction)")
        preregistered = [r for r in ok if r["mode"] == "json" and r["prompt"] == "legacy"]
        best = next((r for r in preregistered if r is not anchor), None)
        if best:
            cut = (anchor["error"] - best["error"]) / anchor["error"] * 100
            verdict = "CLEARS" if cut >= 20 else "MISSES"
            print(f"best challenger (pre-registered arm) = {best['model']} "
                  f"(error {best['error']:.3f}) -> {cut:+.1f}% : {verdict} the bar")
        diagnostics = [r for r in ok if not (r["mode"] == "json" and r["prompt"] == "legacy")]
        if diagnostics:
            print("\ndiagnostic arms (reported separately; cannot move the verdict):")
            for r in sorted(diagnostics, key=lambda x: x["error"]):
                d = (anchor["error"] - r["error"]) / anchor["error"] * 100
                print(f"  {r['model'][:29]:30s} mode={r['mode']:7s} prompt={r['prompt']:7s} "
                      f"err={r['error']:.3f} e2rel={r['e2']:.3f}  ({d:+.1f}% vs anchor)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
