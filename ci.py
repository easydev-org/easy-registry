#!/usr/bin/env python3
"""easy-registry (assembly) — CI as one Python Plan (gharunner Tasks).

This repo is the CORE + the ASSEMBLY. The protocols live in their own repos; the
server here is built by DECLARING them in plugins.toml and pulling their tagged
modules. So the gate checks:

    gen     `go generate` reproduces cmd/adapters/adapters.go byte-for-byte —
            the generated file is committed, and a stale one means plugins.toml
            and the build have drifted.
    build   go build ./cmd (pulls the declared plugin modules)
    vet     go vet core + cmd
    test    go test core
    core    core's tests under -race

Presets: all (gen+build+vet+test+core), quick (gen+build).
"""
from __future__ import annotations

import asyncio

from gharunner import AsyncOrchestrator, Workspace
from gharunner.plan import Job, Plan, Task

_EXCLUDE = ["**/.git/**", "**/node_modules/**", "**/__pycache__/**", "**/*.db",
            "**/*.tar", "**/dist/**", "**/.gha/**"]


def _ws() -> Workspace:
    return Workspace.from_dir(".", include=["**/*"], exclude=_EXCLUDE)


def tasks() -> list[Task]:
    ws = _ws()

    def sh(name: str, cmd: str, *, env=None, timeout=1800) -> Task:
        return Task(name=name, os="ubuntu-latest", upload=ws,
                    jobs=(Job(name=name, kind="shell",
                              env=env or {"CGO_ENABLED": "0"}, timeout=timeout,
                              shell="set -euo pipefail\n" + cmd),))

    # gen: regenerate adapters.go from plugins.toml and FAIL if it differs from what
    # is committed (the generated file must stay in sync with the manifest).
    gen = sh("gen",
             "cd cmd && go run ./genplugins ../\n"
             "cd ..\n"
             "git diff --exit-code -- cmd/adapters/adapters.go "
             "|| (echo '::error::cmd/adapters/adapters.go is stale — run go generate ./... and commit'; exit 1)\n",
             env={"CGO_ENABLED": "0"})
    build = sh("build", "cd cmd && go build -o /tmp/registry .")
    vet = sh("vet", "go vet ./core/... && cd cmd && go vet ./...")
    test = sh("test", "go test ./core/...")
    core = sh("core", "go test -race ./core/...", env={"CGO_ENABLED": "1"}, timeout=2400)
    return [gen, build, vet, test, core]


def build_plan() -> Plan:
    plan = Plan()
    for t in tasks():
        plan.add(t)
    plan.preset("all", ["gen", "build", "vet", "test", "core"])
    plan.preset("quick", ["gen", "build"])
    return plan


async def main() -> int:
    async with AsyncOrchestrator.from_env() as o:
        results = await build_plan().run(o)
    ok = True
    for name, tr in results.items():
        state = "SKIPPED" if tr.skipped else ("ok" if tr.ok else "FAILED")
        print("  %-8s %s %s" % (name, state, tr.error[:80]))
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
