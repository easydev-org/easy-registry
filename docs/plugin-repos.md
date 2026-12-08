# Plugins in their own repositories

easy-registry protocols are **independent Go modules** that depend only on
`easy-registry/core`. That means a protocol can live in its **own repository**, be
owned and released by a different person, and be composed into a server at build
time — without touching this repo.

This is Go's compile-time plugin model (the supported, portable one — not the
`plugin` package, which is Linux-only and version-fragile). "Plugin" here means:
*code-separated, independently versioned, imported at build time.*

## The contract (what a plugin may depend on)

A protocol implements one interface and registers a constructor:

```go
// github.com/easydev-org/easy-registry/core/protocol.go
type Protocol interface {
    Name() string
    New(reg *Registry, cfg map[string]any) (http.Handler, error)
}
```

`core` is a **self-contained, versioned module** (`go get
github.com/easydev-org/easy-registry/core@vX.Y.Z`) — it has no `replace`
directives, so an external repo can consume it like any public module. Everything
a protocol uses (Registry, BlobStore, helpers, `core/targets`) lives under `core`.

> **This is the API surface to keep stable.** A protocol's `go.mod` pins a core
> version; a breaking change to `core`'s exported API breaks every protocol repo,
> so `core` follows semver and is tagged.

## A protocol repo, standalone

```
easy-registry-npm/                 (its own git repo, its own owner)
  go.mod        module github.com/easydev-org/easy-registry-npm
                go 1.26
                require github.com/easydev-org/easy-registry/core v0.1.0
  npm.go        package npm
                func init() { easyblobkit.Register("npm", NewHandler) }
                func NewHandler(reg *easyblobkit.Registry, cfg map[string]any) (http.Handler, error) { ... }
  npm_test.go   // tests against core only — no other protocol needed
```

Build & test in isolation (this is the whole point):

```sh
go build ./...
go test ./...
```

### Local development against an unreleased core

While iterating on both, use a `replace` in the plugin's go.mod (never commit it):

```go
replace github.com/easydev-org/easy-registry/core => ../easy-registry/core
```

Once core is tagged, drop the replace and `go get .../core@vX.Y.Z`.

## Composing a server from plugins

There are two ways, both fine:

**A. One assembly repo (this one).** `cmd/` imports the protocol repos it wants:

```go
import (
    _ "github.com/easydev-org/easy-registry-npm"
    _ "github.com/easydev-org/easy-registry-oci"
    // ...
)
```

Swap the import list to change the picture. This is the "one binary, many
protocols" deployment.

**B. One binary per protocol repo.** The protocol repo ships its own `cmd/`:

```go
// easy-registry-npm/cmd/easy-registry-npm/main.go
package main
import (
    _ "github.com/easydev-org/easy-registry-npm"
    "github.com/easydev-org/easy-registry/cmd/server" // shared bootstrap
)
func main() { server.Run() }
```

Deploy N small binaries behind a reverse proxy. Each protocol is fully independent
to build, release, and roll back — the most decoupled option, and the one that
matches "different people maintain different protocols".

## Why not runtime hot-loading?

Go's `plugin` package is Linux-only, requires exact toolchain+dep match, and
crashes hard on mismatch. For protocol isolation the robust choices are the two
above (compile-time composition, or process-level separation behind a proxy). Both
keep the code truly separated across repos without those footguns.

## Status in this repo

- `core` is self-contained and publishable (no local `replace`; `targets` folded
  into `core/targets` so there is ONE module to tag).
- Protocols here still use `replace core => ../core` for the in-tree workspace.
  Publishing them as separate repos = copy the module, drop the replace, pin
  `core@vX.Y.Z`. The code needs no changes — it already depends only on `core`.
