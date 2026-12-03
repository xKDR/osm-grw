"""Configuration loading and path helpers."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import yaml


def repo_root() -> Path:
    """Return the repository root, allowing an explicit override for deployments."""
    override = os.environ.get("OSM_GRW_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


def _deep_merge(base: dict, override: dict) -> dict:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def load_config(path: str | Path | None = None, overrides: dict | None = None) -> dict:
    root = repo_root()
    defaults_path = root / "config" / "defaults.yml"
    with defaults_path.open("r", encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle) or {}

    if path:
        with Path(path).expanduser().open("r", encoding="utf-8") as handle:
            _deep_merge(cfg, yaml.safe_load(handle) or {})

    if overrides:
        _deep_merge(cfg, overrides)

    cfg["_root"] = str(root)
    digest = hashlib.sha256(
        json.dumps(cfg, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:12]
    cfg["_hash"] = digest
    return cfg


def get(cfg: dict, dotted: str, default=None):
    """Read a nested value with a dotted key, e.g. get(cfg, 'planet.request_timeout')."""
    node = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def root_path(cfg: dict, dotted: str) -> Path:
    """Resolve a configured relative path against the repository root."""
    value = get(cfg, dotted)
    if value is None:
        raise KeyError(f"Missing configured path: {dotted}")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path(cfg["_root"]) / path
    return path


def run_dir(cfg: dict, quarter: str) -> Path:
    return root_path(cfg, "paths.runs_dir") / quarter
