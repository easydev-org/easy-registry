package server

// Helpers moved out of cmd/main.go so core/server owns the whole bootstrap.

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"strings"
	"time"

	easyblobkit "github.com/easydev-org/easy-registry/core"
	"github.com/easydev-org/easy-registry/core/store"
)

func serveToken(w http.ResponseWriter, r *http.Request, auth easyblobkit.Auth) {
	_ = r.ParseForm()
	scopeVals := append([]string{}, r.URL.Query()["scope"]...)
	scopeVals = append(scopeVals, r.PostForm["scope"]...)
	scopes := collectScopes(scopeVals)
	username := auth.Authenticate(r.Context(), r)
	if username == "" {
		if pass := r.PostForm.Get("password"); pass != "" {
			if u, ok := auth.CheckToken(r.Context(), pass); ok {
				username = u
			}
		} else if ref := r.PostForm.Get("refresh_token"); ref != "" {
			if u, ok := auth.CheckToken(r.Context(), ref); ok {
				username = u
			}
		}
	}
	if username == "" && canPush(scopes) {
		w.Header().Set("WWW-Authenticate", `Basic realm="/token"`)
		writeJSON(w, http.StatusUnauthorized, map[string]any{"errors": []any{
			map[string]any{"code": "UNAUTHORIZED", "message": "authentication required"},
		}})
		return
	}
	tok := auth.IssueToken(r.Context(), username, scopes, time.Hour)
	if tok == "" && canPush(scopes) {
		w.Header().Set("WWW-Authenticate", `Basic realm="/token"`)
		writeJSON(w, http.StatusForbidden, map[string]any{"errors": []any{
			map[string]any{"code": "DENIED", "message": "insufficient privilege for requested scope"},
		}})
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"token": tok, "access_token": tok, "expires_in": 3600})
}

func collectScopes(vals []string) []string {
	var out []string
	for _, v := range vals {
		for _, s := range strings.Fields(v) {
			if s != "" {
				out = append(out, s)
			}
		}
	}
	return out
}

func canPush(scopes []string) bool {
	for _, s := range scopes {
		if i := strings.LastIndex(s, ":"); i >= 0 {
			for _, a := range strings.Split(s[i+1:], ",") {
				if a == "push" || a == "delete" || a == "*" {
					return true
				}
			}
		}
	}
	return false
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_, _ = fmt.Fprintf(w, "%s", mustJSON(v))
}

func mustJSON(v any) string {
	b, err := jsonMarshal(v)
	if err != nil {
		return `{}`
	}
	return string(b)
}

func seedTokens(meta *store.Store, spec string) error {
	ctx := context.Background()
	for _, pair := range strings.FieldsFunc(spec, func(r rune) bool { return r == ',' || r == ' ' }) {
		if pair == "" {
			continue
		}
		parts := strings.SplitN(pair, "=", 2)
		if len(parts) != 2 || parts[0] == "" {
			return fmt.Errorf("malformed token pair %q (want token=level)", pair)
		}
		tok, level := parts[0], parts[1]
		switch level {
		case "read", "r", "rl":
			level = "read"
		case "write", "w", "rw":
			level = "write"
		default:
			return fmt.Errorf("invalid level %q (read|write)", level)
		}
		if _, ok := meta.LookupToken(ctx, tok); ok {
			continue
		}
		uid, err := meta.CreateAuthUser(ctx, "token-user")
		if err != nil {
			return err
		}
		if err := meta.CreateAuthToken(ctx, tok, uid, level); err != nil {
			return err
		}
		log.Printf("auth: seeded credential (level %s)", level)
	}
	return nil
}
