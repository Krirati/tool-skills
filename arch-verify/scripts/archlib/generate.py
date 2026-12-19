"""Plan and write generated architecture tests for every repo/module in a workspace."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .adapters import get_adapter
from .adapters.base import GENERATED_MARKER
from .discover import find_repos
from .model import build_model
from .spec import load_spec, spec_for_module


def plan(workspace: str, only_repos: list[str] | None = None) -> list[dict]:
    """One entry per (repo, language, module). Nothing is written."""
    ws = Path(workspace).resolve()
    entries: list[dict] = []
    for repo in find_repos(ws):
        if only_repos and repo["name"] not in only_repos:
            continue
        rpath = Path(repo["path"])
        spec, spec_src = load_spec(rpath, ws)
        if not repo["languages"]:
            entries.append({"repo": repo["name"], "language": None, "module": ".", "status": "skipped",
                            "note": "no known language marker (go.mod, pom.xml, tsconfig.json, ...)"})
        for lang in repo["languages"]:
            adapter = get_adapter(lang["language"])
            for module in lang["modules"]:
                base = {"repo": repo["name"], "repo_path": str(rpath), "language": lang["language"],
                        "module": module, "spec_source": spec_src}
                if adapter is None:
                    entries.append({**base, "status": "skipped",
                                    "note": f"no adapter for '{lang['language']}' yet (see references/language-support.md)"})
                    continue
                mroot = rpath if module == "." else rpath / module
                model = build_model(adapter, mroot, spec_for_module(spec, module))
                if model.get("errors"):
                    entries.append({**base, "status": "error", "note": "; ".join(model["errors"]), "model": model})
                    continue
                try:
                    files = adapter.render(mroot, model)
                except ValueError as e:
                    entries.append({**base, "status": "error", "note": str(e), "model": model})
                    continue
                entries.append({**base, "status": "planned", "adapter": adapter, "module_root": mroot,
                                "model": model, "files": files})
    return entries


def _existing_hash(path: Path) -> str | None:
    try:
        m = re.search(r"hash: (\w+)", path.read_text(encoding="utf-8")[:400])
        return m.group(1) if m else None
    except OSError:
        return None


def file_state(entry: dict) -> list[dict]:
    out = []
    for rel, content in entry["files"].items():
        p = entry["module_root"] / rel
        if not p.exists():
            state = "missing"
        elif GENERATED_MARKER not in p.read_text(encoding="utf-8", errors="ignore")[:400]:
            state = "handwritten"       # never overwrite without --force
        elif _existing_hash(p) == entry["model"]["hash"]:
            state = "current"
        else:
            state = "stale"
        out.append({"path": p, "rel": rel, "state": state, "content": content})
    return out


def write(entries: list[dict], force: bool = False, dry_run: bool = False, only_missing: bool = False) -> None:
    """Write files for planned entries; annotates each entry with `written`/`kept` lists."""
    for e in entries:
        if e["status"] != "planned":
            continue
        e["written"], e["kept"] = [], []
        for f in file_state(e):
            skip = (f["state"] == "handwritten" and not force) or (f["state"] == "current") or \
                   (only_missing and f["state"] != "missing")
            if skip:
                e["kept"].append({"file": f["rel"], "state": f["state"]})
                continue
            if not dry_run:
                f["path"].parent.mkdir(parents=True, exist_ok=True)
                f["path"].write_text(f["content"], encoding="utf-8")
            e["written"].append(f["rel"])
    if dry_run:
        return
    by_repo: dict[str, list[dict]] = {}
    for e in entries:
        if e["status"] == "planned":
            by_repo.setdefault(e["repo_path"], []).append(e)
    for rpath, es in by_repo.items():
        manifest = {
            "spec_source": es[0]["spec_source"],
            "modules": [{
                "language": e["language"], "module": e["module"], "hash": e["model"]["hash"],
                "layers": e["model"]["layers"], "skipped_layers": e["model"]["skipped_layers"],
                "rule_count": len(e["model"]["rules"]), "no_cycles": e["model"]["no_cycles"],
                "forbidden_imports": e["model"]["forbidden_imports"], "warnings": e["model"]["warnings"],
                "files": list(e["files"]),
            } for e in es],
        }
        d = Path(rpath) / ".archunit"
        d.mkdir(exist_ok=True)
        (d / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def public(entry: dict) -> dict:
    """JSON-serialisable view of an entry."""
    m = entry.get("model") or {}
    return {
        "repo": entry["repo"], "language": entry.get("language"), "module": entry.get("module"),
        "status": entry["status"], "note": entry.get("note"),
        "adapter_status": entry["adapter"].status if "adapter" in entry else None,
        "layers": m.get("layers"), "skipped_layers": m.get("skipped_layers"),
        "rules": len(m.get("rules", [])) if m else None, "no_cycles": m.get("no_cycles"),
        "forbidden_imports": m.get("forbidden_imports"), "warnings": m.get("warnings"),
        "written": entry.get("written"), "kept": entry.get("kept"),
    }
