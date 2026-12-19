# Hexagonal baseline (always generated)

Philosophy: dependencies point inward. The domain knows nothing; adapters know the core; only bootstrap knows everything.

## Allowed dependency matrix
Row may depend on the columns marked yes. Everything else becomes a generated "must not depend on" rule.

| layer \ may use | domain | ports | application | adapters_in | adapters_out | bootstrap |
|---|---|---|---|---|---|---|
| domain | - | no | no | no | no | no |
| ports | yes | - | no | no | no | no |
| application | yes | yes | - | no | no | no |
| adapters_in | yes | yes | yes | - | no | no |
| adapters_out | yes | yes | no | no | - | no |
| adapters (un-split) | yes | yes | yes | - | - | no |
| bootstrap | unrestricted | | | | | |

Notes on judgement calls: driving adapters call use cases (so `adapters_in -> application` is allowed); driven adapters implement ports and should not call use cases (relax with `allow: {adapters_out: [application]}` if the team disagrees); inbound and outbound adapters never import each other; nothing imports `cmd/` / bootstrap.

## Always-on extras
1. **No cycles** in the main source tree (`internal/**`, base package, `src/**`). The compiler already forbids package cycles in Go, so there it is a cheap sanity net; in Java and TypeScript it catches real problems.
2. **Forbidden external imports** in the core. Go: `database/sql`, `net/http`, gorm, gin/echo/fiber/chi, pgx, mongo, redis, kafka clients, grpc, aws sdk for `domain`, `ports`, `application`. Java: Spring, JPA/Hibernate, servlet APIs for `domain`. TypeScript: express/fastify/typeorm/prisma/mongoose/pg/axios/... (+ `@nestjs` for domain and ports). Rationale: the core must be testable without frameworks. Override per layer in the spec.

## Default folder candidates (auto-detected, whichever exist)

Go (relative to module root; every candidate that exists is used, not just the first)
- domain: `internal/domain`, `internal/core/domain`, `internal/entity(ies)`, `pkg/domain`, `domain`
- ports: `internal/port(s)`, `internal/core/port(s)`, `pkg/port(s)`, `ports`
- application: `internal/application`, `internal/app`, `internal/usecase(s)`, `internal/core/{service(s),usecase,application}`, `internal/service(s)`
- adapters_in: `internal/adapter(s)/{inbound,in,primary,driving}`, `internal/{handler(s),transport,delivery,api,interfaces}`
- adapters_out: `internal/adapter(s)/{outbound,out,secondary,driven}`, `internal/{repository,repositories,persistence}`
- adapters: `internal/adapter(s)`, `internal/infrastructure`, `internal/infra`
- bootstrap: `cmd`, `internal/{bootstrap,wire,di}`

TypeScript: same idea under `src/` (`src/domain`, `src/application`, `src/ports`, `src/adapters/{inbound,outbound}`, `src/infrastructure`, ...).
Java: package names `..domain..`, `..application..`, `..port..`, `..adapter.in..`, `..adapter.out..`, `..adapter..`, `..config..`, ...

If the repo uses other names, say so in the spec; do not rename folders to fit the tool.

## Not in the baseline (add via spec when the team wants it)
Naming conventions, "every port has an adapter", package-size or file-count metrics, slice-based vertical-module isolation (e.g. `orders` must not import `billing`; use `extra_rules`).
