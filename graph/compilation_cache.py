"""
Compilation cache for Knowledge Compiler v7.2.5.

Treats ingestion like compilation: each source file (atomic .md, prose .md,
.pdf, .json batch) compiles to an intermediate .kir.json artifact that stores
the deterministic IRBatch for that file.  The link step reads all .kir.json
artifacts and produces SQLite + Qdrant without re-running LLM extraction.

Directory layout:
    data/compiled/{dataset_name}/
        {slug}.kir.json          — one per source file
        _manifest.json           — {source_path: {hash, kir_version, ...}}

Staleness rules:
  - File hash changed  → always stale (file was edited)
  - compilation_version changed + artifact is non-deterministic → stale
    (prompt or schema changed; LLM needs to re-extract)
  - Deterministic artifacts (atomic .md) are immune to compilation_version
    changes; they don't go through LLM extraction.

compilation_version = SHA-256 of extraction-side inputs only:
  - domain_prompts.json minus the `reasoning` subtree (query-time only)
  - ir/schema.py
The `reasoning` block (synthesis_instructions) is excluded because it
never affects .kir.json artifacts; editing it must not invalidate
compiled artifacts (v7.10).
"""
import hashlib
import json
import logging
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("CompilationCache")

_REPO_ROOT = Path(__file__).resolve().parent.parent
_KIR_VERSION = "7.2.5"


def _compute_compilation_version() -> str:
    """SHA-256 of extraction-side inputs only.

    Hashes domain_prompts.json with the `reasoning` subtree removed, plus
    ir/schema.py. Synthesis-prompt edits (`reasoning.synthesis_instructions`)
    therefore do NOT invalidate compiled .kir.json artifacts.
    """
    h = hashlib.sha256()
    prompts_path = _REPO_ROOT / "domain_prompts.json"
    if prompts_path.exists():
        try:
            prompts = json.loads(prompts_path.read_text(encoding="utf-8"))
            extraction_relevant = {k: v for k, v in prompts.items() if k != "reasoning"}
            h.update(json.dumps(extraction_relevant, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        except Exception:
            # Fall back to raw bytes if the file isn't valid JSON.
            h.update(prompts_path.read_bytes())
    schema_path = _REPO_ROOT / "ir" / "schema.py"
    if schema_path.exists():
        h.update(schema_path.read_bytes())
    return h.hexdigest()


def _file_hash(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(4096), b""):
            h.update(chunk)
    return h.hexdigest()

def _kir_stem(source_path: Path, dataset_path: Optional[Path]) -> str:
    """Derives a safe filename from the source path relative to the dataset root."""
    if dataset_path is not None:
        try:
            rel = source_path.resolve().relative_to(dataset_path.resolve())
            return str(rel).replace(os.sep, "__") + ".kir.json"
        except ValueError:
            pass
    return source_path.name + ".kir.json"


def _manifest_key(source_path: Path, dataset_path: Optional[Path]) -> str:
    """Stable manifest dict key: resolved-relative path, portable across cwds."""
    if dataset_path is not None:
        try:
            return str(source_path.resolve().relative_to(dataset_path.resolve()))
        except ValueError:
            pass
    return str(source_path)

class CompilationCache:
    """Manages .kir.json artifacts and their manifest for a data directory."""

    def __init__(self, data_dir: Path = _REPO_ROOT / "data") -> None:
        self._data_dir = data_dir
        self._compilation_version: Optional[str] = None

    # ── Compilation version ───────────────────────────────────────────────────

    @property
    def compilation_version(self) -> str:
        if self._compilation_version is None:
            self._compilation_version = _compute_compilation_version()
        return self._compilation_version

    # ── Path helpers ──────────────────────────────────────────────────────────

    def artifact_dir(self, dataset_name: str) -> Path:
        return self._data_dir / "compiled" / dataset_name

    def _manifest_path(self, dataset_name: str) -> Path:
        return self.artifact_dir(dataset_name) / "_manifest.json"

    # ── Manifest I/O ──────────────────────────────────────────────────────────

    def _load_manifest(self, dataset_name: str) -> Dict[str, Any]:
        mp = self._manifest_path(dataset_name)
        if not mp.exists():
            return {"compilation_version": "", "files": {}}
        try:
            return json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            return {"compilation_version": "", "files": {}}

    def _save_manifest(self, dataset_name: str, manifest: Dict[str, Any]) -> None:
        mp = self._manifest_path(dataset_name)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # ── Staleness check ───────────────────────────────────────────────────────

    def _is_stale(
        self,
        entry: Dict[str, Any],
        current_hash: str,
        is_deterministic: bool,
    ) -> bool:
        if entry.get("hash") != current_hash:
            return True
        if not is_deterministic:
            if entry.get("compilation_version") != self.compilation_version:
                return True
        return False

    # ── Public read API ───────────────────────────────────────────────────────

    def get_artifact(
        self,
        source_path: Path,
        dataset_name: str,
        dataset_path: Optional[Path] = None,
    ) -> Optional["IRBatch"]:  # noqa: F821
        """Returns the cached IRBatch if fresh, None if stale or missing."""
        from ir.schema import IRBatch

        manifest = self._load_manifest(dataset_name)
        files = manifest.get("files", {})
        entry = files.get(_manifest_key(source_path, dataset_path))
        if not entry:
            # Legacy fallback: pre-v7.6.2 manifests keyed by raw str(source_path).
            entry = files.get(str(source_path))
            if entry:
                logger.info(
                    "Migrating legacy manifest key for '%s' to resolved-relative form.",
                    source_path.name,
                )
        if not entry:
            return None

        try:
            current_hash = _file_hash(source_path)
        except OSError:
            return None

        is_det = entry.get("is_deterministic", False)
        if self._is_stale(entry, current_hash, is_det):
            return None

        kir_path = self.artifact_dir(dataset_name) / entry["kir_path"]
        if not kir_path.exists():
            return None

        try:
            raw = json.loads(kir_path.read_text(encoding="utf-8"))
            return IRBatch.from_json(raw["batch"])
        except Exception as exc:
            logger.warning("Cannot load artifact %s: %s", kir_path.name, exc)
            return None

    def load_artifact_with_meta(
        self,
        source_path: Path,
        dataset_name: str,
        dataset_path: Optional[Path] = None,
    ) -> Optional[Tuple["IRBatch", Dict[str, Any]]]:  # noqa: F821
        """Loads a .kir.json without freshness check; returns (IRBatch, meta) or None."""
        from ir.schema import IRBatch

        manifest = self._load_manifest(dataset_name)
        files = manifest.get("files", {})
        entry = files.get(_manifest_key(source_path, dataset_path))
        if not entry:
            entry = files.get(str(source_path))  # legacy key fallback
        if not entry:
            return None

        kir_path = self.artifact_dir(dataset_name) / entry["kir_path"]
        if not kir_path.exists():
            return None

        try:
            raw = json.loads(kir_path.read_text(encoding="utf-8"))
            batch = IRBatch.from_json(raw["batch"])
            meta = {
                "source_type": raw.get("source_type", "secondary"),
                "is_deterministic": raw.get("is_deterministic", False),
                "ingestion_source": raw.get("ingestion_source", "dataset"),
                "compiled_at": raw.get("compiled_at", ""),
            }
            return batch, meta
        except Exception as exc:
            logger.warning("Cannot load artifact %s: %s", kir_path.name, exc)
            return None

    # ── Public write API ──────────────────────────────────────────────────────

    def write_artifact(
        self,
        source_path: Path,
        dataset_name: str,
        batch: "IRBatch",  # noqa: F821
        file_hash: str,
        is_deterministic: bool,
        source_type: str,
        ingestion_source: str,
        dataset_path: Optional[Path] = None,
    ) -> None:
        """Writes a .kir.json file and updates the manifest entry."""
        artifact_dir = self.artifact_dir(dataset_name)
        artifact_dir.mkdir(parents=True, exist_ok=True)

        stem = _kir_stem(source_path, dataset_path)
        kir_path = artifact_dir / stem

        now = datetime.now(timezone.utc).isoformat()
        key = _manifest_key(source_path, dataset_path)
        payload: Dict[str, Any] = {
            "kir_version": _KIR_VERSION,
            "compiled_at": now,
            "source_path": key,
            "source_hash": file_hash,
            "is_deterministic": is_deterministic,
            "source_type": source_type,
            "ingestion_source": ingestion_source,
            "batch": batch.to_json(),
        }
        kir_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        manifest = self._load_manifest(dataset_name)
        manifest["compilation_version"] = self.compilation_version
        files = manifest.setdefault("files", {})
        # Drop any legacy key for the same source so the migration completes on save.
        files.pop(str(source_path), None)
        files[key] = {
            "hash": file_hash,
            "kir_path": stem,
            "compiled_at": now,
            "is_deterministic": is_deterministic,
            "compilation_version": self.compilation_version if not is_deterministic else None,
        }
        self._save_manifest(dataset_name, manifest)

    # ── Maintenance ───────────────────────────────────────────────────────────

    def list_stale_artifacts(
        self,
        dataset_name: str,
        live_source_paths: List[Path],
        dataset_path: Optional[Path] = None,
    ) -> List[Path]:
        """Returns source paths that need recompilation."""
        manifest = self._load_manifest(dataset_name)
        files = manifest.get("files", {})
        stale: List[Path] = []
        for p in live_source_paths:
            entry = files.get(_manifest_key(p, dataset_path)) or files.get(str(p))
            if not entry:
                stale.append(p)
                continue
            try:
                current_hash = _file_hash(p)
            except OSError:
                stale.append(p)
                continue
            is_det = entry.get("is_deterministic", False)
            if self._is_stale(entry, current_hash, is_det):
                stale.append(p)
        return stale

    def prune_orphaned_artifacts(
        self,
        dataset_name: str,
        live_source_paths: List[Path],
        dataset_path: Optional[Path] = None,
    ) -> int:
        """Removes .kir.json files for source files that no longer exist.

        Returns the count of pruned artifacts.
        """
        live_keys = {_manifest_key(p, dataset_path) for p in live_source_paths}
        live_keys.update(str(p) for p in live_source_paths)  # tolerate legacy keys
        manifest = self._load_manifest(dataset_name)
        files = manifest.get("files", {})
        artifact_dir = self.artifact_dir(dataset_name)
        to_remove = [k for k in files if k not in live_keys]
        for k in to_remove:
            kir_stem = files[k].get("kir_path")
            if kir_stem:
                kir_path = artifact_dir / kir_stem
                if kir_path.exists():
                    kir_path.unlink()
            del files[k]
        if to_remove:
            manifest["files"] = files
            self._save_manifest(dataset_name, manifest)
        return len(to_remove)

    def clean_dataset(self, dataset_name: str) -> None:
        """Deletes all compiled artifacts for a dataset (forces full recompile)."""
        d = self.artifact_dir(dataset_name)
        if d.exists():
            shutil.rmtree(d)
        logger.info("Cleaned compiled artifacts for dataset '%s'.", dataset_name)

    # ── Term-level cache (v7.13: incremental glossary recompilation) ──────────
    #
    # The whole-file cache invalidates on any byte change, forcing the LLM to
    # re-extract every term in a glossary even when only one line was added.
    # The term cache records {term_label: (term_hash, IRBatch)} per glossary
    # file so a single-line edit only re-extracts the one changed term.
    #
    # Schema at data/compiled/{dataset}/{glossary_stem}.terms.json:
    #   {kir_version, compiled_at, source_path, source_type,
    #    ingestion_source, terms: {label: {hash, batch}}}
    #
    # The whole-file artifact at {glossary_stem}.kir.json is still written so
    # the link phase consumes a single combined IRBatch (existing path).

    def _term_cache_path(self, source_path: Path, dataset_name: str,
                         dataset_path: Optional[Path]) -> Path:
        """Returns the per-glossary term-cache JSON path."""
        stem = _kir_stem(source_path, dataset_path).removesuffix(".kir.json")
        return self.artifact_dir(dataset_name) / f"{stem}.terms.json"

    def load_term_cache(
        self,
        source_path: Path,
        dataset_name: str,
        dataset_path: Optional[Path] = None,
    ) -> Optional[Dict[str, Any]]:
        """Returns the per-term cache dict for a glossary, or None if absent.

        The returned dict has shape {term_label: {"hash": str, "batch": dict}}
        where batch is the JSON-serialized IRBatch for that single term.
        """
        tp = self._term_cache_path(source_path, dataset_name, dataset_path)
        if not tp.exists():
            return None
        try:
            raw = json.loads(tp.read_text(encoding="utf-8"))
            return raw.get("terms") or {}
        except Exception as exc:
            logger.warning("Cannot load term cache %s: %s", tp.name, exc)
            return None

    def write_term_cache(
        self,
        source_path: Path,
        dataset_name: str,
        terms: Dict[str, Dict[str, Any]],
        source_type: str = "secondary",
        ingestion_source: str = "glossary",
        dataset_path: Optional[Path] = None,
    ) -> None:
        """Persists the per-term cache for a glossary file.

        `terms` maps {term_label: {"hash": str, "batch": dict}} where batch
        is the JSON form of an IRBatch produced from that single term.
        """
        tp = self._term_cache_path(source_path, dataset_name, dataset_path)
        tp.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "kir_version": _KIR_VERSION,
            "compiled_at": datetime.now(timezone.utc).isoformat(),
            "source_path": _manifest_key(source_path, dataset_path),
            "source_type": source_type,
            "ingestion_source": ingestion_source,
            "terms": terms,
        }
        tp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # ── Statistics ────────────────────────────────────────────────────────────

    def compilation_stats(self) -> Dict[str, Any]:
        """Returns per-dataset artifact counts, sizes, and stale counts."""
        compiled_root = self._data_dir / "compiled"
        if not compiled_root.exists():
            return {}
        result: Dict[str, Any] = {}
        for dataset_dir in sorted(compiled_root.iterdir()):
            if not dataset_dir.is_dir():
                continue
            kir_files = list(dataset_dir.glob("*.kir.json"))
            total_bytes = sum(f.stat().st_size for f in kir_files)
            manifest_path = dataset_dir / "_manifest.json"
            stale = 0
            if manifest_path.exists():
                try:
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                    for src_str, entry in manifest.get("files", {}).items():
                        p = Path(src_str)
                        if not p.exists():
                            stale += 1
                            continue
                        try:
                            h = _file_hash(p)
                        except OSError:
                            stale += 1
                            continue
                        is_det = entry.get("is_deterministic", False)
                        if self._is_stale(entry, h, is_det):
                            stale += 1
                except Exception:
                    pass
            result[dataset_dir.name] = {
                "artifact_count": len(kir_files),
                "total_size_mb": round(total_bytes / 1024 / 1024, 3),
                "stale_count": stale,
                "manifest_exists": manifest_path.exists(),
            }
        return result
