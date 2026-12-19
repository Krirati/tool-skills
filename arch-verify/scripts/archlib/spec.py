"""Load the optional architecture spec (YAML or JSON) and merge overrides."""
from __future__ import annotations

import copy
import json
from pathlib import Path

SPEC_NAMES = ["arch-spec.yaml", "arch-spec.yml", "arch-spec.json"]


def _read(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return json.loads(text)
    try:
        import yaml  # type: ignore
    except ImportError as e:  # pragma: no cover
        raise SystemExit(
            f"{path} is YAML but PyYAML is not installed. Run `pip install pyyaml` "
            f"or convert the spec to arch-spec.json."
        ) from e
    return yaml.safe_load(text) or {}


def find_spec(repo: Path, workspace: Path) -> Path | None:
    for base in (repo / ".archunit", workspace / ".archunit"):
        for n in SPEC_NAMES:
            p = base / n
            if p.is_file():
                return p
    return None


def deep_merge(a: dict, b: dict) -> dict:
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_spec(repo: Path, workspace: Path) -> tuple[dict, str | None]:
    p = find_spec(repo, workspace)
    if not p:
        return {}, None
    return _read(p), str(p)


def spec_for_module(spec: dict, module_rel: str) -> dict:
    base = {k: v for k, v in spec.items() if k != "modules"}
    override = (spec.get("modules") or {}).get(module_rel)
    return deep_merge(base, override) if override else base
