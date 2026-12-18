#!/usr/bin/env python3
"""Run KC's LLM extraction through the Anthropic Message Batches API (50% off).

KC calls the LLM one prompt at a time, but its response cache is keyed on
(model, prompt, params, prompt-file version). So a build can be fed from a
batch without touching the pipeline:

  1. record   Dry-run main.py with a recording LLM: every extraction prompt is
              written to a JSONL with its exact cache key. The recorder returns
              "{}" (a valid empty batch), so no repair prompts are triggered.
              Use a throwaway --db; nothing is sent anywhere.
  2. submit   Compute the worst-case cost (no cache hits, every answer at
              max_tokens) and refuse if it exceeds --budget. Otherwise submit
              one Message Batch and save its id.
  3. collect  Poll until the batch ends, write each successful answer into
              KC's response cache under its key, and report the ACTUAL cost
              from the usage records.
  4. Run the real build with CACHE_ENABLED=true and KC_LLM_PROVIDER=anthropic:
     every extraction is a cache hit. Anything not in the batch (queries,
     repair prompts) goes to the live API as usual.

Batches can take up to 24 h (usually minutes). The batch API does not accept
server-side `fallbacks`, so a refused request is reported and left uncached.

Usage:
  python tools/claude_batch.py record  --out RUN_DIR -- <main.py args, incl. a throwaway --db>
  python tools/claude_batch.py submit  --out RUN_DIR --budget 2.00
  python tools/claude_batch.py collect --out RUN_DIR [--wait]
Model: KC_EXTRACTION_MODEL (e.g. claude-sonnet-5-5).
"""
import argparse
import json
import os
import runpy
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

# Batch prices, USD per million tokens (50% of standard), read 2026-12-18 from
# the claude-api skill's model table: Sonnet 5.5 standard is $2 in / $10 out.
BATCH_PRICES = {
    # Fable 5.2 standard: $8 in / $40 out, cache reads $0.20, writes 1.25x input.
    "claude-fable-5-2": {"in": 4.00, "out": 20.00, "cache_read": 0.10, "cache_write": 5.00},
    "claude-sonnet-5-5": {"in": 1.00, "out": 5.00, "cache_read": 0.05, "cache_write": 1.25},
    "claude-opus-5-5": {"in": 2.00, "out": 10.00, "cache_read": 0.10, "cache_write": 2.50},
    "claude-haiku-5-5": {"in": 0.05, "out": 0.25, "cache_read": 0.005, "cache_write": 0.0625},
}
CHARS_PER_TOKEN = 2.4  # conservative for Anthropic's tokenizer (OpenRF AI_REVIEW_PANELS §3)
SPLIT_MARKER = 'Input: "'


def _paths(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    return out / "prompts.jsonl", out / "batch.json", out / "results.jsonl"


def cmd_record(out: Path, main_args):
    import llm_client
    from graph.llm_cache import LLMCache, prompts_version

    prompts_file, _, _ = _paths(out)
    seen = set()
    if prompts_file.exists():
        seen = {json.loads(l)["key"] for l in prompts_file.read_text().splitlines() if l}
    pv = prompts_version(Path("domain_prompts.json"))

    class Recorder:
        def __init__(self, model):
            self.model = model

        def generate(self, prompt, json_mode=False, schema=None):
            # Only extraction prompts are predictable ahead of the build;
            # query-time prompts depend on the graph and go live later.
            if json_mode and SPLIT_MARKER in prompt:
                key = LLMCache.make_key(self.model, prompt, {"json_mode": json_mode, "schema": schema}, pv)
                if key not in seen:
                    seen.add(key)
                    with open(prompts_file, "a", encoding="utf-8") as f:
                        f.write(json.dumps({"key": key, "model": self.model, "prompt": prompt}) + "\n")
                return "{}"
            return ""

    llm_client.get_llm = lambda provider, model, *a, **k: Recorder(model)
    os.environ["CACHE_ENABLED"] = "false"
    sys.argv = ["main.py"] + main_args
    try:
        runpy.run_path(str(REPO / "main.py"), run_name="__main__")
    except SystemExit:
        pass
    n = sum(1 for _ in open(prompts_file)) if prompts_file.exists() else 0
    print(f"[record] {n} extraction prompts in {prompts_file}")


def _content(prompt):
    cut = prompt.rfind(SPLIT_MARKER)
    if cut <= 0:
        return [{"type": "text", "text": prompt}]
    return [{"type": "text", "text": prompt[:cut], "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": prompt[cut:]}]


def _params(model, max_tokens, effort):
    p = {"model": model, "max_tokens": max_tokens}
    if model.startswith("claude-fable"):
        # Thinking is always on and cannot be configured off; depth via effort.
        # max_tokens covers thinking + answer.
        p["output_config"] = {"effort": effort or "high"}
    else:
        p["thinking"] = {"type": "between_tools"}  # Sonnet 5.5: thinking off
        if effort:
            p["output_config"] = {"effort": effort}
    return p


def cmd_submit(out: Path, budget: float, max_tokens: int, effort=None, dry_run=False):
    import anthropic

    prompts_file, batch_file, _ = _paths(out)
    if batch_file.exists():
        sys.exit(f"[submit] {batch_file} exists: a batch was already submitted for this run. Refusing to bill twice.")
    rows = [json.loads(l) for l in prompts_file.read_text().splitlines() if l]
    models = {r["model"] for r in rows}
    if len(models) != 1 or next(iter(models)) not in BATCH_PRICES:
        sys.exit(f"[submit] need exactly one known model, got {models}")
    model = models.pop()
    price = BATCH_PRICES[model]
    in_tok = sum(len(r["prompt"]) for r in rows) / CHARS_PER_TOKEN
    worst = in_tok * price["cache_write"] / 1e6 + len(rows) * max_tokens * price["out"] / 1e6
    print(f"[submit] {len(rows)} requests to {model}; ~{in_tok:,.0f} input tokens; "
          f"worst case ${worst:.2f} (all cache writes, every answer at {max_tokens} tokens); budget ${budget:.2f}")
    if worst > budget:
        sys.exit("[submit] worst case exceeds the budget; nothing sent.")
    if dry_run:
        print("[submit] dry run: nothing sent.")
        return
    client = anthropic.Anthropic()
    batch = client.messages.batches.create(requests=[
        {"custom_id": r["key"], "params": {
            **_params(model, max_tokens, effort),
            "messages": [{"role": "user", "content": _content(r["prompt"])}],
        }} for r in rows
    ])
    batch_file.write_text(json.dumps({"id": batch.id, "model": model, "n": len(rows), "effort": effort,
                                      "max_tokens": max_tokens,
                                      "worst_case_usd": round(worst, 4), "submitted": time.time()}))
    print(f"[submit] batch {batch.id} submitted")


def cmd_collect(out: Path, wait: bool):
    import anthropic
    from graph.llm_cache import LLMCache

    prompts_file, batch_file, results_file = _paths(out)
    meta = json.loads(batch_file.read_text())
    client = anthropic.Anthropic()
    while True:
        b = client.messages.batches.retrieve(meta["id"])
        print(f"[collect] {b.processing_status}: {b.request_counts}")
        if b.processing_status == "ended" or not wait:
            break
        time.sleep(30)
    if b.processing_status != "ended":
        return
    prompts = {json.loads(l)["key"]: json.loads(l)["prompt"]
               for l in prompts_file.read_text().splitlines() if l}
    cache = LLMCache(REPO / "data" / "llm_cache.db")
    price = BATCH_PRICES[meta["model"]]
    cost = 0.0
    stored = trunc = failed = 0
    with open(results_file, "w", encoding="utf-8") as rf:
        for entry in client.messages.batches.results(meta["id"]):
            res = entry.result
            if res.type != "succeeded":
                failed += 1
                rf.write(json.dumps({"key": entry.custom_id, "type": res.type}) + "\n")
                continue
            msg = res.message
            u = msg.usage
            cost += (u.input_tokens * price["in"] + (u.cache_read_input_tokens or 0) * price["cache_read"]
                     + (u.cache_creation_input_tokens or 0) * price["cache_write"]
                     + u.output_tokens * price["out"]) / 1e6
            text = "".join(bl.text for bl in msg.content if bl.type == "text")
            rf.write(json.dumps({"key": entry.custom_id, "stop": msg.stop_reason,
                                 "usage": u.model_dump(), "text": text}) + "\n")
            # Leave refused or truncated answers out of the cache: the live
            # build will re-ask them instead of parsing half an answer.
            if msg.stop_reason != "end_turn" or not text:
                trunc += 1
                continue
            cache.store(entry.custom_id, meta["model"], prompts.get(entry.custom_id, ""), text,
                        metadata={"json_mode": True, "batch": meta["id"]}, call_type="extraction")
            stored += 1
    print(f"[collect] cached {stored}, not cached {trunc} (refused/truncated), failed {failed}; "
          f"ACTUAL cost ${cost:.4f} (worst case was ${meta['worst_case_usd']})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["record", "submit", "collect"])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--budget", type=float, default=1.0)
    ap.add_argument("--max-tokens", type=int, default=int(os.environ.get("KC_LLM_MAX_TOKENS", "4096")))
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--effort", default=None, help="output_config.effort (Fable default: high)")
    ap.add_argument("--dry-run", action="store_true", help="submit: print the worst case and stop")
    args, rest = ap.parse_known_args()
    if rest and rest[0] == "--":
        rest = rest[1:]
    if args.cmd == "record":
        cmd_record(args.out, rest)
    elif args.cmd == "submit":
        cmd_submit(args.out, args.budget, args.max_tokens, args.effort, args.dry_run)
    else:
        cmd_collect(args.out, args.wait)


if __name__ == "__main__":
    main()
