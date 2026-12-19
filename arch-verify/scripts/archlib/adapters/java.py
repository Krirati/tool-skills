"""Java adapter backed by TNG ArchUnit (com.tngtech.archunit:archunit-junit5). EXPERIMENTAL: not run in CI of this skill."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .base import Adapter, GENERATED_MARKER, have, ident, run_cmd, tail

SRC = "src/main/java"
TEST_CLASS = "HexagonalArchitectureTest"


def _pkg_regex(pattern: str) -> re.Pattern:
    """ArchUnit package identifier -> regex. `..` = any number of packages, `*` = any chars within a package."""
    parts = [x for x in re.split(r"(\.\.)", pattern) if x != ""]
    rx = ""
    for i, part in enumerate(parts):
        if part == "..":
            if i == 0:
                rx += r"(?:.*\.)?"
            elif i == len(parts) - 1:
                rx += r"(?:\..*)?"
            else:
                rx += r"\.(?:.*\.)?"
        else:
            rx += re.escape(part).replace(r"\*", "[^.]*")
    return re.compile(rx)


class JavaAdapter(Adapter):
    language = "java"
    exts = {".java"}
    skip_dirs = {"target", "build", ".gradle", ".git"}
    status = "experimental"
    library = "com.tngtech.archunit:archunit-junit5"
    import_sep = "."

    candidates = {
        "domain": ["domain", "core.domain"],
        "ports": ["port", "ports", "core.port", "core.ports"],
        "application": ["application", "usecase", "usecases", "core.service", "core.usecase", "service"],
        "adapters_in": ["adapter.in", "adapter.inbound", "adapters.in", "adapters.inbound", "adapter.web", "adapter.rest", "adapter.api", "adapter.grpc"],
        "adapters_out": ["adapter.out", "adapter.outbound", "adapters.out", "adapters.outbound", "adapter.persistence", "adapter.client", "adapter.repository"],
        "adapters": ["adapter", "adapters", "infrastructure", "infra"],
        "bootstrap": ["bootstrap", "config", "configuration"],
    }
    forbidden_imports_default = {
        "domain": ["org.springframework", "jakarta.persistence", "javax.persistence", "jakarta.servlet", "javax.servlet", "org.hibernate"],
    }

    # Layer patterns are ArchUnit package identifiers, e.g. "..domain..".
    def to_pattern(self, candidate: str) -> str:
        return f"..{candidate}.."

    def _packages(self, root: Path) -> dict[str, list[Path]]:
        src = root / SRC
        pk: dict[str, list[Path]] = {}
        if src.is_dir():
            for f in src.rglob("*.java"):
                rel = f.parent.relative_to(src).parts
                pk.setdefault(".".join(rel), []).append(f)
        return pk

    def source_files(self, root: Path, pattern: str):
        rx = _pkg_regex(pattern)
        for pkg, files in self._packages(root).items():
            if pkg and rx.fullmatch(pkg):
                yield from files

    def base_package(self, root: Path) -> str:
        pkgs = [p.split(".") for p in self._packages(root) if p]
        if not pkgs:
            return ""
        prefix = pkgs[0]
        for p in pkgs[1:]:
            n = 0
            while n < min(len(prefix), len(p)) and prefix[n] == p[n]:
                n += 1
            prefix = prefix[:n]
        return ".".join(prefix)

    def default_no_cycles(self, root: Path) -> list[str]:
        b = self.base_package(root)
        return [b] if b else []

    def render(self, root: Path, model: dict) -> dict[str, str]:
        base = self.base_package(root)
        if not base:
            raise ValueError("cannot determine base package under src/main/java (default package is not supported)")

        def many(xs):
            return ", ".join('"' + x + '"' for x in xs)

        fields = []
        for r in model["rules"]:
            fields.append(
                f'''    @ArchTest
    static final ArchRule {ident(r["id"])} =
            noClasses().that().resideInAnyPackage({many(r["from"])})
                    .should().dependOnClassesThat().resideInAnyPackage({many(r["to"])});
'''
            )
        for i, c in enumerate(model["no_cycles"]):
            fields.append(
                f'''    @ArchTest
    static final ArchRule no_cycles_{i} =
            slices().matching("{c}.(*)..").should().beFreeOfCycles();
'''
            )
        src = f'''// {GENERATED_MARKER} (hash: {model["hash"]}). DO NOT EDIT.
// Source of truth: .archunit/arch-spec.yaml (or the built-in {model["style"]} preset).
package {base}.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(packages = "{base}", importOptions = ImportOption.DoNotIncludeTests.class)
class {TEST_CLASS} {{

{chr(10).join(fields)}}}
'''
        return {f"src/test/java/{base.replace('.', '/')}/architecture/{TEST_CLASS}.java": src}

    def import_specs(self, text: str) -> list[str]:
        return re.findall(r"^\s*import\s+(?:static\s+)?([\w.]+?)(?:\.\*)?\s*;", text, re.M)

    def _build_tool(self, root: Path):
        if (root / "pom.xml").exists():
            return "maven"
        if (root / "build.gradle").exists() or (root / "build.gradle.kts").exists():
            return "gradle"
        return None

    def precheck(self, root: Path, install_deps: bool):
        tool = self._build_tool(root)
        if not tool:
            return False, "no pom.xml / build.gradle(.kts) in module root"
        files = [root / n for n in ("pom.xml", "build.gradle", "build.gradle.kts") if (root / n).exists()]
        if not any("archunit" in f.read_text(encoding="utf-8", errors="ignore") for f in files):
            return False, (
                "ArchUnit dependency missing. Add `com.tngtech.archunit:archunit-junit5` (test scope, latest 1.x) "
                "to the build file; this skill does not edit Java build files automatically."
            )
        runner = (["./mvnw"] if (root / "mvnw").exists() else ["mvn"]) if tool == "maven" else (
            ["./gradlew"] if (root / "gradlew").exists() else ["gradle"])
        if not (root / runner[0]).exists() and not have(runner[0]):
            return False, f"`{runner[0]}` not found"
        return True, ""

    def run(self, root: Path, timeout: int) -> dict:
        tool = self._build_tool(root)
        if tool == "maven":
            mvn = "./mvnw" if (root / "mvnw").exists() else "mvn"
            code, out = run_cmd([mvn, "-B", "-q", "test", f"-Dtest={TEST_CLASS}", "-Dsurefire.failIfNoSpecifiedTests=false"], root, timeout)
            reports = list((root / "target/surefire-reports").glob(f"TEST-*{TEST_CLASS}.xml"))
        else:
            gw = "./gradlew" if (root / "gradlew").exists() else "gradle"
            code, out = run_cmd([gw, "test", "--tests", f"*{TEST_CLASS}", "--rerun-tasks"], root, timeout)
            reports = list((root / "build/test-results/test").glob(f"TEST-*{TEST_CLASS}.xml"))
        total, failures = 0, []
        for rep in reports:
            for tc in ET.parse(rep).getroot().iter("testcase"):
                total += 1
                bad = tc.find("failure") if tc.find("failure") is not None else tc.find("error")
                if bad is not None:
                    failures.append({"test": tc.get("name"), "detail": (bad.get("message") or "") + "\n" + (bad.text or "")[:3000]})
        if failures:
            status = "fail"
        elif code != 0 or total == 0:
            status = "error"
        else:
            status = "pass"
        return {"status": status, "tests_total": total, "failures": failures, "output": "" if status != "error" else tail(out, 40)}
