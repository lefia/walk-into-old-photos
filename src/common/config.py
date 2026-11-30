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


def _read_mapping(path: Path) -> dict:
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        raise ValueError(f"{path.name} is not valid UTF-8 YAML ({e})") from e
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} must be a YAML mapping (key: value), got {type(data).__name__}")
    return data


def load_config(photo_config: Path | None = None, default: Path = DEFAULT_CONFIG) -> dict:
    """Raises ValueError if a file is not valid YAML or not a mapping."""
    cfg = _read_mapping(Path(default))
    if photo_config is not None and Path(photo_config).exists():
        cfg = deep_merge(cfg, _read_mapping(Path(photo_config)))
    return cfg
