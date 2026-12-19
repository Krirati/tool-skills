"""TypeScript adapter backed by ArchUnitTS (npm `archunit`). EXPERIMENTAL: not run in CI of this skill."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .base import Adapter, GENERATED_MARKER, have, run_cmd, tail


def _q(s: str) -> str:
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


class TypeScriptAdapter(Adapter):
    language = "typescript"
    exts = {".ts", ".tsx", ".mts", ".cts", ".js", ".jsx"}
    skip_dirs = {"node_modules", "dist", "build", "coverage", ".git", ".next"}
    status = "experimental"
    library = "archunit"
    import_sep = "/"
    test_file = "test/architecture/architecture.generated.test.ts"

    candidates = {
        "domain": ["src/domain", "src/core/domain", "src/entities", "domain"],
        "ports": ["src/ports", "src/port", "src/core/ports", "src/application/ports"],
        "application": ["src/application", "src/app", "src/use-cases", "src/usecases", "src/core/application", "src/services"],
        "adapters_in": [
            "src/adapters/inbound", "src/adapters/in", "src/adapters/http", "src/adapters/controllers",
            "src/controllers", "src/http", "src/presentation", "src/interfaces", "src/infrastructure/http",
        ],
        "adapters_out": [
            "src/adapters/outbound", "src/adapters/out", "src/adapters/persistence", "src/adapters/repositories",
            "src/infrastructure/persistence", "src/infrastructure/repositories", "src/repositories",
        ],
        "adapters": ["src/adapters", "src/infrastructure", "src/infra"],
        "bootstrap": ["src/bootstrap", "src/composition", "src/main"],
    }
    _infra = ["express", "fastify", "koa", "typeorm", "prisma", "@prisma/client", "mongoose", "pg", "mysql2", "knex", "axios", "kafkajs", "ioredis", "redis"]
    forbidden_imports_default = {
        "domain": _infra + ["@nestjs"],
        "ports": _infra + ["@nestjs"],
        "application": _infra,
    }

    def is_source(self, f: Path) -> bool:
        n = f.name
        return f.suffix in self.exts and not re.search(r"\.(test|spec)\.[cm]?[jt]sx?$|\.d\.ts$", n)

    def default_no_cycles(self, root: Path) -> list[str]:
        return ["src/**"] if self.pattern_matches(root, "src/**") else []

    def _runner(self, root: Path) -> str:
        pj = root / "package.json"
        txt = pj.read_text(encoding="utf-8") if pj.exists() else ""
        return "vitest" if "vitest" in txt else "jest"

    def render(self, root: Path, model: dict) -> dict[str, str]:
        runner = self._runner(root)
        vt = "import { describe, it, expect } from 'vitest';\n" if runner == "vitest" else ""
        rules = ",\n".join(
            f"  {{ fromLayer: {_q(r['from_layer'])}, toLayer: {_q(r['to_layer'])}, "
            f"from: [{', '.join(_q(x) for x in r['from'])}], to: [{', '.join(_q(x) for x in r['to'])}] }}"
            for r in model["rules"]
        )
        cycles = ", ".join(_q(c) for c in model["no_cycles"])
        src = f'''// {GENERATED_MARKER} (hash: {model["hash"]}). DO NOT EDIT.
// Source of truth: .archunit/arch-spec.yaml (or the built-in {model["style"]} preset).
// If `toPassAsync` is not recognised, register the ArchUnitTS matcher for your runner (see its README).
{vt}import {{ projectFiles }} from 'archunit';

const forbiddenDependencies = [
{rules}
];

const noCycleFolders: string[] = [{cycles}];

describe('architecture: {model["style"]}', () => {{
  for (const r of forbiddenDependencies) {{
    describe(`${{r.fromLayer}} must not depend on ${{r.toLayer}}`, () => {{
      for (const from of r.from) {{
        for (const to of r.to) {{
          it(`${{from}} -> ${{to}}`, async () => {{
            const rule = projectFiles().inFolder(from).shouldNot().dependOnFiles().inFolder(to);
            await expect(rule).toPassAsync();
          }});
        }}
      }}
    }});
  }}

  for (const folder of noCycleFolders) {{
    it(`${{folder}} has no cycles`, async () => {{
      const rule = projectFiles().inFolder(folder).should().haveNoCycles();
      await expect(rule).toPassAsync();
    }});
  }}
}});
'''
        return {self.test_file: src}

    def import_specs(self, text: str) -> list[str]:
        specs = re.findall(r"""(?:from|import)\s*\(?\s*['"]([^'"]+)['"]""", text)
        specs += re.findall(r"""require\(\s*['"]([^'"]+)['"]\s*\)""", text)
        return [s for s in specs if not s.startswith(".")]

    def _pm(self, root: Path) -> list[str]:
        if (root / "pnpm-lock.yaml").exists():
            return ["pnpm", "add", "-D"]
        if (root / "yarn.lock").exists():
            return ["yarn", "add", "-D"]
        return ["npm", "install", "-D"]

    def precheck(self, root: Path, install_deps: bool):
        if not have("node"):
            return False, "`node` not found on PATH"
        pj = (root / "package.json").read_text(encoding="utf-8") if (root / "package.json").exists() else ""
        if '"archunit"' not in pj:
            if not install_deps:
                return False, f"dependency missing: run `cd {root} && {' '.join(self._pm(root))} archunit` (or pass --install-deps)"
            code, out = run_cmd(self._pm(root) + ["archunit"], root, 600)
            if code != 0:
                return False, "installing archunit failed:\n" + tail(out, 15)
        if '"jest"' not in pj and "vitest" not in pj:
            return False, "no jest or vitest found in package.json"
        return True, ""

    def run(self, root: Path, timeout: int) -> dict:
        if self._runner(root) == "vitest":
            cmd = ["npx", "--no-install", "vitest", "run", "test/architecture", "--reporter=json"]
        else:
            cmd = ["npx", "--no-install", "jest", "test/architecture", "--ci", "--json"]
        code, out = run_cmd(cmd, root, timeout)
        data = None
        i = out.find('{"numTotalTestSuites"')
        if i >= 0:
            try:
                data, _ = json.JSONDecoder().raw_decode(out[i:])
            except ValueError:
                data = None
        if not data:
            return {"status": "error", "tests_total": 0, "failures": [], "output": tail(out, 40)}
        total, failures = 0, []
        for suite in data.get("testResults", []):
            for a in suite.get("assertionResults", []):
                total += 1
                if a.get("status") == "failed":
                    failures.append({"test": a.get("fullName") or a.get("title"), "detail": "\n".join(a.get("failureMessages", []))[:3000]})
        status = "fail" if failures else ("pass" if code == 0 and total else "error")
        return {"status": status, "tests_total": total, "failures": failures, "output": "" if status != "error" else tail(out, 40)}
