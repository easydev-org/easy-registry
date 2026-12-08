# easy-registry

A multi-protocol package + OCI registry, rebuilt for the VM-first platform.

This is the successor to [`easyblobs`](https://github.com/easydev-org/easyblobs). The protocol surface
is the part worth keeping — mirroring npm/PyPI/Maven/OCI, hosting operator-published packages, and
transparently proxying arbitrary HTTP(S) — because none of it depended on Kubernetes. What changes is
the role it plays: in a **VM-first** platform it is the root of trust for **VM images and toolchain
closures**, not a sidecar next to a Forgejo container registry.

## What it is

- **Mirror** public ecosystems (npm, PyPI, Maven, OCI, ...) through a cache.
- **Host** operator-published packages.
- **Proxy / mirror** arbitrary HTTP(S) assets (GitHub releases, distro mirrors, ...).
- **Serve OCI images** that `easy-orchestrator` pulls to boot VMs: guest root filesystems, kernels,
  and prebuilt toolchain closures.

## What changed in this generation

| | easyblobs | **easy-registry** |
|---|---|---|
| Consumers | K8s workloads, Forgejo replacement | **VMs on a host** (boot images, kernels, toolchains) |
| Object storage | S3 / Garage | local CAS by default; **S3 optional** (single host, no cluster) |
| Positioning | "one of three core servers in a gateway" | the **image/toolchain store** the orchestrator trusts |
| Blob transport | multipart upload | **monolithic + resumable over plain HTTP**, because the puller is a host-side script or a booting VM, not a k8s node |

Storage seams are unchanged and deliberately simple:

```sh
# metadata: sqlite (default) | postgres | mysql
EASY_REGISTRY_DB_DRIVER=postgres EASY_REGISTRY_DB_DSN='...'
# blobs: local CAS (default) | s3
EASY_REGISTRY_S3_ENDPOINT=... EASY_REGISTRY_S3_BUCKET=... EASY_REGISTRY_S3_ACCESS_KEY=...
  ./easy-registry --listen :8080 --data ./data --blob-backend=s3
```

## Why a rewrite rather than a rename

`easyblobs` was one of three servers composed behind a Kubernetes gateway, and it shipped a `system`
admin adapter to be mounted into that gateway. A VM-first platform has no gateway and no k8s: it has a
host, a set of VMs, and one registry those VMs pull from. The protocol work carries over; the deployment
and the "three servers in one binary" framing do not.

## Status

Scaffold. The protocol handlers (npm/PyPI/Maven/OCI mirror + hosted + HTTP proxy) and the SQL/CAS store
are carried over from `easyblobs`; the VM-image/toolchain serving path and the host-side puller contract
are being brought up here.

## Related

- [`easy-orchestrator`](https://github.com/easydev-org/easy-orchestrator) — pulls images from here to
  boot and drive VMs on the host.
- [`easy-vcs`](https://github.com/easydev-org/easy-vcs) — the source of truth whose CI runs inside a
  build VM that this registry provisions images for.
