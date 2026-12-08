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
      1. clones the plugin repo that serves it and builds its cmd/registry,
      2. installs ONLY that protocol's client toolchain (apt / official installer —
         no easy-setup/nix),
      3. starts the single-protocol registry and drives the REAL client via
         e2e/ci-run.sh.
    GitHub's ubuntu runner already has node/python/go/java/ruby/php/dotnet/rust/helm;
    the shell adds whatever else a protocol needs (swift comes from the official
    swift.org apt repo, not a nix closure).

  DISTRO protocols (apk/arch/debian/rpm) need their own userland: apk exists only
    on Alpine, apt must exercise Debian's own archive layout, dnf Fedora's repomd.
    Those Tasks build the registry statically on the host, then run the suite
    INSIDE `docker run --network host <image>` so the real package manager runs
    against the mount. (These need Docker, which ubuntu-latest has.)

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

# protocol -> plugin repo that provides it.
#   mirror rows reuse a base plugin. Every other protocol (including the ten
#   plain-HTTP trees and `swift`) has its own single-protocol plugin repo, so no
#   mapping is needed here.
PLUGIN = {
    # maven-layout mirrors
    "google": "maven", "gradle": "maven", "clojars": "maven", "spring": "maven",
    "jitpack": "maven",
    # npm-compat
    "jsrnpm": "npm",
}

# Protocol -> extra shell to install its CLIENT (apt / official). Everything not
# listed is either preinstalled on the ubuntu runner or its suite uses curl.
# Mirrors the `tools` column in e2e/ci-matrix.tsv; no easy-setup, no nix closure.
INSTALL = {
    "helm": "curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash",
    "bazel": "sudo apt-get update -qq && sudo apt-get install -y -qq bazel-bootstrap || true",
    # plain-HTTP package-tree clients (the httpcache plugin's protocols)
    "cran": ("sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive "
             "apt-get install -y -qq r-base-core"),
    "cpan": ("sudo apt-get update -qq && sudo apt-get install -y -qq perl libdbi-perl "
             "cpanminus"),
    "hackage": ("sudo apt-get update -qq && sudo apt-get install -y -qq ghc cabal-install"),
    "stackage": ("sudo apt-get update -qq && sudo apt-get install -y -qq ghc cabal-install"),
    "opam": ("sudo apt-get update -qq && sudo apt-get install -y -qq opam bubblewrap"),
    "luarocks": ("sudo apt-get update -qq && sudo apt-get install -y -qq lua5.4 luarocks wget"),
    "juliapkg": ("curl -fsSL https://install.julialang.org | sh -s -- -y --default-channel release && "
                 "echo \"$HOME/.juliaup/bin\" >> $GITHUB_PATH"),
    "jenkins": "sudo apt-get update -qq && sudo apt-get install -y -qq default-jre-headless",
    # standalone-tool clients
    "conda": ("curl -fsSL https://micro.mamba.pm/api/micromamba/linux-64/latest | "
              "sudo tar -xj -C /usr/local/bin --strip-components=1 bin/micromamba"),
    "protobuf": ("sudo bash -c 'BIN=/usr/local/bin; TMP=$(mktemp -d); "
                 "curl -fsSL https://github.com/bufbuild/buf/releases/latest/download/buf-Linux-x86_64 -o $BIN/buf; "
                 "chmod +x $BIN/buf'"),
    "oci": ("curl -fsSL https://github.com/lework/skopeo-binary/releases/latest/download/"
            "skopeo-linux-amd64 -o /tmp/skopeo && sudo install -m755 /tmp/skopeo /usr/local/bin/skopeo"),
    "nix": ("sh <(curl -fsSL https://install.determinate.systems/nix) install --no-daemon "
            "--no-confirm 2>/dev/null || (curl -fsSL https://nixos.org/nix/install | sh -s -- --no-daemon) && "
            "echo \"/nix/var/nix/profiles/default/bin\" >> $GITHUB_PATH"),
    "jsrnpm": ("curl -fsSL https://deno.land/install.sh | sh && echo \"$HOME/.deno/bin\" >> $GITHUB_PATH"),
    "ivy": "sudo apt-get update -qq && sudo apt-get install -y -qq default-jre-headless && echo 'sbt via coursier' && curl -fsSL https://raw.githubusercontent.com/coursier/launchers/main/cs -o /tmp/cs && chmod +x /tmp/cs && sudo mv /tmp/cs /usr/local/bin/cs",
    "composer": ("sudo apt-get update -qq && sudo apt-get install -y -qq php-cli php-zip unzip && "
                 "curl -fsSL https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer"),
    "hex": ("sudo apt-get update -qq && sudo apt-get install -y -qq elixir erlang"),
    "pub": ("sudo apt-get update -qq && sudo apt-get install -y -qq apt-transport-https && "
            "curl -fsSL https://dl-ssl.google.com/linux/linux_signing_key.pub | sudo gpg --dearmor -o /usr/share/keyrings/dart.gpg && "
            "echo 'deb [signed-by=/usr/share/keyrings/dart.gpg] https://storage.googleapis.com/download.dartlang.org/linux/debian stable main' | sudo tee /etc/apt/sources.list.d/dart.list && "
            "sudo apt-get update -qq && sudo apt-get install -y -qq dart"),
    "conan": "python3 -m pip install --quiet conan",
    "gitlfs": "sudo apt-get update -qq && sudo apt-get install -y -qq git-lfs && git lfs install",
    # swift from the OFFICIAL swift.org apt repo (not nix/easy-setup).
    "swift": ("sudo apt-get update -qq && sudo apt-get install -y -qq binutils git gnupg2 "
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
}


def _ws() -> Workspace:
    return Workspace.from_dir(".", include=["**/*"], exclude=_EXCLUDE)


def _matrix() -> list[tuple[str, str, str]]:
    """(protocol, runner, direction) rows from e2e/ci-matrix.tsv — the single
    source of truth. Read directly (genmatrix --app drops the direction column);
    the wire direction is 'pull' for pull-only and 'hosted'/'build' otherwise."""
    out: list[tuple[str, str, str]] = []
    with open("e2e/ci-matrix.tsv", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            parts = line.split("\t")
            proto, runner = parts[0].strip(), parts[1].strip()
            direction = parts[2].strip() if len(parts) > 2 else "pull-only"
            direction = {"pull-only": "pull", "build-only": "build"}.get(direction, direction)
            out.append((proto, runner, direction))
    return sorted(out)


def _e2e_task(proto: str, runner: str, direction: str, ws: Workspace,
              *, force_direction: str = "") -> Task:
    plug = PLUGIN.get(proto, proto)
    install = INSTALL.get(proto, "")
    direction = force_direction or direction
    # When a protocol is emitted for BOTH directions (pull + hosted), the task
    # names must differ or the plan would have duplicate names.
    name = "e2e-" + proto + (("-" + force_direction) if force_direction else "")

    if runner.startswith("container:"):
        # DISTRO protocol: build the registry statically on the host, then run the
        # suite inside the distro image (real apk/pacman/apt/dnf). The container
        # shares the host network so it reaches the registry on 127.0.0.1.
        image = runner.split(":", 1)[1].strip()
        # Each distro's own package manager bootstraps the tools the suite needs
        # (curl for the readiness sentinel + index probing, bash for ci-run.sh,
        # fakeroot for the arch/debian build steps).
        if image.startswith("alpine"):
            bootstrap = "apk add --no-cache curl bash tar >/dev/null"
        elif image.startswith("archlinux"):
            bootstrap = ("pacman -Sy --noconfirm --needed curl bash tar fakeroot >/dev/null")
        elif image.startswith("fedora"):
            bootstrap = "dnf install -y -q curl bash tar >/dev/null"
        else:  # debian/ubuntu
            bootstrap = ("apt-get update -qq && DEBIAN_FRONTEND=noninteractive "
                         "apt-get install -y -qq curl bash tar >/dev/null")
        parts = [
            "set -euo pipefail",
            f"git clone --depth 1 --quiet https://github.com/easydev-org/easy-registry-{plug}.git /tmp/plugin",
            "( cd /tmp/plugin && CGO_ENABLED=0 GOOS=linux go build -o /tmp/registry ./cmd/registry )",
            "chmod +x /tmp/registry",
            "mkdir -p /tmp/data",
            # fixtures for the hosted direction (plain source trees, readable anywhere)
            "git clone --depth 1 --quiet https://github.com/easydev-org/easyblobs-test /tmp/fixtures || true",
            "docker run --rm --network host "
            "-v /tmp/registry:/usr/local/bin/registry:ro "
            "-v \"$PWD\":\"$PWD\" -w \"$PWD\" "
            "-v /tmp/data:/tmp/data -v /tmp/fixtures:/tmp/fixtures:ro "
            f"-e E2E_DIRECTION={direction} -e E2E_FIXTURES=/tmp/fixtures "
            f"-e EASYBLOBS_ORIGIN=http://127.0.0.1:8080 -e EASYBLOBS_DATA=/tmp/data "
            f"{image} sh -c '{bootstrap}; "
            "registry -listen 127.0.0.1:8080 -data /tmp/data -self-base http://127.0.0.1:8080 >/tmp/registry.log 2>&1 & "
            "for i in $(seq 1 120); do curl -fsS http://127.0.0.1:8080/healthz >/dev/null 2>&1 && break; sleep 0.5; done; "
            "sh -x e2e/ci-run.sh " + proto + "'",
        ]
        return Task(name=name, os="ubuntu-latest", upload=ws,
                    jobs=(Job(name=name, kind="shell", timeout=3600,
                              env={"CGO_ENABLED": "0"}, shell="\n".join(parts) + "\n"),))

    parts = [
        "set -euo pipefail",
        # 1) the plugin's own single-protocol registry
        f"git clone --depth 1 --quiet https://github.com/easydev-org/easy-registry-{plug}.git /tmp/plugin",
        "( cd /tmp/plugin && CGO_ENABLED=0 go build -o /tmp/registry ./cmd/registry )",
    ]
    # 2) install just this protocol's client (apt / official), if needed
    if install.strip():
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
    return Task(name=name, os="ubuntu-latest", upload=ws,
                jobs=(Job(name=name, kind="shell", timeout=3600,
                          env={"CGO_ENABLED": "0"}, shell="\n".join(parts) + "\n"),))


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
    # Mirror the original three e2e job families so a protocol is tested in
    # EVERY direction it can be, not just one:
    #
    #   * EVERY protocol gets a PULL task (a real client fetches from upstream
    #     through the mount). swift/ivy/gitlfs have no upstream registry but
    #     their suites still drive the read surface (metadata / LFS batch / Ivy
    #     pattern) and are in the readonly set, so a pull task is valid for them.
    #   * protocols marked `hosted` ALSO get a HOSTED task (a real client
    #     publishes its own artefact and reads it back).
    #   * distro protocols (container runners) run the direction their row says.
    #
    # Before this, ci.py emitted exactly ONE direction per protocol (the matrix
    # row's), so 32 protocols only ever published and never proved the
    # pull-through that a mirror's whole point is. The old YAML had a separate
    # `clients` (pull) job for every app protocol AND a `hosted` job.
    for proto, runner, direction in _matrix():
        if runner.startswith("container:"):
            # distro: its row already names the direction (hosted here)
            out.append(_e2e_task(proto, runner, direction, ws))
            continue
        # pull for everyone
        out.append(_e2e_task(proto, runner, "pull", ws))
        # hosted as well, when the matrix says the protocol can publish
        if direction == "hosted":
            out.append(_e2e_task(proto, runner, "hosted", ws,
                                 force_direction="hosted"))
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
    # A per-protocol preset selects EVERY task for that protocol: its pull task
    # and, when it can publish, its hosted task too.
    for proto, _, _ in _matrix():
        names = [t.name for t in ts if t.name == "e2e-" + proto
                 or t.name.startswith("e2e-" + proto + "-")]
        plan.preset(proto, names)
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
