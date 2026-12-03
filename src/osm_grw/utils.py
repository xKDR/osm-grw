"""Shared helpers: logging, run state, checksums and shell execution."""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path


def get_logger(name: str = "osm-grw", level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
        )
        logger.addHandler(handler)
        logger.setLevel(level)
        logger.propagate = False
    return logger


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    tmp.replace(path)


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def disk_free_gb(path: Path) -> float:
    usage = shutil.disk_usage(path)
    return usage.free / (1024**3)


def human_gb(value: float) -> str:
    return f"{value:.1f} GB"


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def which_required(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise RuntimeError(
            f"Required executable '{name}' was not found on PATH. "
            "Install it (osmium-tool) or activate the project environment."
        )
    return found


def run_cmd(cmd: list[str], cwd: Path | None = None, log: logging.Logger | None = None) -> None:
    log = log or get_logger()
    log.info("Running: %s", " ".join(str(part) for part in cmd))
    result = subprocess.run(
        [str(part) for part in cmd],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(str(p) for p in cmd)}\n"
            f"{result.stderr.strip()}"
        )
    if result.stdout.strip() and log.isEnabledFor(logging.DEBUG):
        log.debug(result.stdout.strip())


class RunState:
    """A small JSON ledger so a failed 16-hour run can resume where it stopped."""

    def __init__(self, run_dir: Path):
        self.run_dir = run_dir
        self.path = run_dir / "state.json"
        self.data = read_json(self.path)
        self.data.setdefault("quarter", run_dir.name)
        self.data.setdefault("stages", {})
        self.data.setdefault("started_at", time.strftime("%Y-%m-%dT%H:%M:%S%z"))
        self.save()

    def save(self) -> None:
        write_json(self.path, self.data)

    def is_done(self, stage: str) -> bool:
        entry = self.data["stages"].get(stage, {})
        return entry.get("status") == "done"

    def mark(self, stage: str, status: str = "done", **meta) -> None:
        entry = self.data["stages"].setdefault(stage, {})
        entry["status"] = status
        entry["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        entry.update(meta)
        self.save()

    def stage(self, stage: str) -> dict:
        return self.data["stages"].get(stage, {})

    def summary(self) -> dict:
        return self.data
