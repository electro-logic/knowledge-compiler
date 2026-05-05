"""
Cache administration tool for Knowledge Compiler v7.2.5.

Subcommands:
  --stats                      Show hit rates, entry counts, DB size
  --clear                      Wipe all cache entries (both tables)
  --invalidate-model MODEL     Remove all entries for a specific model
  --invalidate-older-than N    Remove entries older than N days
  --inspect KEY                Show full prompt and response for a cache key
  --compilation-stats          Show .kir.json artifact counts, sizes, stale counts
  --recompile DATASET          Force recompile a dataset (deletes its compiled artifacts)
"""

import argparse
import json
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="LLM + compilation cache admin for Knowledge Compiler",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--db", default="data/llm_cache.db",
        help="Path to LLM cache DB (default: data/llm_cache.db)",
    )
    parser.add_argument(
        "--data-dir", default="data",
        help="Root data directory for compiled artifacts (default: data)",
    )
    parser.add_argument("--stats", action="store_true", help="Show LLM cache statistics")
    parser.add_argument("--clear", action="store_true", help="Wipe all LLM cache entries")
    parser.add_argument("--invalidate-model", metavar="MODEL", help="Remove LLM cache entries for MODEL")
    parser.add_argument("--invalidate-older-than", metavar="N", type=int, help="Remove LLM cache entries older than N days")
    parser.add_argument("--inspect", metavar="KEY", help="Show full record for a cache key")
    parser.add_argument("--compilation-stats", action="store_true", help="Show compiled artifact counts, sizes, and stale counts")
    parser.add_argument("--recompile", metavar="DATASET", help="Delete compiled artifacts for DATASET, forcing a full recompile on next rebuild")
    args = parser.parse_args()

    sys.path.insert(0, str(Path(__file__).parent.parent))

    # ── Compilation-cache subcommands (no LLM DB needed) ─────────────────────

    if args.compilation_stats:
        try:
            from graph.compilation_cache import CompilationCache
        except ImportError as e:
            print(f"[cache_admin] Cannot import CompilationCache: {e}")
            sys.exit(1)

        cc = CompilationCache(data_dir=Path(args.data_dir))
        stats = cc.compilation_stats()
        if not stats:
            print("[cache_admin] No compiled artifacts found.")
            return

        print("\n=== Compilation Cache Statistics ===")
        total_artifacts = 0
        total_mb = 0.0
        total_stale = 0
        for dataset, s in stats.items():
            print(f"\n  Dataset: {dataset}")
            print(f"    Artifacts : {s['artifact_count']}")
            print(f"    Size      : {s['total_size_mb']} MB")
            print(f"    Stale     : {s['stale_count']}")
            print(f"    Manifest  : {'yes' if s['manifest_exists'] else 'missing'}")
            total_artifacts += s["artifact_count"]
            total_mb += s["total_size_mb"]
            total_stale += s["stale_count"]
        print(f"\n  TOTAL: {total_artifacts} artifacts, {total_mb:.3f} MB, {total_stale} stale")
        print()
        return

    if args.recompile:
        try:
            from graph.compilation_cache import CompilationCache
        except ImportError as e:
            print(f"[cache_admin] Cannot import CompilationCache: {e}")
            sys.exit(1)

        cc = CompilationCache(data_dir=Path(args.data_dir))
        cc.clean_dataset(args.recompile)
        print(f"[cache_admin] Compiled artifacts for '{args.recompile}' deleted. Next --rebuild will recompile all files.")
        return

    # ── LLM-cache subcommands ────────────────────────────────────────────────

    db_path = Path(args.db)
    if not db_path.exists():
        print(f"[cache_admin] Cache DB not found: {db_path}")
        sys.exit(0)

    try:
        from graph.llm_cache import LLMCache
    except ImportError as e:
        print(f"[cache_admin] Cannot import LLMCache: {e}")
        sys.exit(1)

    cache = LLMCache(db_path)

    if args.stats:
        s = cache.stats()
        print("\n=== LLM Cache Statistics ===")
        print(f"  Response entries : {s['response_entries']}")
        print(f"  Embedding entries: {s['embedding_entries']}")
        print(f"  Total hits (all-time): {s['response_total_hits']}")
        print(f"  DB size          : {s['size_mb']} MB")
        if s["by_call_type"]:
            print("\n  By call type:")
            for row in s["by_call_type"]:
                print(f"    {row['call_type']:20s}  entries={row['entries']:5d}  all-time-hits={row['total_hits']:5d}")
        print()

    elif args.clear:
        cache.clear()
        print("[cache_admin] All LLM cache entries wiped.")

    elif args.invalidate_model:
        n = cache.invalidate_model(args.invalidate_model)
        print(f"[cache_admin] Removed {n} entries for model '{args.invalidate_model}'.")

    elif args.invalidate_older_than is not None:
        n = cache.invalidate_older_than(args.invalidate_older_than)
        print(f"[cache_admin] Removed {n} entries older than {args.invalidate_older_than} days.")

    elif args.inspect:
        row = cache.inspect(args.inspect)
        if row is None:
            print(f"[cache_admin] Key not found: {args.inspect}")
        else:
            print(f"\n=== Cache Entry: {args.inspect} ===")
            print(f"  model       : {row['model']}")
            print(f"  call_type   : {row['call_type']}")
            print(f"  created_at  : {row['created_at']}")
            print(f"  hit_count   : {row['hit_count']}")
            print(f"  last_accessed: {row['last_accessed']}")
            print(f"\n--- Prompt preview (first 200 chars) ---")
            print(row["prompt_preview"])
            print(f"\n--- Response (full) ---")
            print(row["response_text"])
            if row["response_metadata"]:
                print(f"\n--- Metadata ---")
                print(json.dumps(json.loads(row["response_metadata"]), indent=2))
            print()

    else:
        parser.print_help()

    cache.close()


if __name__ == "__main__":
    main()
