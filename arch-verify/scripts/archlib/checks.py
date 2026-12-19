"""Language-neutral extra checks that ArchUnit libraries do not cover (external imports)."""
from __future__ import annotations

from pathlib import Path


def forbidden_imports(adapter, root: Path, model: dict) -> dict:
    sep = getattr(adapter, "import_sep", "/")
    violations, scanned = [], set()
    for layer, banned in model["forbidden_imports"].items():
        for pattern in model["layers"].get(layer, []):
            for f in adapter.source_files(root, pattern):
                if f in scanned:
                    continue
                scanned.add(f)
                try:
                    text = f.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for spec in adapter.import_specs(text):
                    for b in banned:
                        if spec == b or spec.startswith(b + sep):
                            violations.append({
                                "test": f"forbidden_imports/{layer}",
                                "detail": f"{f.relative_to(root).as_posix()} imports '{spec}' (layer '{layer}' must not use '{b}')",
                            })
    return {"status": "fail" if violations else "pass", "tests_total": len(scanned), "failures": violations, "output": ""}
