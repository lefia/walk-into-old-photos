"""Config loading: configs/default.yaml deep-merged with an optional per-photo config.yaml."""
from __future__ import annotations

import copy
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "configs" / "default.yaml"


def deep_merge(base: dict, override: dict) -> dict:
    """Return a new dict: override's values win; nested dicts are merged key by key."""
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def load_config(photo_config: Path | None = None, default: Path = DEFAULT_CONFIG) -> dict:
    cfg = yaml.safe_load(Path(default).read_text(encoding="utf-8")) or {}
    if photo_config is not None and Path(photo_config).exists():
        cfg = deep_merge(cfg, yaml.safe_load(Path(photo_config).read_text(encoding="utf-8")) or {})
    return cfg
