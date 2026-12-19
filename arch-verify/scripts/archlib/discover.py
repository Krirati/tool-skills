"""Find repos in a workspace and detect which languages/modules each one contains."""
from __future__ import annotations

import os
from pathlib import Path

SKIP_DIRS = {
    ".git", "node_modules", "vendor", "target", "build", "dist", "out", ".idea",
    ".vscode", ".venv", "venv", "__pycache__", ".gradle", ".archunit", "bin", "obj",
}

# language -> marker file names (exact) or suffixes (starting with "*")
MARKERS = {
    "go": ["go.mod"],
    "java": ["pom.xml", "build.gradle", "build.gradle.kts"],
    "typescript": ["tsconfig.json"],
    "dotnet": ["*.csproj", "*.sln"],
    "python": ["pyproject.toml", "setup.py"],
    "ruby": ["Gemfile"],
    "rust": ["Cargo.toml"],
}
MAX_DEPTH = 4


def _has_marker(d: Path, markers: list[str]) -> bool:
    try:
        names = os.listdir(d)
    except OSError:
        return False
    for m in markers:
        if m.startswith("*"):
            if any(n.endswith(m[1:]) for n in names):
                return True
        elif m in names:
            return True
    return False


def _walk(root: Path, depth: int = 0):
    """Yield directories below root (inclusive), skipping noise dirs."""
    yield root
    if depth >= MAX_DEPTH:
        return
    try:
        children = sorted(p for p in root.iterdir() if p.is_dir())
    except OSError:
        return
    for c in children:
        if c.name in SKIP_DIRS or c.name.startswith("."):
            continue
        yield from _walk(c, depth + 1)


def find_modules(repo: Path) -> dict[str, list[str]]:
    """language -> list of module roots (relative to repo, '.' for the repo root)."""
    found: dict[str, list[str]] = {}
    for d in _walk(repo):
        rel = "." if d == repo else d.relative_to(repo).as_posix()
        for lang, markers in MARKERS.items():
            if not _has_marker(d, markers):
                continue
            if lang == "typescript" and not (d / "package.json").exists():
                continue  # tsconfig without package.json is usually a sub-config
            found.setdefault(lang, []).append(rel)
    # Java multi-module builds: keep only the shallowest build root
    if "java" in found:
        roots = sorted(found["java"], key=lambda r: r.count("/") if r != "." else -1)
        kept: list[str] = []
        for r in roots:
            if not any(k == "." or r == k or r.startswith(k + "/") for k in kept):
                kept.append(r)
        found["java"] = kept
    return found


def _is_repo_root(d: Path) -> bool:
    return (d / ".git").exists()


def find_repos(workspace: str | Path) -> list[dict]:
    ws = Path(workspace).resolve()
    candidates: list[Path] = []
    if _is_repo_root(ws) or any(_has_marker(ws, m) for m in MARKERS.values()) or (ws / "go.work").exists():
        candidates = [ws]
    else:
        for child in sorted(p for p in ws.iterdir() if p.is_dir()):
            if child.name in SKIP_DIRS or child.name.startswith("."):
                continue
            if _is_repo_root(child) or find_modules(child):
                candidates.append(child)
    repos = []
    for c in candidates:
        mods = find_modules(c)
        repos.append({
            "name": c.name,
            "path": str(c),
            "workspace": str(ws),
            "languages": [{"language": l, "modules": m} for l, m in sorted(mods.items())],
        })
    return repos
