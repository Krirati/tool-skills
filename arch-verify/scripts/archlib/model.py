"""Turn (adapter + folder layout + spec) into a language-neutral rule model."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .presets import PRESETS


def build_model(adapter, module_root: Path, spec: dict) -> dict:
    style = spec.get("style", "hexagonal")
    if style not in PRESETS:
        return {"errors": [f"unknown style '{style}' (known: {', '.join(PRESETS)})"]}
    preset = PRESETS[style]
    warnings: list[str] = []
    errors: list[str] = []

    user_layers: dict = spec.get("layers") or {}
    names = list(preset["layers"]) + [n for n in user_layers if n not in preset["layers"]]

    layers: dict[str, list[str]] = {}
    skipped: dict[str, str] = {}
    explicit: set[str] = set()
    for name in names:
        if name in user_layers:
            explicit.add(name)
            wanted = list(user_layers[name] or [])
            ok = [p for p in wanted if adapter.pattern_matches(module_root, p)]
            for p in wanted:
                if p not in ok:
                    warnings.append(f"layer '{name}': pattern '{p}' matches no source files, ignored")
            pats = ok
        else:
            pats = adapter.detect_layer(module_root, name)
        if pats:
            layers[name] = pats
        else:
            skipped[name] = "no matching folder" if name not in user_layers else "explicit patterns matched nothing"

    # A generic `adapters` folder overlaps with adapters_in/out; the specific split wins.
    if "adapters" not in explicit and ("adapters_in" in layers or "adapters_out" in layers):
        if layers.pop("adapters", None):
            skipped["adapters"] = "superseded by adapters_in/adapters_out"

    for req in spec.get("required_layers") or []:
        if req not in layers:
            errors.append(f"required layer '{req}' not found (set layers.{req} in the spec)")
    if "domain" not in layers:
        warnings.append("no domain layer detected: layout may not be hexagonal; define `layers:` in the spec")
    if len(layers) < 2:
        warnings.append("fewer than 2 layers detected, no layer-dependency rules can be generated")

    allowed = dict(preset["allowed"])
    for layer, extra in (spec.get("allow") or {}).items():
        base = allowed.get(layer)
        allowed[layer] = None if base is None and layer in allowed else sorted(set((base or []) + list(extra or [])))

    rules = []
    for layer, patterns in layers.items():
        allow = allowed.get(layer, None)   # custom layers: unrestricted unless `allow:` says otherwise
        if allow is None:
            continue
        for other, other_patterns in layers.items():
            # custom layers (not in the preset) are shared kernels: anyone may use them
            if other == layer or other in allow or other not in preset["layers"]:
                continue
            rules.append({
                "id": f"{layer}__must_not_depend_on__{other}", "kind": "layer",
                "from_layer": layer, "to_layer": other, "from": patterns, "to": other_patterns,
            })

    for i, r in enumerate(spec.get("extra_rules") or []):
        rid = r.get("id") or f"extra_{i + 1}"
        frm = [p for p in r.get("from", []) if adapter.pattern_matches(module_root, p)]
        to = list(r.get("must_not_depend_on", []))
        if not frm or not to:
            warnings.append(f"extra rule '{rid}' skipped: 'from' matches nothing or 'must_not_depend_on' is empty")
            continue
        rules.append({"id": rid, "kind": "extra", "from_layer": rid, "to_layer": "custom", "from": frm, "to": to})

    if "no_cycles" in spec:
        cycles = [p for p in (spec["no_cycles"] or []) if adapter.pattern_matches(module_root, p)]
    else:
        cycles = adapter.default_no_cycles(module_root)

    fi = dict(adapter.forbidden_imports_default)
    fi.update(spec.get("forbidden_imports") or {})
    forbidden = {l: list(v) for l, v in fi.items() if l in layers and v}

    model = {
        "style": style, "language": adapter.language, "layers": layers, "skipped_layers": skipped,
        "rules": rules, "no_cycles": cycles, "forbidden_imports": forbidden,
        "warnings": warnings, "errors": errors,
    }
    model["hash"] = hashlib.sha256(
        json.dumps({k: model[k] for k in ("style", "layers", "rules", "no_cycles")}, sort_keys=True).encode()
    ).hexdigest()[:12]
    return model
