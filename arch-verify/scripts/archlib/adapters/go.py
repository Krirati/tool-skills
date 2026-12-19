"""Go adapter backed by ArchUnitGo (github.com/LukasNiessen/ArchUnitGo, Go 1.26+)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .base import Adapter, GENERATED_MARKER, go_str, have, run_cmd, tail

IN = ["inbound", "in", "primary", "driving"]
OUT = ["outbound", "out", "secondary", "driven"]


class GoAdapter(Adapter):
    language = "go"
    exts = {".go"}
    skip_dirs = {"vendor", "testdata", "node_modules", ".git"}
    status = "stable"
    library = "github.com/LukasNiessen/ArchUnitGo"
    test_dir = "test/architecture"
    test_file = "architecture_generated_test.go"

    candidates = {
        "domain": ["internal/domain", "internal/core/domain", "internal/entity", "internal/entities", "pkg/domain", "domain"],
        "ports": ["internal/port", "internal/ports", "internal/core/port", "internal/core/ports", "pkg/port", "pkg/ports", "ports"],
        "application": [
            "internal/application", "internal/app", "internal/usecase", "internal/usecases",
            "internal/core/service", "internal/core/services", "internal/core/usecase", "internal/core/application",
            "internal/service", "internal/services", "application",
        ],
        "adapters_in": (
            [f"internal/{a}/{d}" for a in ("adapter", "adapters") for d in IN]
            + ["internal/handler", "internal/handlers", "internal/transport", "internal/delivery", "internal/api", "internal/interfaces"]
        ),
        "adapters_out": (
            [f"internal/{a}/{d}" for a in ("adapter", "adapters") for d in OUT]
            + ["internal/repository", "internal/repositories", "internal/persistence", "internal/infrastructure/persistence"]
        ),
        "adapters": ["internal/adapter", "internal/adapters", "internal/infrastructure", "internal/infra"],
        "bootstrap": ["cmd", "internal/bootstrap", "internal/wire", "internal/di"],
    }

    _infra = [
        "database/sql", "net/http", "gorm.io", "github.com/gin-gonic", "github.com/labstack/echo",
        "github.com/gofiber", "github.com/go-chi", "github.com/gorilla", "github.com/jackc/pgx",
        "github.com/lib/pq", "github.com/go-sql-driver", "go.mongodb.org", "github.com/redis",
        "github.com/segmentio/kafka-go", "github.com/IBM/sarama", "github.com/confluentinc",
        "google.golang.org/grpc", "github.com/aws/aws-sdk-go",
    ]
    forbidden_imports_default = {"domain": _infra, "ports": _infra, "application": _infra}

    def is_source(self, f: Path) -> bool:
        return f.suffix == ".go" and not f.name.endswith("_test.go")

    def default_no_cycles(self, root: Path) -> list[str]:
        return ["internal/**"] if self.pattern_matches(root, "internal/**") else []

    # ---- generation ------------------------------------------------------
    def render(self, root: Path, model: dict) -> dict[str, str]:
        def slist(xs):
            return "[]string{" + ", ".join(go_str(x) for x in xs) + "}"

        rules = "\n".join(
            f"\t{{{go_str(r['from_layer'])}, {go_str(r['to_layer'])}, {slist(r['from'])}, {slist(r['to'])}}},"
            for r in model["rules"]
        )
        cycles = "\n".join(f"\t{go_str(c)}," for c in model["no_cycles"])
        src = f'''// {GENERATED_MARKER} (hash: {model["hash"]}). DO NOT EDIT.
// Source of truth: .archunit/arch-spec.yaml (or the built-in {model["style"]} preset).
// Regenerate with: python3 scripts/generate_tests.py <workspace>
// Put hand-written rules in a separate *_test.go file next to this one.

package architecture_test

import (
	"fmt"
	"testing"

	archunit "github.com/LukasNiessen/ArchUnitGo"
)

type dependencyRule struct {{
	fromLayer, toLayer string
	from, to           []string
}}

// Each entry reads: files in `from` must not depend on files in `to`.
var forbiddenDependencies = []dependencyRule{{
{rules}
}}

var noCycleFolders = []string{{
{cycles}
}}

func TestForbiddenDependencies(t *testing.T) {{
	for _, r := range forbiddenDependencies {{
		t.Run(r.fromLayer+"_must_not_depend_on_"+r.toLayer, func(t *testing.T) {{
			for i, from := range r.from {{
				for j, to := range r.to {{
					t.Run(fmt.Sprintf("%d.%d", i, j), func(t *testing.T) {{
						t.Logf("%s must not depend on %s", from, to)
						rule := archunit.ProjectFiles(nil).
							InFolder(from).
							ShouldNot().DependOnFiles().
							InFolder(to)
						archunit.AssertPasses(t, rule, nil)
					}})
				}}
			}}
		}})
	}}
}}

func TestNoCycles(t *testing.T) {{
	for _, folder := range noCycleFolders {{
		t.Run(folder, func(t *testing.T) {{
			rule := archunit.ProjectFiles(nil).
				InFolder(folder).
				Should().HaveNoCycles()
			archunit.AssertPasses(t, rule, nil)
		}})
	}}
}}
'''
        return {f"{self.test_dir}/{self.test_file}": src}

    # ---- verification ----------------------------------------------------
    def import_specs(self, text: str) -> list[str]:
        out = []
        for block in re.finditer(r"^\s*import\s*\((.*?)^\s*\)", text, re.S | re.M):
            out += re.findall(r'^\s*(?:[\w.]+\s+)?"([^"]+)"', block.group(1), re.M)
        out += re.findall(r'^\s*import\s+(?:[\w.]+\s+)?"([^"]+)"', text, re.M)
        return out

    def precheck(self, root: Path, install_deps: bool):
        if not have("go"):
            return False, "`go` not found on PATH (ArchUnitGo needs Go 1.26+)"
        code, out = run_cmd(["go", "version"], root, 30)
        m = re.search(r"go(\d+)\.(\d+)", out)
        if m and (int(m[1]), int(m[2])) < (1, 26):
            return False, f"{out.strip()} is too old: ArchUnitGo needs Go 1.26+ (or let GOTOOLCHAIN fetch it via the go directive)"
        gomod = root / "go.mod"
        if self.library not in (gomod.read_text(encoding="utf-8") if gomod.exists() else ""):
            if not install_deps:
                return False, f"dependency missing: run `cd {root} && go get {self.library}` (or pass --install-deps)"
            code, out = run_cmd(["go", "get", self.library], root, 300)
            if code != 0:
                return False, f"`go get {self.library}` failed:\n{tail(out, 15)}"
        return True, ""

    def run(self, root: Path, timeout: int) -> dict:
        code, out = run_cmd(["go", "test", "./" + self.test_dir + "/...", "-count=1", "-json"], root, timeout)
        tests: dict[str, dict] = {}
        pkg_failed = False
        for line in out.splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            name = ev.get("Test")
            if not name:
                if ev.get("Action") == "fail":
                    pkg_failed = True
                continue
            t = tests.setdefault(name, {"name": name, "status": "running", "output": []})
            if ev.get("Action") == "output":
                t["output"].append(ev.get("Output", "").rstrip())
            elif ev.get("Action") in ("pass", "fail", "skip"):
                t["status"] = ev["Action"]
        names = list(tests)
        leaves = [n for n in names if not any(o.startswith(n + "/") for o in names)]
        failed = [n for n in leaves if tests[n]["status"] == "fail"]
        if failed:
            status = "fail"
        elif code != 0 or (pkg_failed and not leaves):
            status = "error"      # build error, missing dep, etc.
        else:
            status = "pass"
        if status == "pass" and not leaves:
            status = "error"      # nothing ran = accidental green
        return {
            "status": status,
            "tests_total": len(leaves),
            "failures": [
                {"test": n, "detail": "\n".join(x for x in tests[n]["output"] if x.strip())[:4000]} for n in failed
            ],
            "output": "" if status in ("pass", "fail") else tail(out, 40),
        }
