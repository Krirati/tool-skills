#!/usr/bin/env python3
"""Generate architecture tests (ArchUnit family) for every repo in a workspace.

Usage: generate_tests.py WORKSPACE [--repo NAME ...] [--dry-run] [--force] [--json]

Layers come from .archunit/arch-spec.yaml when present, otherwise they are auto-detected from the
folder layout using the built-in hexagonal preset. Files carrying the generated-code header are
refreshed; hand-written files are never overwritten unless --force.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archlib import generate  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("workspace")
    ap.add_argument("--repo", action="append", help="limit to this repo name (repeatable)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="overwrite hand-written files at the generated paths")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    entries = generate.plan(a.workspace, a.repo)
    generate.write(entries, force=a.force, dry_run=a.dry_run)
    pub = [generate.public(e) for e in entries]
    if a.json:
        print(json.dumps(pub, indent=2))
    else:
        for e in pub:
            head = f"[{e['status'].upper()}] {e['repo']} / {e['language']} / {e['module']}"
            print(head + (f"  ({e['adapter_status']} adapter)" if e["adapter_status"] == "experimental" else ""))
            if e["note"]:
                print(f"    {e['note']}")
            if e["layers"] is not None:
                for name, pats in e["layers"].items():
                    print(f"    layer {name:<13} {', '.join(pats)}")
                for name, why in (e["skipped_layers"] or {}).items():
                    print(f"    layer {name:<13} (not present: {why})")
                print(f"    rules={e['rules']}  no_cycles={e['no_cycles']}  forbidden_imports={list((e['forbidden_imports'] or {}))}")
            for w in e["warnings"] or []:
                print(f"    WARN {w}")
            for f in e["written"] or []:
                print(f"    {'would write' if a.dry_run else 'wrote'} {f}")
            for k in e["kept"] or []:
                print(f"    kept  {k['file']} ({k['state']})")
    return 2 if any(e["status"] == "error" for e in pub) else 0


if __name__ == "__main__":
    raise SystemExit(main())
