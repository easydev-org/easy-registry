// Package server is the reusable registry bootstrap: it stands up the substrate
// (metadata store, blob store, upstreams, auth) and mounts a given set of
// protocol handlers. Both the full assembly (cmd/main.go) and a single-protocol
// plugin's own binary (cmd/registry in a plugin repo) call Serve — so a plugin
// repo needs only a few lines to run a registry that contains just itself.
package server

import (
	"context"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"path"
	"path/filepath"
	"strings"
	"time"

	easyblobkit "github.com/easydev-org/easy-registry/core"
	"github.com/easydev-org/easy-registry/core/store"
	"github.com/easydev-org/easy-registry/core/targets"
)

// Options configures Serve.
type Options struct {
	Listen        string   // e.g. ":8080"
	DataDir       string   // substrate root (sqlite + blobs + upstreams)
	Protocols     []string // protocols to mount; empty = all registered
	SelfBase      string   // external base URL (scheme://host[:port])
	Tokens        string   // "token=level" pairs to seed
	AirGap        bool     // disable upstream pull-through
	BlobBackend   string   // filesystem | s3
	UpstreamSet   string   // "format=url" overrides
	RepoUpstreams string   // "format/repo=url" overrides
	UpstreamProxy string   // HTTP proxy for upstream fetches ("" env, "none" direct)
	GCInterval    time.Duration
	GCGrace       time.Duration
}

// Serve blocks serving HTTP until the listener fails.
func Serve(o Options) error {
	if o.Listen == "" {
		o.Listen = ":8080"
	}
	if o.DataDir == "" {
		o.DataDir = "./data"
	}
	if o.BlobBackend == "" {
		o.BlobBackend = "filesystem"
	}

	upstreams := defaultUpstreams(o.AirGap)
	applyUpstreamOverrides(upstreams, o.UpstreamSet, o.UpstreamProxy)
	applyRepoUpstreams(upstreams, o.RepoUpstreams)

	meta, err := openMeta(o.DataDir)
	if err != nil {
		return fmt.Errorf("open metadata: %w", err)
	}
	defer func() { _ = meta.Close() }()

	auth := selectAuth(meta, o.Tokens)

	blobs, err := store.OpenBlobStore(o.BlobBackend, filepath.Join(o.DataDir, "blobs"))
	if err != nil {
		return fmt.Errorf("open blob store: %w", err)
	}
	uploads, err := easyblobkit.OpenUploadStore(o.BlobBackend, filepath.Join(o.DataDir, "oci-uploads"))
	if err != nil {
		return fmt.Errorf("open upload store: %w", err)
	}

	reg := &easyblobkit.Registry{Blobs: blobs, Meta: easyblobkit.NewScopedStore(meta), Upstreams: upstreams, TargetStore: meta}
	if err := upstreams.Targets.Load(context.Background(), meta); err != nil {
		log.Printf("targets: load user targets: %v", err)
	}

	enabled := map[string]bool{}
	if len(o.Protocols) == 0 {
		for _, n := range easyblobkit.Registered() {
			enabled[n] = true
		}
	} else {
		for _, n := range o.Protocols {
			if n = strings.TrimSpace(n); n != "" {
				enabled[n] = true
			}
		}
	}

	mux := http.NewServeMux()
	mounted := 0
	handlers := map[string]http.Handler{}
	for proto := range enabled {
		if !easyblobkit.ProtocolRegistered(proto) {
			return fmt.Errorf("build protocol %q: unknown protocol", proto)
		}
		handler, err := easyblobkit.Build(proto, reg, configFor(proto, o.SelfBase, auth, o.DataDir, meta, blobs, uploads))
		if err != nil {
			return fmt.Errorf("build protocol %q: %w", proto, err)
		}
		if proto == "oci" {
			if auth != nil {
				tokenH := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
					serveToken(w, r, auth)
				})
				mux.Handle("/v2/token", tokenH)
				mux.Handle("/token", tokenH)
			}
			scoped := easyblobkit.ScopeMiddlewareForFormat("oci", "/v2", handler)
			mux.Handle("/v2", scoped)
			mux.Handle("/v2/", scoped)
			mounted++
			continue
		}
		if proto == "protobuf" {
			log.Printf("mounting the BSR API at the host root (proto=%q)", proto)
			bsrRoot := handler
			mux.Handle("/", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				if strings.HasPrefix(r.URL.Path, "/buf.") || strings.HasPrefix(r.URL.Path, "/buf/") {
					bsrRoot.ServeHTTP(w, r)
					return
				}
				http.NotFound(w, r)
			}))
			mounted++
		}
		handlers[proto] = handler
	}
	if len(handlers) > 0 {
		d := easyblobkit.NewTargetDispatcher(easyblobkit.MountBase, reg, handlers)
		mux.Handle(easyblobkit.MountBase+"/", d)
		mux.Handle(easyblobkit.MountBase, d)
		mounted += len(handlers)
	}
	if mounted == 0 {
		return fmt.Errorf("no protocols registered/enabled")
	}

	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/plain")
		w.WriteHeader(http.StatusOK)
		_, _ = io.WriteString(w, "ok "+appVersion()+"\n")
	})
	mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/plain")
		if _, err := meta.ListRepositories(r.Context()); err != nil {
			http.Error(w, "metadata store unavailable: "+err.Error(), http.StatusServiceUnavailable)
			return
		}
		w.WriteHeader(http.StatusOK)
		_, _ = io.WriteString(w, "ready "+appVersion()+"\n")
	})

	log.Printf("easy-registry listening on %s (%d protocols), data=%s, airgap=%v",
		o.Listen, mounted, o.DataDir, o.AirGap)
	go store.RunReaper(context.Background(), meta, blobs, o.GCInterval, o.GCGrace, log.Printf)

	var root http.Handler = cleanPaths(mux)
	if os.Getenv("EASY_REGISTRY_DEBUG") != "" || os.Getenv("EASYBLOBS_DEBUG") != "" {
		root = debugHandler(root)
	}
	srv := &http.Server{
		Addr:              o.Listen,
		Handler:           root,
		ReadHeaderTimeout: 10 * time.Second,
		ReadTimeout:       10 * time.Minute,
		WriteTimeout:      10 * time.Minute,
		IdleTimeout:       2 * time.Minute,
		MaxHeaderBytes:    1 << 20,
	}
	return srv.ListenAndServe()
}

func cleanPaths(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "" && strings.Contains(r.URL.Path, "/.") {
			if u := *r.URL; true {
				u.Path = path.Clean(u.Path)
				if u.RawPath != "" {
					u.RawPath = path.Clean(u.RawPath)
				}
				r2 := new(http.Request)
				*r2 = *r
				r2.URL = &u
				r = r2
			}
		}
		next.ServeHTTP(w, r)
	})
}

func debugHandler(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		lw := &logResponseWriter{ResponseWriter: w, status: 200}
		next.ServeHTTP(lw, r)
		log.Printf("req %s %s ct=%q -> %d (%s)",
			r.Method, r.URL.Path, r.Header.Get("Content-Type"), lw.status,
			time.Since(start).Round(time.Millisecond))
	})
}

type logResponseWriter struct {
	http.ResponseWriter
	status int
}

func (w *logResponseWriter) WriteHeader(code int) {
	w.status = code
	w.ResponseWriter.WriteHeader(code)
}

func defaultUpstreams(airGap bool) *easyblobkit.Upstreams {
	reg := targets.NewRegistry()
	return &easyblobkit.Upstreams{
		Targets:   reg,
		Defaults:  reg.LegacyDefaults(),
		Overrides: map[string]string{},
		Proxy:     map[string]string{},
		AirGap:    airGap,
	}
}

func applyUpstreamOverrides(u *easyblobkit.Upstreams, overrides, proxy string) {
	for _, pair := range strings.Split(overrides, ",") {
		pair = strings.TrimSpace(pair)
		if pair == "" {
			continue
		}
		k, v, ok := strings.Cut(pair, "=")
		if !ok {
			continue
		}
		u.Overrides[strings.TrimSpace(k)] = strings.TrimSpace(v)
	}
	if proxy == "" {
		return
	}
	if u.Proxy == nil {
		u.Proxy = map[string]string{}
	}
	if strings.EqualFold(proxy, "none") {
		u.Proxy["*"] = ""
		return
	}
	for k := range u.Defaults {
		u.Proxy[k] = proxy
	}
	u.Proxy["*"] = proxy
}

func configFor(name, selfBase string, auth easyblobkit.Auth, dataDir string, meta *store.Store, blobs easyblobkit.BlobStore, uploads easyblobkit.UploadStore) map[string]any {
	cfg := map[string]any{}
	if selfBase != "" {
		if name == "oci" {
			cfg["self_base"] = strings.TrimSuffix(selfBase, "/")
		} else {
			cfg["self_base"] = strings.TrimSuffix(selfBase, "/") + "/artifacts/" + name
		}
	}
	if auth != nil {
		cfg["auth"] = auth
	}
	if name == "oci" {
		cfg["uploads"] = uploads
	}
	if name == "system" && meta != nil {
		cfg["targets_store"] = meta
		cfg["stats_func"] = func(ctx context.Context) (any, error) {
			return meta.Stats(ctx, blobs)
		}
	}
	return cfg
}

func applyRepoUpstreams(u *easyblobkit.Upstreams, pairs string) {
	for _, pair := range strings.Split(pairs, ",") {
		pair = strings.TrimSpace(pair)
		if pair == "" {
			continue
		}
		k, v, ok := strings.Cut(pair, "=")
		if !ok {
			continue
		}
		k, v = strings.TrimSpace(k), strings.TrimSpace(v)
		format, repo, ok := strings.Cut(k, "/")
		if !ok || format == "" || repo == "" || v == "" {
			continue
		}
		u.SetRepo(format, repo, v, "")
	}
}
