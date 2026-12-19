# Reading the workspace's architecture rules

Goal: end with the smallest possible `arch-spec.yaml` that expresses what the team says, on top of the baseline.

## Where to look (in this order, stop when you have enough)
1. `.archunit/arch-spec.*` already present (workspace root or repo): it wins, do not re-derive.
2. `ARCHITECTURE.md`, `docs/architecture*`, `docs/adr/*`, `docs/design/*` in each repo and in the workspace root.
3. `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, README sections titled Architecture / Structure / Layers.
4. Linter or boundary configs that already encode rules (`.golangci.yml` depguard, `go-arch-lint` / `arch-go` files, ESLint `import/no-restricted-paths`, `dependency-cruiser`, Java `module-info`): translate them, mention them to the user.
5. If the rules live somewhere you cannot read (Confluence, wiki), ask the user to paste the relevant section.

## What to extract
| Question | Spec field |
|---|---|
| Which folder is the domain / use cases / ports / adapters / entrypoint in each repo? | `layers` |
| Is any dependency allowed that the baseline forbids (or vice versa)? | `allow`, `extra_rules` |
| Which libraries are banned in the core? Which are explicitly fine? | `forbidden_imports` |
| Are there bounded contexts / modules that must stay independent? | `extra_rules` per module pair |
| Different style for a particular repo (e.g. a thin CLI that is not hexagonal)? | repo-level spec, or leave the repo out with `--repo` |

## Per-repo language
Never infer the language from docs; `detect_repos.py` does it from build files. A repo can be polyglot (e.g. Go backend + TypeScript web): each module gets its own adapter and its own tests from the same spec; layer globs are module-relative, so use `modules:` overrides when module layouts differ.

## When to ask the user
- Docs name layers whose folders you cannot find.
- Two documents contradict each other.
- A rule would fail on the current code (you ran a dry verify) and you cannot tell whether code or rule is wrong. Present the violation and ask; do not silently relax or silently enforce.

## Writing the spec
Record only deviations, add a YAML comment citing the source doc for each non-obvious line, e.g. `# ADR-0007: outbound adapters may call use cases`. That makes future rule changes reviewable.
