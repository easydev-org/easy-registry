// easy-registry (assembly) — THE one orchestration file (TypeScript, easy-action-engine).
//
// `.github/workflows/ci.yml` hands this folder to gha-runner's orchestrate.yml, which runs this file
// via tsx; `runIfOrchestrated()` drives it through orchd on a real run. There is no matrix and no
// per-step YAML: the guests below are generated from e2e/ci-matrix.tsv (the single source of truth),
// one guest per (protocol, direction), plus the repo gates.
//
// TWO kinds of guest:
//
//   gates (this repo):
//     gen    regenerate cmd/adapters/adapters.go from plugins.toml; FAIL if stale
//     build  go build ./cmd (pulls the declared plugin modules)
//     vet    go vet core + cmd
//     test   go test core
//     core   go test -race core
//
//   e2e-<proto>[-hosted] (real client against the plugin's OWN single-protocol registry):
//     For every protocol in e2e/ci-matrix.tsv, one guest that
//       1. clones the plugin repo that serves it and builds its cmd/registry,
//       2. installs ONLY that protocol's client toolchain (apt / official — no easy-setup/nix),
//       3. starts the single-protocol registry and drives the REAL client via e2e/ci-run.sh.
//     EVERY protocol gets a PULL guest (fetch through the mount); protocols marked `hosted` ALSO get a
//     HOSTED guest (publish an artefact and read it back). Distro protocols (apk/arch/debian/rpm) build
//     the registry on the host, then run the suite INSIDE `docker run --network host <image>`.
//
// Presets: all (gates + every e2e), gates, quick, and <proto> (that protocol's pull+hosted guests).
import { readFileSync } from "node:fs";
import path from "node:path";
import { plan, core, runIfOrchestrated } from "easy-action-engine";
import type { Plan } from "easy-action-engine";

const REPO = "easydev-org/easy-registry";
const REF = "main";
const E2E_REPO = "easydev-org/easyblobs-test";

// protocol -> plugin repo that provides it. Mirror rows reuse a base plugin; every other protocol
// (including the ten plain-HTTP trees and `swift`) has its own single-protocol plugin repo.
const PLUGIN: Record<string, string> = {
  google: "maven", gradle: "maven", clojars: "maven", spring: "maven", jitpack: "maven",
  jsrnpm: "npm",
};

// protocol -> extra shell to install its CLIENT (apt / official). Mirrors the `tools` column.
const INSTALL: Record<string, string> = {
  helm: "curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash",
  bazel: "sudo apt-get update -qq && sudo apt-get install -y -qq bazel-bootstrap || true",
  cran: "sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq r-base-core",
  cpan: "sudo apt-get update -qq && sudo apt-get install -y -qq perl libdbi-perl cpanminus",
  hackage: "sudo apt-get update -qq && sudo apt-get install -y -qq ghc cabal-install",
  stackage: "sudo apt-get update -qq && sudo apt-get install -y -qq ghc cabal-install",
  opam: "sudo apt-get update -qq && sudo apt-get install -y -qq opam bubblewrap",
  luarocks: "sudo apt-get update -qq && sudo apt-get install -y -qq lua5.4 luarocks wget",
  juliapkg: "curl -fsSL https://install.julialang.org | sh -s -- -y --default-channel release && echo \"$HOME/.juliaup/bin\" >> $GITHUB_PATH",
  jenkins: "sudo apt-get update -qq && sudo apt-get install -y -qq default-jre-headless",
  conda: "curl -fsSL https://micro.mamba.pm/api/micromamba/linux-64/latest | sudo tar -xj -C /usr/local/bin --strip-components=1 bin/micromamba",
  protobuf: "sudo bash -c 'BIN=/usr/local/bin; curl -fsSL https://github.com/bufbuild/buf/releases/latest/download/buf-Linux-x86_64 -o $BIN/buf; chmod +x $BIN/buf'",
  oci: "curl -fsSL https://github.com/lework/skopeo-binary/releases/latest/download/skopeo-linux-amd64 -o /tmp/skopeo && sudo install -m755 /tmp/skopeo /usr/local/bin/skopeo",
  nix: "sh <(curl -fsSL https://install.determinate.systems/nix) install --no-daemon --no-confirm 2>/dev/null || (curl -fsSL https://nixos.org/nix/install | sh -s -- --no-daemon) && echo \"/nix/var/nix/profiles/default/bin\" >> $GITHUB_PATH",
  jsrnpm: "curl -fsSL https://deno.land/install.sh | sh && echo \"$HOME/.deno/bin\" >> $GITHUB_PATH",
  ivy: "sudo apt-get update -qq && sudo apt-get install -y -qq default-jre-headless && curl -fsSL https://raw.githubusercontent.com/coursier/launchers/main/cs -o /tmp/cs && chmod +x /tmp/cs && sudo mv /tmp/cs /usr/local/bin/cs",
  composer: "sudo apt-get update -qq && sudo apt-get install -y -qq php-cli php-zip unzip && curl -fsSL https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer",
  hex: "sudo apt-get update -qq && sudo apt-get install -y -qq elixir erlang",
  pub: "sudo apt-get update -qq && sudo apt-get install -y -qq apt-transport-https && curl -fsSL https://dl-ssl.google.com/linux/linux_signing_key.pub | sudo gpg --dearmor -o /usr/share/keyrings/dart.gpg && echo 'deb [signed-by=/usr/share/keyrings/dart.gpg] https://storage.googleapis.com/download.dartlang.org/linux/debian stable main' | sudo tee /etc/apt/sources.list.d/dart.list && sudo apt-get update -qq && sudo apt-get install -y -qq dart",
  conan: "python3 -m pip install --quiet conan",
  gitlfs: "sudo apt-get update -qq && sudo apt-get install -y -qq git-lfs && git lfs install",
  swift: "sudo apt-get update -qq && sudo apt-get install -y -qq binutils git gnupg2 libc6-dev libcurl4-openssl-dev libedit2 libgcc-13-dev libncurses-dev libpython3-dev libsqlite3-0 libstdc++-13-dev libxml2-dev libz3-dev pkg-config tzdata zlib1g-dev curl && mkdir -p /usr/share/keyrings && curl -fsSL https://swift.org/keys/all-keys.asc | gpg --dearmor -o /usr/share/keyrings/swift-archive-keyring.gpg && echo 'deb [signed-by=/usr/share/keyrings/swift-archive-keyring.gpg] https://download.swift.org/swift-6.4.2-release/ubuntu2404 swift-6.4.2-release main' | sudo tee /etc/apt/sources.list.d/swift.list >/dev/null && sudo apt-get update -qq && sudo apt-get install -y -qq swift-6.4.2-RELEASE || (echo 'swift.org apt unavailable; falling back to official tarball' && curl -fsSL https://download.swift.org/swift-6.4.2-release/ubuntu2404/swift-6.4.2-RELEASE/swift-6.4.2-RELEASE-ubuntu24.04.tar.gz | tar -xz -C /opt && echo 'export PATH=/opt/swift-6.4.2-RELEASE-ubuntu24.04/usr/bin:$PATH' >> $GITHUB_ENV)",
};

// (protocol, runner, direction) from e2e/ci-matrix.tsv — the single source of truth. Read directly
// (genmatrix --app drops the direction); the wire direction is 'pull' for pull-only, else hosted/build.
function matrix(): Array<{ proto: string; runner: string; direction: string }> {
  const file = path.resolve(process.cwd(), "e2e/ci-matrix.tsv");
  const rows: Array<{ proto: string; runner: string; direction: string }> = [];
  for (const raw of readFileSync(file, "utf8").split("\n")) {
    const line = raw.split("#", 1)[0].trim();
    if (!line) continue;
    const parts = line.split("\t");
    const proto = (parts[0] ?? "").trim();
    const runner = (parts[1] ?? "").trim();
    let direction = (parts[2] ?? "").trim() || "pull-only";
    direction = ({ "pull-only": "pull", "build-only": "build" } as Record<string, string>)[direction] ?? direction;
    if (proto && runner) rows.push({ proto, runner, direction });
  }
  rows.sort((a, b) => a.proto.localeCompare(b.proto));
  return rows;
}

// Build the shell for one e2e guest. `plug` may differ from `proto` (mirror rows), and `direction`
// is the forced pull/hosted for this guest. Distro rows run inside their image; the rest on the host.
function e2eShell(proto: string, runner: string, direction: string): string {
  const plug = PLUGIN[proto] ?? proto;
  const install = INSTALL[proto] ?? "";
  const pluginClone = `git clone --depth 1 --quiet https://github.com/easydev-org/easy-registry-${plug}.git /tmp/plugin`;

  if (runner.startsWith("container:")) {
    const image = runner.slice("container:".length).trim();
    let bootstrap: string;
    if (image.startsWith("alpine")) bootstrap = "apk add --no-cache curl bash tar >/dev/null";
    else if (image.startsWith("archlinux")) bootstrap = "pacman -Sy --noconfirm --needed curl bash tar fakeroot >/dev/null";
    else if (image.startsWith("fedora")) bootstrap = "dnf install -y -q curl bash tar >/dev/null";
    else bootstrap = "apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl bash tar >/dev/null";
    return [
      "set -euo pipefail",
      pluginClone,
      "( cd /tmp/plugin && CGO_ENABLED=0 GOOS=linux go build -o /tmp/registry ./cmd/registry )",
      "chmod +x /tmp/registry",
      "mkdir -p /tmp/data",
      `git clone --depth 1 --quiet https://github.com/${E2E_REPO} /tmp/fixtures || true`,
      "docker run --rm --network host -v /tmp/registry:/usr/local/bin/registry:ro -v \"$PWD\":\"$PWD\" -w \"$PWD\" -v /tmp/data:/tmp/data -v /tmp/fixtures:/tmp/fixtures:ro " +
        `-e E2E_DIRECTION=${direction} -e E2E_FIXTURES=/tmp/fixtures -e EASYBLOBS_ORIGIN=http://127.0.0.1:8080 -e EASYBLOBS_DATA=/tmp/data ${image} sh -c '${bootstrap}; ` +
        "registry -listen 127.0.0.1:8080 -data /tmp/data -self-base http://127.0.0.1:8080 >/tmp/registry.log 2>&1 & " +
        "for i in $(seq 1 120); do curl -fsS http://127.0.0.1:8080/healthz >/dev/null 2>&1 && break; sleep 0.5; done; " +
        `sh -x e2e/ci-run.sh ${proto}'`,
    ].join("\n");
  }

  const parts = [
    "set -euo pipefail",
    "export CGO_ENABLED=0",
    pluginClone,
    "( cd /tmp/plugin && CGO_ENABLED=0 go build -o /tmp/registry ./cmd/registry )",
  ];
  if (install.trim()) parts.push(install);
  parts.push(
    "mkdir -p /tmp/data",
    "EASY_REGISTRY_DEBUG=1 /tmp/registry -listen 0.0.0.0:8080 -data /tmp/data -self-base http://127.0.0.1:8080 >/tmp/registry.log 2>&1 &",
    "for i in $(seq 1 120); do curl -fsS --noproxy '*' http://127.0.0.1:8080/healthz >/dev/null 2>&1 && break; sleep 0.5; done",
    "export EASYBLOBS_ORIGIN=http://127.0.0.1:8080 EASYBLOBS_DATA=/tmp/data",
  );
  if (direction === "hosted") {
    parts.push(`git clone --depth 1 --quiet https://github.com/${E2E_REPO} /tmp/fixtures`);
    parts.push("export E2E_FIXTURES=/tmp/fixtures");
  }
  parts.push(`E2E_DIRECTION=${direction} sh -x e2e/ci-run.sh ${proto}`);
  return parts.join("\n");
}

// ---- gates: a single shell step per guest, after checkout ----
function gateGuest(p: Plan, name: string, run: string, env: string): void {
  p.guest(name)
    .build()
      .step(core.checkout({ repo: REPO, ref: REF }))
      .step(core.sh({ run: `${env}\nset -euo pipefail\n${run}` }));
}

const p = plan("easy-registry");

const GO = "export CGO_ENABLED=0";
gateGuest(p, "gen",
  "cd cmd && go run ./genplugins ../\ncd ..\ngit diff --exit-code -- cmd/adapters/adapters.go || (echo '::error::adapters.go stale — run go generate ./... and commit'; exit 1)",
  GO);
gateGuest(p, "build", "cd cmd && go build -o /tmp/registry .", GO);
gateGuest(p, "vet", "go vet ./core/... && cd cmd && go vet ./...", GO);
gateGuest(p, "test", "go test ./core/...", GO);
gateGuest(p, "core", "go test -race ./core/...", "export CGO_ENABLED=1");

// ---- e2e guests from the matrix ----
//   pull for EVERY protocol; hosted as well when the row says it can publish; distro rows keep their
//   single container guest. Names must be unique, so a hosted guest is "<proto>-hosted".
const rows = matrix();
const protoGuests: Record<string, string[]> = {};
for (const { proto, runner, direction } of rows) {
  const guests = (protoGuests[proto] ??= []);
  if (runner.startsWith("container:")) {
    p.guest(`e2e-${proto}`)
      .build()
        .step(core.checkout({ repo: REPO, ref: REF }))
        .step(core.sh({ run: e2eShell(proto, runner, direction) }));
    guests.push(`e2e-${proto}`);
    continue;
  }
  // pull for everyone
  p.guest(`e2e-${proto}`)
    .build()
      .step(core.checkout({ repo: REPO, ref: REF }))
      .step(core.sh({ run: e2eShell(proto, runner, "pull") }));
  guests.push(`e2e-${proto}`);
  // hosted as well, when the protocol can publish
  if (direction === "hosted") {
    p.guest(`e2e-${proto}-hosted`)
      .build()
        .step(core.checkout({ repo: REPO, ref: REF }))
        .step(core.sh({ run: e2eShell(proto, runner, "hosted") }));
    guests.push(`e2e-${proto}-hosted`);
  }
}

const allE2E = rows.flatMap(({ proto }) => protoGuests[proto] ?? []);
p.preset("gates", ["gen", "build", "vet", "test", "core"]);
p.preset("all", ["gen", "build", "vet", "test", "core", ...allE2E]);
p.preset("quick", ["gen", "build"]);
for (const { proto } of rows) p.preset(proto, protoGuests[proto] ?? []);

export default p;

// Cap concurrent child runners so a large plan (79 guests) drains in WAVES instead of stampeding the
// GitHub runner quota. Without this, all independent guests are spawned at once and they queue past
// the ready timeout (easy-action-engine issue #18). 4 keeps us comfortably under the quota; override
// with EAE_MAX_RUNNERS if the account has more.
process.env.EAE_MAX_RUNNERS = process.env.EAE_MAX_RUNNERS || "4";
await runIfOrchestrated(p);
