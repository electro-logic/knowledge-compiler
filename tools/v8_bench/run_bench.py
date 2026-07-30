#!/usr/bin/env python3
"""Phase-1 extractor bench runner: one model at a time, fixed sample, raw outputs saved.

Faithful to the shipped extraction contract: the prompt comes from the real
IRPrompts.extract_ir_chunk(), the call uses json_mode=True exactly as
KnowledgeExtractor does, and parsing/validation reuses the real IRBatch schema
including its repair pass. What this script adds is instrumentation — per-stage
timings, first-attempt vs post-repair validity, and model footprint.

Scoring lives in score_bench.py so runs can be re-scored without re-running.

Usage:
  python tools/v8_bench/run_bench.py --models phi-4@q4_k_m,qwen3.5-9b@q8_0 --ctx 16384
  python tools/v8_bench/run_bench.py --models phi-4@q4_k_m --mode schema   # strict json_schema arm
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from extraction.prompt_templates import IRPrompts  # noqa: E402
from ir.schema import IRBatch  # noqa: E402
from llm_client import OpenAICompatClient  # noqa: E402

SAMPLE_DIR = REPO / "logs/v8/phase1/sample"
RUN_DIR = REPO / "logs/v8/phase1/runs"
LMS = Path.home() / ".lmstudio/bin/lms"

# JSON Schema for the strict-structured-output arm. Mirrors IRBatch's shape but
# stays minimal: every field the legacy prompt asks for, nothing more.
NODE_PROPS = {
    "id": {"type": "string"}, "name": {"type": "string"},
    "domain": {"type": "string"}, "layer": {"type": "string"},
    "aliases": {"type": "array", "items": {"type": "string"}},
}
IRBATCH_SCHEMA = {
    "type": "object",
    "properties": {
        "concepts": {"type": "array", "items": {
            "type": "object",
            "properties": {**NODE_PROPS, "description": {"type": "string"}},
            "required": ["id", "name", "description"]}},
        "patterns": {"type": "array", "items": {
            "type": "object",
            "properties": {**NODE_PROPS, "problem": {"type": "string"}, "solution": {"type": "string"}},
            "required": ["id", "name", "problem", "solution"]}},
        "failures": {"type": "array", "items": {
            "type": "object",
            "properties": {**NODE_PROPS, "symptom": {"type": "string"}, "root_cause": {"type": "string"}},
            "required": ["id", "name", "symptom", "root_cause"]}},
        "relations": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "id": {"type": "string"}, "source": {"type": "string"},
                "target": {"type": "string"}, "relation": {"type": "string"},
                "confidence": {"type": "number"}, "reasoning": {"type": "string"},
                "context_scope": {"type": "string"}},
            "required": ["id", "source", "target", "relation", "confidence"]}},
    },
    "required": ["concepts", "patterns", "failures", "relations"],
}


def sh(*args, timeout=600):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def mem_snapshot():
    """(available RAM MiB, GPU used MiB) — deltas across load give the footprint."""
    avail = 0
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            avail = int(line.split()[1]) // 1024
            break
    try:
        out = sh("nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits", timeout=30)
        vram = int(out.stdout.strip().splitlines()[0])
    except Exception:
        vram = -1
    return avail, vram


def sanitize_json(text: str) -> str:
    """The shipped _sanitize_json, plus a fenced-block salvage for chatty models."""
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:-3].strip()
    elif text.startswith("```"):
        text = text[3:-3].strip()
    if not text.startswith("{"):
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S) or re.search(r"(\{.*\})", text, re.S)
        if m:
            text = m.group(1).strip()
    return text


def try_validate(raw: str):
    """-> (IRBatch|None, error|None). Mirrors KnowledgeExtractor._parse_and_validate."""
    try:
        data = json.loads(sanitize_json(raw))
        if not isinstance(data, dict):
            return None, f"top-level JSON is {type(data).__name__}, not object"
        data.setdefault("metadata", {})
        return IRBatch(**data), None
    except Exception as e:
        return None, f"{type(e).__name__}: {str(e)[:300]}"


def run_model(model: str, chunks: list[tuple[str, str]], ctx: int, mode: str,
              gpu: str | None, keep_loaded: bool, prompts_path: str = "domain_prompts.json") -> dict:
    print(f"\n{'='*72}\n{model}   ctx={ctx} mode={mode}\n{'='*72}", flush=True)
    sh(str(LMS), "unload", "--all", timeout=120)
    time.sleep(2)
    base_ram, base_vram = mem_snapshot()

    # --parallel 1 matters: LM Studio sizes the KV cache as ctx PER SLOT, so the
    # default of 4 slots quadruples VRAM and OOMs a 14B Q4 at ctx>=16k on a 12 GB
    # card. The bench is strictly sequential, so one slot is both correct and cheap.
    load_args = [str(LMS), "load", model, "-c", str(ctx), "--parallel", "1", "-y"]
    if gpu:
        load_args += ["--gpu", gpu]
    t0 = time.perf_counter()
    proc = sh(*load_args, timeout=900)
    load_s = time.perf_counter() - t0
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip()[-500:]
        print(f"  LOAD FAILED after {load_s:.0f}s: {err}", flush=True)
        return {"model": model, "ctx": ctx, "mode": mode, "load_ok": False,
                "load_error": err, "load_s": round(load_s, 1), "chunks": {}}

    time.sleep(2)
    load_ram, load_vram = mem_snapshot()
    ram_mib, vram_mib = base_ram - load_ram, load_vram - base_vram
    print(f"  loaded in {load_s:.0f}s · RAM +{ram_mib} MiB · VRAM +{vram_mib} MiB", flush=True)

    prompts = IRPrompts(str(REPO / prompts_path))
    client = OpenAICompatClient(model=model, context_window=ctx)
    result = {"model": model, "ctx": ctx, "mode": mode, "load_ok": True,
              "prompts": prompts_path,
              "load_s": round(load_s, 1), "ram_mib": ram_mib, "vram_mib": vram_mib,
              "chunks": {}}

    for chunk_id, text in chunks:
        prompt = prompts.extract_ir_chunk(text, lexicon_context="")
        t0 = time.perf_counter()
        try:
            if mode == "schema":
                raw = client.generate(prompt, schema=IRBATCH_SCHEMA)
            else:
                raw = client.generate(prompt, json_mode=True)
            call_s = time.perf_counter() - t0
            err = None
        except Exception as e:
            call_s = time.perf_counter() - t0
            raw, err = "", f"{type(e).__name__}: {str(e)[:300]}"

        batch, verr = (None, err) if err else try_validate(raw)
        first_ok = batch is not None

        # Repair pass — the shipped extractor's second chance, same contract.
        repair_used, repair_s = False, 0.0
        if batch is None and raw:
            repair_used = True
            t1 = time.perf_counter()
            try:
                fixed = client.generate(prompts.repair_json_prompt(verr or "invalid JSON"), json_mode=True)
                batch, verr2 = try_validate(fixed)
                verr = verr if batch is None else None
                if batch is None:
                    verr = f"{verr} | after repair: {verr2}"
            except Exception as e:
                verr = f"{verr} | repair call failed: {type(e).__name__}"
            repair_s = time.perf_counter() - t1

        n = {"concepts": 0, "patterns": 0, "failures": 0, "relations": 0}
        if batch is not None:
            n = {"concepts": len(batch.concepts), "patterns": len(batch.patterns),
                 "failures": len(batch.failures), "relations": len(batch.relations)}
        print(f"  {chunk_id:28s} {call_s:6.1f}s  valid={'Y' if batch else 'N'}"
              f"{' (repaired)' if repair_used and batch else ''}  "
              f"c{n['concepts']} p{n['patterns']} f{n['failures']} r{n['relations']}"
              f"{'  ERR ' + (verr or '')[:80] if batch is None else ''}", flush=True)

        result["chunks"][chunk_id] = {
            "call_s": round(call_s, 2), "repair_s": round(repair_s, 2),
            "first_attempt_valid": first_ok, "repair_used": repair_used,
            "valid": batch is not None, "error": verr,
            "counts": n, "raw_response": raw,
            "batch": batch.to_json() if batch is not None else None,
        }

    if not keep_loaded:
        sh(str(LMS), "unload", "--all", timeout=120)
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True, help="comma-separated LM Studio model keys")
    ap.add_argument("--ctx", type=int, default=16384)
    ap.add_argument("--mode", choices=("json", "schema"), default="json",
                    help="json = legacy json_mode contract (default); schema = strict json_schema arm")
    ap.add_argument("--gpu", default=None, help='LM Studio offload ratio: "off", "max", or 0..1')
    ap.add_argument("--prompts", default="domain_prompts.json",
                    help="prompt config; domain_prompts_v8.json runs the relation-focused diagnostic arm")
    ap.add_argument("--chunks", default=None, help="comma-separated chunk ids (default: all)")
    ap.add_argument("--keep-loaded", action="store_true")
    args = ap.parse_args()

    files = sorted(SAMPLE_DIR.glob("*.txt"))
    if args.chunks:
        want = set(args.chunks.split(","))
        files = [f for f in files if f.stem in want]
    if not files:
        print("no sample chunks found — run build_sample.py first", file=sys.stderr)
        return 1
    chunks = [(f.stem, f.read_text(encoding="utf-8")) for f in files]

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("CACHE_ENABLED", "false")  # never cache a bench

    for model in [m.strip() for m in args.models.split(",") if m.strip()]:
        res = run_model(model, chunks, args.ctx, args.mode, args.gpu, args.keep_loaded, args.prompts)
        slug = re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")
        suffix = "" if args.mode == "json" else f".{args.mode}"
        if args.prompts != "domain_prompts.json":
            suffix += ".v8prompt"
        out = RUN_DIR / f"{slug}{suffix}.json"
        out.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"  -> {out.relative_to(REPO)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
