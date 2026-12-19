# ArchUnitGo cheat-sheet

Source: https://www.archunit.net/go/ , repo https://github.com/dragonsec-ai/ArchUnitGo , docs https://dragonsec-ai.github.io/ArchUnitGo/ , module `github.com/LukasNiessen/ArchUnitGo`. Independent project; not affiliated with TNG ArchUnit (Java).

Status at time of writing: untagged preview (installs as a pseudo-version, API may move), requires Go 1.26+. Re-check the docs before relying on API beyond what is below; if the API changed, update `scripts/archlib/adapters/go.py` (`render`) only.

## API used by the generator (taken from the project's own examples)
```go
import archunit "github.com/LukasNiessen/ArchUnitGo"

rule := archunit.ProjectFiles(nil).
    InFolder("internal/api/**").
    ShouldNot().DependOnFiles().
    InFolder("internal/db/**")
archunit.AssertPasses(t, rule, nil)

cycles := archunit.ProjectFiles(nil).InFolder("internal/**").Should().HaveNoCycles()
```
Plain `testing.T`, so `go test` is the runner; no special tooling.

## Behaviour worth knowing
- Project = nearest `go.mod`; folder globs are project-relative with forward slashes on every OS.
- Rules that select no files yield an `EmptyTestViolation` by default (`AllowEmptyTests` opts out). The generator relies on this to avoid accidental green tests.
- Production sources only by default (build tags apply); test files / alternate constraints via `CheckOptions` (the second argument, `nil` = defaults).
- Beyond file rules the library has layer/slice rules, metrics, graph snapshots and HTML reports. The generator does not use them yet; add them in hand-written sibling tests, not in the generated file.
- Failures arrive as structured violations through `testing.T`; `go test -json` (used by verify.py) exposes them per subtest.
