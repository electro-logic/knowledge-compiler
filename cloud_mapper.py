"""
cloud_mapper.py — Map phase of the Knowledge Graph Cloud Pipeline.

Reads .md files from the 16-domain dataset hierarchy, groups them into
batches of N files per folder, and sends each batch to the Grok Fast API
for KIR extraction.  Validated JSON results land in graph_batches/ for the
graph_reducer.py Reduce phase.

Batches are identified by a deterministic SHA-256 content hash, so interrupted
runs resume automatically — already-completed batches are skipped.

Environment:
    XAI_API_KEY   — xAI API key (required)

Usage:
    XAI_API_KEY=xai-... python cloud_mapper.py \\
        --path dataset_eng/ \\
        --out  graph_batches/ \\
        [--batch-size 4] [--concurrency 5] [--model grok-3-fast]
"""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ir.schema import IRBatch

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("cloud_mapper")

# ── Grok API constants ─────────────────────────────────────────────────────────
_API_URL       = "https://api.x.ai/v1/chat/completions"
_DEFAULT_MODEL = "grok-3-fast"
_MAX_TOKENS    = 8192
_TIMEOUT_S     = 180

# ── Extraction system prompt ───────────────────────────────────────────────────
_SYSTEM_PROMPT = """\
You are a senior hardware architect and polymath engineer. Convert technical
documentation into a Knowledge Intermediate Representation (KIR) JSON object.

OUTPUT: return ONLY valid JSON with this exact structure:
{ "concepts": [...], "patterns": [...], "failures": [...], "relations": [...] }

NODE FIELDS (all node types must include these):
- "id"              : unique lowercase_snake_case (e.g. "concept_pll")
- "name"            : canonical human-readable name
- "layer"           : "physics" | "timing" | "architecture" | "rtl"
- "domain"          : "digital_logic" | "fpga_fabric" | "asic_design" |
                      "aerospace_hardware" | "software_systems" |
                      "materials_science" | "power_systems" | "communications" |
                      "bioengineering" | "mechanical_logic"
- "functional_role" : "power" | "timing" | "reset" | "cdc" | "data_integrity" |
                      "radiation_hardening" | "signal_processing" | "control" |
                      "security" | "memory"  (or null)
- "aliases"         : MANDATORY list of up to 5 synonyms / abbreviations /
                      alternate names (e.g. ["PLL","phase-locked loop"]).
                      Use [] only if genuinely no aliases exist.
                      This field drives entity resolution — do not omit it.

TYPE-SPECIFIC FIELDS:
- ConceptNode  : "description" (string)
- PatternNode  : "problem" (string), "solution" (string),
                 "tradeoffs" (list of strings)
- FailureNode  : "symptom" (string), "root_cause" (string), "fix" (string|null)

RELATION FIELDS:
- "id"           : unique lowercase_snake_case
- "source"       : node id  (NEVER null/none/empty)
- "target"       : node id  (NEVER null/none/empty)
- "relation"     : causes | depends_on | used_in | fixes | contradicts |
                   part_of | similar_to | implements | prevents | mitigates |
                   increases | decreases | trades_off | enables
- "confidence"   : 0.0–1.0
                   ≥0.95 = physical law  |  0.85–0.94 = strong consensus
                   0.70–0.84 = domain practice  |  <0.70 = inferred
- "reasoning"    : one-sentence explanation
- "context_scope": "FPGA Fabric" | "ASIC Design" | "Universal" | domain name

CAUSAL LAWS:
- "causes"      : only for direct physical/logical mechanism
- "fixes"/"prevents": source MUST be a pattern or solution node
- "contradicts" : when the same technique is best-practice in one domain
                  but an anti-pattern in another (e.g. clock gating ASIC vs FPGA)
- "depends_on"  : when a pattern requires another concept to function

Extract ONLY knowledge explicitly supported by the provided text.
"""


def _build_user_prompt(files: List[Tuple[str, str]]) -> str:
    """Concatenates (filename, content) pairs into a single extraction prompt."""
    parts = ["Extract KIR from the following technical documents:\n"]
    for fname, content in files:
        parts.append(f"\n### DOCUMENT: {fname}\n{content}\n")
    parts.append("\nOutput ONE unified JSON object covering ALL documents above.")
    return "".join(parts)


def _batch_id(file_paths: List[Path]) -> str:
    """12-char SHA-256 hash of sorted absolute paths — stable across reruns."""
    key = "|".join(sorted(p.resolve().as_posix() for p in file_paths)).encode()
    return hashlib.sha256(key).hexdigest()[:12]


def _collect_md_files(root: Path) -> List[Path]:
    """Recursively finds .md files, excluding glossary and question files."""
    excludes = {"glossary.md", "questions.md"}
    return sorted(
        p for p in root.rglob("*.md")
        if p.name.lower() not in excludes
    )


def _make_batches(files: List[Path], batch_size: int) -> List[List[Path]]:
    """Groups files by parent folder first; splits large folders into sub-batches."""
    folder_map: Dict[Path, List[Path]] = {}
    for f in files:
        folder_map.setdefault(f.parent, []).append(f)
    batches: List[List[Path]] = []
    for folder_files in folder_map.values():
        for i in range(0, len(folder_files), batch_size):
            batches.append(folder_files[i : i + batch_size])
    return batches


def _sanitize(raw: str) -> str:
    """Strips markdown fences that some models add despite response_format."""
    raw = raw.strip()
    if raw.startswith("```"):
        parts = raw.split("```", 2)
        raw = parts[1][4:] if parts[1].startswith("json") else parts[1]
    return raw.strip()


async def _call_grok(
    session: httpx.AsyncClient,
    api_key: str,
    model: str,
    file_contents: List[Tuple[str, str]],
    max_retries: int = 3,
) -> Optional[Dict[str, Any]]:
    """Posts a batch to Grok with exponential-backoff retry on 429/5xx."""
    payload = {
        "model":           model,
        "temperature":     0.0,
        "max_tokens":      _MAX_TOKENS,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user",   "content": _build_user_prompt(file_contents)},
        ],
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type":  "application/json",
    }

    for attempt in range(max_retries):
        try:
            resp = await session.post(
                _API_URL, json=payload, headers=headers, timeout=_TIMEOUT_S
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return json.loads(_sanitize(content))

        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 429:
                wait = 5 * (2 ** attempt)
                logger.warning(f"Rate-limited (429). Waiting {wait}s (attempt {attempt+1}/{max_retries})...")
                await asyncio.sleep(wait)
            else:
                logger.error(f"HTTP {status}: {exc.response.text[:300]}")
                return None

        except json.JSONDecodeError as exc:
            logger.error(f"JSON decode failed: {exc}")
            return None

        except Exception as exc:
            wait = 2 * (2 ** attempt)
            logger.warning(f"Request error ({exc}). Retry in {wait}s...")
            await asyncio.sleep(wait)

    logger.error("All retries exhausted.")
    return None


async def _process_batch(
    batch: List[Path],
    out_dir: Path,
    api_key: str,
    model: str,
    sem: asyncio.Semaphore,
) -> bool:
    """Skips already-done batches; otherwise calls API, validates, and saves."""
    bid      = _batch_id(batch)
    out_file = out_dir / f"batch_{bid}.json"

    if out_file.exists():
        logger.info(f"[SKIP] {out_file.name}")
        return True

    file_names = [p.name for p in batch]
    logger.info(f"[BATCH {bid}] {file_names}")

    file_contents: List[Tuple[str, str]] = []
    for p in batch:
        try:
            file_contents.append((p.name, p.read_text(encoding="utf-8")))
        except OSError as exc:
            logger.error(f"Cannot read {p}: {exc}")
            return False

    async with sem:
        async with httpx.AsyncClient() as session:
            raw = await _call_grok(session, api_key, model, file_contents)

    if raw is None:
        logger.error(f"[BATCH {bid}] API returned no data.")
        return False

    try:
        validated = IRBatch(**raw).model_dump()
        validated["_meta"] = {
            "batch_id":    bid,
            "source_files": [str(p) for p in batch],
            "model":       model,
        }
        out_file.write_text(json.dumps(validated, indent=2, ensure_ascii=False), encoding="utf-8")
        n_nodes = (
            len(validated["concepts"])
            + len(validated["patterns"])
            + len(validated["failures"])
        )
        logger.info(
            f"[BATCH {bid}] OK — {n_nodes} nodes, "
            f"{len(validated['relations'])} relations → {out_file.name}"
        )
        return True

    except Exception as exc:
        # Save raw output so the batch can be manually fixed or re-reduced
        raw_file = out_dir / f"batch_{bid}_raw.json"
        raw_file.write_text(json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.error(
            f"[BATCH {bid}] Pydantic validation failed ({exc}). "
            f"Raw response saved to {raw_file.name}."
        )
        return False


async def run_mapper(
    dataset_root: Path,
    out_dir: Path,
    api_key: str,
    model: str,
    batch_size: int,
    concurrency: int,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    md_files = _collect_md_files(dataset_root)
    if not md_files:
        logger.warning(f"No .md files found under {dataset_root}")
        return

    batches = _make_batches(md_files, batch_size)
    logger.info(
        f"Discovered {len(md_files)} .md files across "
        f"{len(set(p.parent for p in md_files))} domains → "
        f"{len(batches)} batches (≤{batch_size} files each, "
        f"{concurrency} concurrent API calls)"
    )

    sem   = asyncio.Semaphore(concurrency)
    tasks = [_process_batch(b, out_dir, api_key, model, sem) for b in batches]
    results = await asyncio.gather(*tasks)

    ok  = sum(1 for r in results if r)
    bad = len(results) - ok
    logger.info(f"Map phase complete: {ok}/{len(batches)} batches OK"
                + (f", {bad} failed" if bad else "") + ".")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Cloud Map phase — batch-extract KIR from .md files via Grok Fast."
    )
    parser.add_argument("--path",        required=True,            help="Dataset root directory")
    parser.add_argument("--out",         default="graph_batches",  help="Output dir for JSON batches")
    parser.add_argument("--batch-size",  type=int, default=4,      help="Files per API call (default 4)")
    parser.add_argument("--concurrency", type=int, default=5,      help="Max concurrent API calls (default 5)")
    parser.add_argument("--model",       default=_DEFAULT_MODEL,   help=f"Grok model (default {_DEFAULT_MODEL})")
    args = parser.parse_args()

    api_key = os.environ.get("XAI_API_KEY", "")
    if not api_key:
        logger.error("XAI_API_KEY environment variable is not set.")
        sys.exit(1)

    asyncio.run(run_mapper(
        dataset_root=Path(args.path),
        out_dir=Path(args.out),
        api_key=api_key,
        model=args.model,
        batch_size=args.batch_size,
        concurrency=args.concurrency,
    ))


if __name__ == "__main__":
    main()
