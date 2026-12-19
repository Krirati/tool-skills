# arch-spec schema

File: `<repo>/.archunit/arch-spec.yaml` (or `.yml` / `.json`). Lookup order: repo, then workspace. Everything is optional; an empty or missing spec means "built-in hexagonal preset, auto-detect folders".

```yaml
version: 1
style: hexagonal            # only preset today

# Override or add layers. Value = globs (Go/TS, relative to module root) or
# package patterns (Java, e.g. "..domain.."). Omit a layer to auto-detect it.
layers:
  domain:       ["internal/core/domain/**"]
  application:  ["internal/core/usecase/**"]
  ports:        ["internal/core/port/**"]
  adapters_in:  ["internal/transport/http/**", "internal/transport/grpc/**"]
  adapters_out: ["internal/storage/**", "internal/clients/**"]
  bootstrap:    ["cmd/**", "internal/wire/**"]
  platform:     ["internal/platform/**"]      # custom layer = shared kernel (see below)

# Extend what a layer MAY depend on (preset defaults stay). Everything else is forbidden.
allow:
  adapters_out: [application]       # e.g. outbound adapter legitimately calls a use case
  platform: [domain]               # what the custom layer itself may use

# Extra one-off rules: files in `from` must not depend on files in `must_not_depend_on`.
extra_rules:
  - id: http-handlers-not-sql
    from: ["internal/transport/http/**"]
    must_not_depend_on: ["internal/storage/**"]

# Folders that must be free of dependency cycles. [] disables. Default: internal/** (Go),
# base package (Java), src/** (TS).
no_cycles: ["internal/**"]

# External packages a layer must not import (prefix match on import path / package).
# A layer key REPLACES the built-in list for that layer; [] disables it.
forbidden_imports:
  domain: [gorm.io, github.com/gin-gonic, database/sql, net/http]
  application: []

# Fail generation if these layers are not found (default: only a warning for `domain`).
required_layers: [domain, application]

# Monorepo: per-module overrides, keyed by module path relative to the repo root.
modules:
  services/payments:
    layers:
      domain: ["internal/domain/**"]
```

## Built-in layer names
`domain`, `ports`, `application`, `adapters_in` (driving: HTTP, gRPC, CLI, consumers), `adapters_out` (driven: DB, clients, producers), `adapters` (un-split adapter folder; dropped automatically when in/out exist), `bootstrap` (composition root).

## Custom layers
A layer name that is not built in is treated as a **shared kernel** (logging, config, utilities): every other layer may depend on it, and the custom layer itself is unrestricted unless `allow: {<name>: [...]}` limits what it may use. To forbid a specific layer from touching it, add an `extra_rules` entry.

## Validation behaviour
- A `layers` pattern that matches no source files is ignored with a warning (so the rule is not emitted).
- Unknown `style` -> generation error for that repo.
- `required_layers` missing -> generation error for that module (nothing written).
