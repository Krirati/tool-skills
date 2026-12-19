#!/usr/bin/env python3
"""List repos in a workspace with the languages/modules detected in each.

Usage: detect_repos.py WORKSPACE [--json]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archlib.adapters import ADAPTERS  # noqa: E402
from archlib.discover import find_repos  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("workspace")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    repos = find_repos(a.workspace)
    if a.json:
        print(json.dumps(repos, indent=2))
        return 0
    if not repos:
        print("No repos found (looked for .git or go.mod / pom.xml / tsconfig.json / ... markers).")
        return 1
    for r in repos:
        print(f"{r['name']}  ({r['path']})")
        if not r["languages"]:
            print("   (no known language)")
        for l in r["languages"]:
            ad = ADAPTERS.get(l["language"])
            tag = f"adapter: {ad.status}" if ad else "NO ADAPTER yet"
            print(f"   {l['language']:<11} modules={', '.join(l['modules'])}   [{tag}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
