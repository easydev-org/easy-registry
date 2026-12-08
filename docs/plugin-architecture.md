# Plugin architecture

easy-registry is a **multi-protocol package registry** (npm, PyPI, Maven, OCI,
Cargo, Go, NuGet, APK, RPM, Debian, Helm, git-lfs, generic HTTP, …). Every
protocol is an independent **plugin module**; the server composes the ones it
needs. This document is how the plugin seam works and how to build/test a single
protocol in isolation.

## The seam: `easyblobkit.Protocol`

A protocol is a small interface (in `core/protocol.go`):

```go
type Protocol interface {
    Name() string                                          // "npm", "oci", ...
    New(reg *Registry, cfg map[string]any) (http.Handler, error)
}
```

A protocol module registers itself once, in `init()`:

```go
func init() {
    easyblobkit.Register("npm", NewHandler)
    easyblobkit.RegisterNamespace("npm", easyblobkit.ScopeNamespace)
}
```

It may **only depend on `core`** (never on another protocol). That is what keeps
the plugins independent: `go.mod` of `npm/` requires `core` and nothing else.

## Layout: one module per protocol

The repo is a **Go workspace** (`go.work`) with one module per protocol:

```
core/        the plugin API + Registry + BlobStore/IndexStore (the substrate)
targets/     upstream identity/routing table (core depends on it)
npm/ pypi/ maven/ oci/ cargo/ go/ nuget/ apk/ rpm/ debian/ helm/ …  one module each
cmd/         the assembly: blank-imports the protocols to include, runs the server
cmd/adapters explicit list of which protocol modules are compiled in
s3blob/      an optional BlobStore backend (register via blank import)
```

## Building a SINGLE protocol (the whole point)

Each protocol module is **self-contained**: with `GOWORK=off` it builds and tests
alone, against its own `go.mod` (which `replace`s `core` and `targets` to the
sibling dirs). That is how a protocol is developed and verified in isolation:

```sh
cd npm
GOWORK=off go build ./...
GOWORK=off go test ./...      # npm's own tests, no other protocol involved
```

The server itself is assembled in `cmd/`. To build a **single-protocol binary**,
trim `cmd/adapters/adapters.go` to the one import you want:

```go
// cmd/adapters/adapters.go
package adapters
import _ "github.com/easydev-org/easy-registry/npm"   // ONLY npm compiled in
```

Then `go build ./cmd` produces a binary that mounts just npm (the runtime
`--protocols=npm` then has exactly one registered protocol). Compiling a subset
this way keeps the binary small and the attack surface minimal — the point of the
plugin split.

> Adding a protocol = add a module dir (with its own `go.mod` requiring `core`),
> implement `Protocol`, `Register()` it in `init()`, and add its blank import to
> `cmd/adapters`. It is then independently buildable, testable, and publishable.

## The substrate (`core`)

Protocols build against a small, stable handle:

| type | role |
|---|---|
| `Registry` | `Blobs` (CAS), `Meta` (index), `Upstreams` (targets + fetch), `Owners`, `TargetStore` |
| `BlobStore` | immutable bytes by `sha256:<hex>` — filesystem default, S3/Garage via `s3blob` |
| `IndexStore` | `(Format, Repository, Version)` → descriptors (GORM: sqlite/postgres/mysql) |
| `Upstreams` / `targets.Target` | the upstream identity + routing + SSRF policy |
| helpers | `JSON`, `Error`, `LimitBody`, `ServeBlobAt`, auth, cache, resume, … |

## Status / next

- ✅ every protocol module builds & tests standalone (`GOWORK=off`).
- ✅ `cmd` builds the full 30-protocol server from the workspace.
- ⏳ planned: a thin `cmd/npm-only` style main per protocol (or `-tags`), and
  splitting the 9k-line `core` into a thin API package + internal sub-packages so
  a plugin's compile surface is even smaller. The plugin *interface* is already
  minimal; this is cleanup, not a blocker.
