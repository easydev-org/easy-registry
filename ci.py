#!/usr/bin/env python3
"""easy-registry — CI as one Python Plan (gharunner Tasks; no YAML matrix).

easy-registry is a Go WORKSPACE of one module per protocol (npm, pypi, maven, oci,
...). The point of the split is that EACH PROTOCOL IS AN INDEPENDENT PLUGIN: it
must build and test on its own (GOWORK=off), not only inside the workspace. So
the gate is one Task PER PROTOCOL MODULE — they run in parallel, and a broken
protocol is isolated to its own red task instead of failing everything.

Tasks:

    build   the whole workspace builds (go build, all modules)
    vet     go vet, all modules (workspace)
    test    go test, all modules (workspace) — the integration cross-check
    <mod>   ONE protocol/module, standalone: cd <mod> && GOWORK=off go test ./...
            (one Task per module: apk, npm, oci, pypi, cargo, ... core, targets)

Presets:

    all      build + vet + test + every per-module Task
    quick    build + vet
    <mod>    a single module's standalone Task (e.g. npm)
"""
from __future__ import annotations

import asyncio
import os

from gharunner import AsyncOrchestrator, Workspace
from gharunner.plan import Job, Plan, Task

# The whole tree (minus VCS/build junk) is shipped to each child runner; a child is
# a bare runner that does not have this repo. Every module + go.work must arrive so
# GOWORK=off still finds the replace targets under ../.
_EXCLUDE = ["**/.git/**", "**/node_modules/**", "**/__pycache__/**", "**/*.db",
            "**/*.tar", "**/dist/**", "**/.gha/**"]


def _workspace() -> Workspace:
    return Workspace.from_dir(".", include=["**/*"], exclude=_EXCLUDE)


def _modules() -> list[str]:
    """The module dirs from go.work (one per protocol + core/targets/cmd/s3blob)."""
    out = []
    with open("go.work") as f:
        for line in f:
            s = line.strip()
            if s.startswith("./"):
                out.append(s[2:].rstrip("/"))
    return out


def _ws_args(mods: list[str]) -> str:
    # `./...` at the workspace ROOT does not work (root is not a module); name the
    # modules explicitly: "./npm/... ./pypi/..." etc.
    return " ".join("./%s/..." % m for m in mods)


def tasks() -> list[Task]:
    ws = _workspace()
    env = {"CGO_ENABLED": "0"}
    mods = _modules()
    allargs = _ws_args(mods)

    build = Task(name="build", os="ubuntu-latest", upload=ws,
                 jobs=(Job(name="go-build", kind="shell", env=env,
                           shell="set -euo pipefail\ngo build %s" % allargs),))
    vet = Task(name="vet", os="ubuntu-latest", upload=ws,
               jobs=(Job(name="go-vet", kind="shell", env=env,
                         shell="set -euo pipefail\ngo vet %s" % allargs),))
    test = Task(name="test", os="ubuntu-latest", upload=ws,
                jobs=(Job(name="go-test", kind="shell", env=env, timeout=2400,
                          shell="set -euo pipefail\ngo test %s" % allargs),))

    tasks_out = [build, vet, test]
    # One standalone Task PER MODULE: proves each plugin builds/tests alone.
    for m in mods:
        tasks_out.append(Task(
            name=m, os="ubuntu-latest", upload=ws,
            jobs=(Job(name="standalone-%s" % m, kind="shell", env=env, timeout=1800,
                      shell=("set -euo pipefail\n"
                             "cd %s\n"
                             "GOWORK=off go build ./...\n"
                             "GOWORK=off go test ./...\n" % m)),))
    )
    return tasks_out


def build_plan() -> Plan:
    plan = Plan()
    for t in tasks():
        plan.add(t)
    mods = _modules()
    plan.preset("all", ["build", "vet", "test"] + mods)
    plan.preset("quick", ["build", "vet"])
    for m in mods:
        plan.preset(m, [m])
    return plan


async def main() -> int:
    plan = build_plan()
    print("modules:", _modules())
    print("presets:", sorted(plan.presets))
    async with AsyncOrchestrator.from_env() as o:
        results = await plan.run(o)
    ok = True
    for name, tr in results.items():
        state = "SKIPPED" if tr.skipped else ("ok" if tr.ok else "FAILED")
        print("  %-10s %s %s" % (name, state, tr.error[:80]))
        ok = ok and tr.ok
        if not tr.ok and not tr.skipped:
            for jn, jr in tr.jobs.items():
                if jr.ok:
                    continue
                print("    --- %s (error=%r) ---" % (jn, jr.error))
                for ln in (jr.result.output if jr.result else [])[-40:]:
                    print("      " + ln)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
