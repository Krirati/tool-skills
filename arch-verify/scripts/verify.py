#!/usr/bin/env python3
"""Run the architecture tests of every repo in a workspace and summarise violations.

Usage: verify.py WORKSPACE [--repo NAME ...] [--regenerate] [--no-generate] [--install-deps]
                 [--timeout SEC] [--json] [--report PATH] [--fail-on-stale]

Exit codes: 0 all rules pass | 1 at least one architecture violation | 2 tooling/config error
(missing toolchain or dependency, build failure, no tests executed) and no violations.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archlib import checks, generate  # noqa: E402


def verify(a) -> list[dict]:
    entries = generate.plan(a.workspace, a.repo)
    if not a.no_generate:
        generate.write(entries, force=False, only_missing=not a.regenerate)
    results = []
    for e in entries:
        rec = {"repo": e["repo"], "language": e.get("language"), "module": e.get("module"),
               "adapter_status": e["adapter"].status if "adapter" in e else None,
               "status": e["status"], "checks": [], "notes": []}
        if e["status"] == "planned":
            adapter, root = e["adapter"], e["module_root"]
            rec["warnings"] = e["model"]["warnings"]
            states = [f["state"] for f in generate.file_state(e)]
            if "missing" in states:
                rec["status"] = "error"
                rec["notes"].append("generated tests are missing: run generate_tests.py (or drop --no-generate)")
            if "stale" in states:
                rec["notes"].append("generated tests are STALE (layout or spec changed): run `verify.py --regenerate`")
                if a.fail_on_stale:
                    rec["status"] = "error"
            if rec["status"] == "planned":
                ok, why = adapter.precheck(root, a.install_deps)
                if not ok:
                    rec["status"] = "error"
                    rec["notes"].append(why)
                else:
                    res = adapter.run(root, a.timeout)
                    rec["checks"].append({"name": f"archunit ({adapter.library})", **res})
            # the import guard needs no toolchain, so it runs even when the toolchain is missing
            if e["model"]["forbidden_imports"]:
                rec["checks"].append({"name": "forbidden external imports", **checks.forbidden_imports(adapter, root, e["model"])})
            statuses = [c["status"] for c in rec["checks"]]
            if "fail" in statuses:
                rec["status"] = "fail"
            elif rec["status"] == "planned":
                rec["status"] = "error" if "error" in statuses else "pass"
        elif e["status"] == "error":
            rec["notes"].append(e.get("note", ""))
        else:
            rec["notes"].append(e.get("note", ""))
        results.append(rec)
    return results


def render(results: list[dict]) -> str:
    icon = {"pass": "PASS", "fail": "FAIL", "error": "ERROR", "skipped": "SKIP"}
    lines = ["Architecture verification", "=" * 25]
    for r in results:
        tag = " [experimental adapter]" if r["adapter_status"] == "experimental" else ""
        lines.append(f"{icon.get(r['status'], r['status']):<5} {r['repo']} / {r['language']} / {r['module']}{tag}")
        for n in r["notes"]:
            lines.append(f"        note: {n}")
        for w in r.get("warnings") or []:
            lines.append(f"        warn: {w}")
        for c in r["checks"]:
            lines.append(f"        {c['status']:<5} {c['name']}: {c.get('tests_total', 0)} checked, {len(c['failures'])} violation(s)")
            for f in c["failures"]:
                detail = f["detail"].strip().splitlines()
                lines.append(f"          x {f['test']}")
                lines += [f"              {d}" for d in detail[:8]]
            if c.get("output"):
                lines.append("          output tail:")
                lines += [f"              {d}" for d in c["output"].splitlines()[-15:]]
    n = lambda s: sum(1 for r in results if r["status"] == s)
    lines.append("-" * 25)
    lines.append(f"{n('pass')} passed, {n('fail')} failed, {n('error')} errored, {n('skipped')} skipped")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("workspace")
    ap.add_argument("--repo", action="append")
    ap.add_argument("--regenerate", action="store_true", help="refresh generated tests before running")
    ap.add_argument("--no-generate", action="store_true", help="never write files; missing tests are an error")
    ap.add_argument("--install-deps", action="store_true", help="go get / npm install the ArchUnit dependency if absent")
    ap.add_argument("--fail-on-stale", action="store_true")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--report", help="also write the JSON report here")
    a = ap.parse_args()

    results = verify(a)
    if a.report:
        Path(a.report).parent.mkdir(parents=True, exist_ok=True)
        Path(a.report).write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2) if a.json else render(results))
    if any(r["status"] == "fail" for r in results):
        return 1
    return 2 if any(r["status"] == "error" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
