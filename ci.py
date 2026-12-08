#!/usr/bin/env python3
"""easy-registry (assembly) — CI as ONE Python Plan (gharunner Tasks; no YAML steps).

Two kinds of Task:

  gates (this repo):
    gen     regenerate cmd/adapters/adapters.go from plugins.toml; FAIL if stale
    build   go build ./cmd (pulls the declared plugin modules)
    vet     go vet core + cmd
    test    go test core
    core    go test -race core

  e2e-<proto> (real client against the plugin's OWN single-protocol registry):
    For every protocol in e2e/ci-matrix.tsv, one Task that
      1. clones easydev-org/easy-registry-<proto> and builds its cmd/registry,
      2. installs ONLY that protocol's client toolchain (apt / official installer —
         no easy-setup/nix),
      3. starts the single-protocol registry and drives the REAL client via
         e2e/ci-run.sh.
    GitHub's ubuntu runner already has node/python/go/java/ruby/php/dotnet/rust/helm;
    the shell adds whatever else a protocol needs (swift now comes from the official
    swift.org apt repo, not a nix closure).

Presets:
    all      gates + every e2e-<proto>
    quick    gen + build
    gates    gen + build + vet + test + core
    <proto>  one protocol's e2e task
"""
from __future__ import annotations

import asyncio

from gharunner import AsyncOrchestrator, Workspace
from gharunner.plan import Job, Plan, Task

_EXCLUDE = ["**/.git/**", "**/node_modules/**", "**/__pycache__/**", "**/*.db",
            "**/*.tar", "**/.gha/**"]

# protocol -> plugin repo that provides it (mirror rows reuse a base plugin).
PLUGIN = {
    "google": "maven", "gradle": "maven", "clojars": "maven", "spring": "maven",
    "jitpack": "maven", "jsrnpm": "npm", "gitlfs": "gitlfs",
}
# Protocols whose e2e needs it but we have NO easy-registry plugin repo for (they
# are served by other mechanisms in the easyblobs monolith, or not implemented as a
# standalone plugin). Skip their e2e rather than clone a repo that does not exist.
NO_PLUGIN = {"aur", "bazel", "cpan", "cran", "hackage", "stackage", "juliapkg",
             "opam", "luarocks", "jenkins", "swift"}

# protocol -> extra shell to install its CLIENT toolchain (apt / official).
# Most clients are already on the GitHub ubuntu runner; only the gaps are here.
# Empty = nothing to install (the client is preinstalled or the suite uses curl).
INSTALL = {
    "helm":       "curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash",
    "bazel":      "sudo apt-get update -qq && sudo apt-get install -y -qq bazel-bootstrap || true",
    # swift from the OFFICIAL swift.org apt repo (not nix/easy-setup).
    "swift":      ("sudo apt-get update -qq && sudo apt-get install -y -qq binutils git gnupg2 "
                   "libc6-dev libcurl4-openssl-dev libedit2 libgcc-13-dev libncurses-dev "
                   "libpython3-dev libsqlite3-0 libstdc++-13-dev libxml2-dev libz3-dev pkg-config "
                   "tzdata zlib1g-dev curl && "
                   "mkdir -p /usr/share/keyrings && "
                   "curl -fsSL https://swift.org/keys/all-keys.asc | gpg --dearmor -o /usr/share/keyrings/swift-archive-keyring.gpg && "
                   "echo 'deb [signed-by=/usr/share/keyrings/swift-archive-keyring.gpg] https://download.swift.org/swift-6.4.2-release/ubuntu2404 swift-6.4.2-release main' | sudo tee /etc/apt/sources.list.d/swift.list >/dev/null && "
                   "sudo apt-get update -qq && sudo apt-get install -y -qq swift-6.4.2-RELEASE || "
                   "(echo 'swift.org apt unavailable; falling back to official tarball' && "
                   "curl -fsSL https://download.swift.org/swift-6.4.2-release/ubuntu2404/swift-6.4.2-RELEASE/swift-6.4.2-RELEASE-ubuntu24.04.tar.gz | tar -xz -C /opt && "
                   "echo 'export PATH=/opt/swift-6.4.2-RELEASE-ubuntu24.04/usr/bin:$PATH' >> $GITHUB_ENV)"),
    "swiftformat": "true", "swiftlint": "true",
}


def _ws() -> Workspace:
    return Workspace.from_dir(".", include=["**/*"], exclude=_EXCLUDE)


def _matrix() -> list[tuple[str, str]]:
    """(protocol, direction) rows from e2e/ci-matrix.tsv (single source of truth)."""
    import subprocess
    out = []
    for flag, direction in (("--app", "pull"), ("--hosted", "hosted")):
        r = subprocess.run(["python3", "e2e/genmatrix.py", flag], capture_output=True, text=True)
        if r.returncode != 0:
            continue
        import json
        for row in json.loads(r.stdout).get("include", []):
            out.append((row["protocol"], direction))
    # de-dup by protocol (a protocol can be both app + hosted; run once, hosted wins)
    seen = {}
    for p, d in out:
        if p not in seen or d == "hosted":
            seen[p] = d
    return sorted(seen.items())


def _e2e_task(proto: str, direction: str, ws: Workspace) -> Task:
    plug = PLUGIN.get(proto, proto)
    install = INSTALL.get(proto, "")
    parts = [
        "set -euo pipefail",
        # 1) the plugin's own single-protocol registry
        f"git clone --depth 1 --quiet https://github.com/easydev-org/easy-registry-{plug}.git /tmp/plugin",
        "( cd /tmp/plugin && CGO_ENABLED=0 go build -o /tmp/registry ./cmd/registry )",
    ]
    # 2) install just this protocol's client (apt / official), if needed
    if install.strip() and install.strip() != "true":
        parts.append(install)
    # 3) start the single-protocol registry
    parts += [
        "mkdir -p /tmp/data",
        "EASY_REGISTRY_DEBUG=1 /tmp/registry -listen 0.0.0.0:8080 -data /tmp/data "
        "-self-base http://127.0.0.1:8080 >/tmp/registry.log 2>&1 &",
        "for i in $(seq 1 120); do curl -fsS --noproxy '*' http://127.0.0.1:8080/healthz >/dev/null 2>&1 && break; sleep 0.5; done",
        "export EASYBLOBS_ORIGIN=http://127.0.0.1:8080 EASYBLOBS_DATA=/tmp/data",
    ]
    # 4) the real client
    if direction == "hosted":
        parts.append("git clone --depth 1 --quiet https://github.com/easydev-org/easyblobs-test /tmp/fixtures")
        parts.append("export E2E_FIXTURES=/tmp/fixtures")
    parts.append(f"E2E_DIRECTION={direction} sh -x e2e/ci-run.sh {proto}")
    shell = "\n".join(parts) + "\n"
    return Task(name="e2e-" + proto, os="ubuntu-latest", upload=ws,
                jobs=(Job(name="e2e-" + proto, kind="shell", timeout=3600,
                          env={"CGO_ENABLED": "0"}, shell=shell),))


def tasks() -> list[Task]:
    ws = _ws()

    def sh(name: str, cmd: str, *, env=None, timeout=1800) -> Task:
        return Task(name=name, os="ubuntu-latest", upload=ws,
                    jobs=(Job(name=name, kind="shell",
                              env=env or {"CGO_ENABLED": "0"}, timeout=timeout,
                              shell="set -euo pipefail\n" + cmd),))

    gen = sh("gen",
             "cd cmd && go run ./genplugins ../\ncd ..\n"
             "git diff --exit-code -- cmd/adapters/adapters.go "
             "|| (echo '::error::adapters.go stale — run go generate ./... and commit'; exit 1)")
    build = sh("build", "cd cmd && go build -o /tmp/registry .")
    vet = sh("vet", "go vet ./core/... && cd cmd && go vet ./...")
    test = sh("test", "go test ./core/...")
    core = sh("core", "go test -race ./core/...", env={"CGO_ENABLED": "1"}, timeout=2400)
    out = [gen, build, vet, test, core]
    for proto, direction in _matrix():
        if proto in NO_PLUGIN:
            continue  # no standalone plugin repo; e2e would clone a nonexistent repo
        out.append(_e2e_task(proto, direction, ws))
    return out


def build_plan() -> Plan:
    plan = Plan()
    ts = tasks()
    for t in ts:
        plan.add(t)
    e2e = [t.name for t in ts if t.name.startswith("e2e-")]
    plan.preset("gates", ["gen", "build", "vet", "test", "core"])
    plan.preset("all", ["gen", "build", "vet", "test", "core"] + e2e)
    plan.preset("quick", ["gen", "build"])
    for proto, _ in _matrix():
        if proto in NO_PLUGIN:
            continue
        plan.preset(proto, ["e2e-" + proto])
    return plan


async def main() -> int:
    async with AsyncOrchestrator.from_env() as o:
        results = await build_plan().run(o)
    ok = True
    for name, tr in results.items():
        state = "SKIPPED" if tr.skipped else ("ok" if tr.ok else "FAILED")
        print("  %-16s %s %s" % (name, state, tr.error[:70]))
        ok = ok and tr.ok
        if not tr.ok and not tr.skipped:
            for jn, jr in tr.jobs.items():
                if not jr.ok:
                    print("    --- %s (error=%r) ---" % (jn, jr.error))
                    for ln in (jr.result.output if jr.result else [])[-40:]:
                        print("      " + ln)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
