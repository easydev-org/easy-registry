// Command registry is the ASSEMBLY binary: it mounts the protocols declared in
// plugins.toml (pulled as library plugins) and serves them.
//
// The reusable bootstrap lives in core/server, so a single-protocol plugin repo
// can stand up its own registry with the same Serve() in a few lines.
package main

import (
	"flag"
	"log"
	"time"

	_ "github.com/easydev-org/easy-registry/cmd/adapters" // registers the declared plugins
	_ "github.com/easydev-org/easy-registry-s3blob"      // blob BACKEND (s3), not a protocol
	"github.com/easydev-org/easy-registry/core/server"
)

//go:generate go run ./genplugins ../

func main() {
	var (
		listen        = flag.String("listen", ":8080", "HTTP listen address")
		dataDir       = flag.String("data", "./data", "substrate root (sqlite + blobs + upstreams)")
		protocols     = flag.String("protocols", "", "comma-separated protocols to mount (default: all registered)")
		selfBase      = flag.String("self-base", "", "external base URL for auth realms / self URIs")
		tokens        = flag.String("tokens", "", "`token=level` pairs (read|write) to seed")
		airGap        = flag.Bool("air-gap", false, "disable all upstream pull-through")
		blobBackend   = flag.String("blob-backend", "filesystem", "blob backend: filesystem | s3")
		upstreamSet   = flag.String("upstreams", "", "override upstream base, `format=url` pairs")
		repoUpstreams = flag.String("repo-upstreams", "", "per-repository upstream overrides, `format/repo=url` pairs")
		upstreamProxy = flag.String("upstream-proxy", "", "HTTP proxy for upstream fetches (\"none\" = direct)")
		gcInterval    = flag.Duration("gc-interval", time.Hour, "background reaper period; 0 disables")
		gcGrace       = flag.Duration("gc-grace", time.Hour, "only reap orphan blobs older than this")
	)
	flag.Parse()

	var protos []string
	if *protocols != "" {
		for _, p := range splitComma(*protocols) {
			protos = append(protos, p)
		}
	}
	err := server.Serve(server.Options{
		Listen: *listen, DataDir: *dataDir, Protocols: protos, SelfBase: *selfBase,
		Tokens: *tokens, AirGap: *airGap, BlobBackend: *blobBackend,
		UpstreamSet: *upstreamSet, RepoUpstreams: *repoUpstreams, UpstreamProxy: *upstreamProxy,
		GCInterval: *gcInterval, GCGrace: *gcGrace,
	})
	if err != nil {
		log.Fatal(err)
	}
}

func splitComma(s string) []string {
	var out []string
	cur := ""
	for _, r := range s {
		if r == ',' || r == ' ' {
			if cur != "" {
				out = append(out, cur)
				cur = ""
			}
			continue
		}
		cur += string(r)
	}
	if cur != "" {
		out = append(out, cur)
	}
	return out
}
