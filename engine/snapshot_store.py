#!/usr/bin/env python3
"""Crash-safe staged-directory + SHA-256 manifest snapshot/rollback store for MR-Mem + MR.

Guarantees:
  - Staged copy into `.staging_<name>_<uuid>` + SHA-256 `manifest.json` covering
    `world_state.json`, `mr_state.json`, and every `minds/**/*.sqlite` file.
  - Directory swap preserves prior snapshot if any OS/IO failure occurs mid-copy.
  - Rollback verifies `manifest.json` BEFORE touching live files and retains a
    `.pre_rollback_<uuid>` backup until restore succeeds.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Callable


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def build_snapshot_manifest(root: Path) -> dict[str, Any]:
    files: dict[str, str] = {}
    for rel in ("world_state.json", "mr_state.json"):
        p = root / rel
        if p.exists():
            files[rel] = sha256_file(p)
    minds_dir = root / "minds"
    if minds_dir.exists():
        for fp in sorted(minds_dir.rglob("*.sqlite")):
            rel = fp.relative_to(root).as_posix()
            files[rel] = sha256_file(fp)
    return {"schema": "greystone_snapshot_manifest_v03", "files": files}


def verify_snapshot_manifest(root: Path) -> tuple[bool, str]:
    mf = root / "manifest.json"
    if not mf.exists():
        return ((root / "world_state.json").exists() and (root / "minds").exists(), "legacy_no_manifest")
    try:
        data = json.loads(mf.read_text(encoding="utf-8"))
        files = data.get("files") or {}
        for rel, expected in files.items():
            fp = root / rel
            if not fp.exists():
                return False, f"missing:{rel}"
            actual = sha256_file(fp)
            if actual != expected:
                return False, f"checksum_mismatch:{rel}"
        return True, "ok"
    except Exception as exc:
        return False, f"manifest_error:{exc}"


class AtomicSnapshotStore:
    """Reusable staged-manifest snapshot/rollback manager for MR-Mem + MR state."""

    def __init__(self, run_dir: Path) -> None:
        self.run_dir = run_dir.resolve()

    def list_snapshots(self) -> list[str]:
        snap_root = self.run_dir / "snapshots"
        if not snap_root.exists():
            return []
        return sorted(
            p.name
            for p in snap_root.iterdir()
            if p.is_dir() and not p.name.startswith(".")
        )

    def create_snapshot(
        self,
        name: str,
        *,
        flush_fn: Callable[[], None],
        close_pool_fn: Callable[[], None],
        open_pool_fn: Callable[[], None],
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        safe = "".join(ch for ch in (name or "snap_1") if ch.isalnum() or ch in ("_", "-")) or "snap_1"
        snap_root = self.run_dir / "snapshots"
        snap_root.mkdir(parents=True, exist_ok=True)
        sdir = snap_root / safe
        staging = snap_root / f".staging_{safe}_{uuid.uuid4().hex[:8]}"
        old_backup = snap_root / f".old_{safe}_{uuid.uuid4().hex[:8]}"
        staging.mkdir(parents=True, exist_ok=True)

        flush_fn()
        close_pool_fn()
        try:
            shutil.copy2(self.run_dir / "world_state.json", staging / "world_state.json")
            if (self.run_dir / "mr_state.json").exists():
                shutil.copy2(self.run_dir / "mr_state.json", staging / "mr_state.json")
            shutil.copytree(self.run_dir / "minds", staging / "minds")
            manifest = build_snapshot_manifest(staging)
            (staging / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            if sdir.exists():
                sdir.rename(old_backup)
            staging.rename(sdir)
            if old_backup.exists():
                shutil.rmtree(old_backup, ignore_errors=True)
        except Exception:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            if old_backup.exists() and not sdir.exists():
                old_backup.rename(sdir)
            raise
        finally:
            open_pool_fn()

        return {
            "snapshot": safe,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "manifest_file_count": len(manifest["files"]),
        }

    def restore_snapshot(
        self,
        name: str,
        *,
        on_before_swap: Callable[[], None],
        close_pool_fn: Callable[[], None],
        reload_state_fn: Callable[[], None],
        open_pool_fn: Callable[[], None],
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        sdir = self.run_dir / "snapshots" / name
        if not sdir.exists():
            return {"ok": False, "reason": "not_found"}
        ok_mf, mf_reason = verify_snapshot_manifest(sdir)
        if not ok_mf:
            return {"ok": False, "reason": f"manifest_invalid:{mf_reason}"}

        on_before_swap()
        close_pool_fn()
        backup_dir = self.run_dir / f".pre_rollback_{uuid.uuid4().hex[:8]}"
        backup_dir.mkdir(parents=True, exist_ok=True)
        try:
            if (self.run_dir / "world_state.json").exists():
                shutil.copy2(self.run_dir / "world_state.json", backup_dir / "world_state.json")
            if (self.run_dir / "mr_state.json").exists():
                shutil.copy2(self.run_dir / "mr_state.json", backup_dir / "mr_state.json")
            if (self.run_dir / "minds").exists():
                (self.run_dir / "minds").rename(backup_dir / "minds")

            shutil.copy2(sdir / "world_state.json", self.run_dir / "world_state.json")
            if (sdir / "mr_state.json").exists():
                shutil.copy2(sdir / "mr_state.json", self.run_dir / "mr_state.json")
            elif (self.run_dir / "mr_state.json").exists():
                (self.run_dir / "mr_state.json").unlink()
            shutil.copytree(sdir / "minds", self.run_dir / "minds")

            reload_state_fn()
            shutil.rmtree(backup_dir, ignore_errors=True)
        except Exception:
            if (backup_dir / "world_state.json").exists():
                shutil.copy2(backup_dir / "world_state.json", self.run_dir / "world_state.json")
            if (backup_dir / "mr_state.json").exists():
                shutil.copy2(backup_dir / "mr_state.json", self.run_dir / "mr_state.json")
            if (backup_dir / "minds").exists():
                if (self.run_dir / "minds").exists():
                    shutil.rmtree(self.run_dir / "minds", ignore_errors=True)
                (backup_dir / "minds").rename(self.run_dir / "minds")
            raise
        finally:
            open_pool_fn()

        return {
            "ok": True,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        }
