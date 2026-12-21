# Build Debian Gentle

The first build target is a complete `amd64` Debian 13 Live ISO. The build environment is separate from the VM that will eventually boot the image. Do not use the interrupted reference guest as a build root.

## Qualified builder image

A disposable Docker container `gentle-builder:latest` was built from `debian:13` with `live-build` (`1:20250505+deb13u1`), `debootstrap` (`1.0.141`), `xorriso`, `python3` and CA certificates. A dry `lb config` accepted `auto/config`. The QEMU guest builder path was not completed: its installer exceeded the time bound.

## Current state

- `auto/config` selects Debian `trixie`, an `amd64` hybrid ISO, ordinary updates and security updates. The initial image does not include a disk installer.
- `config/package-lists/base.list.chroot` explicitly adds the CA bundle for HTTPS. This is not the complete distro package inventory.
- A local test captures the arguments to `lb` without running it: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests`. A real invocation of Debian's `live-build` has not been observed yet.

## Before building the first candidate

1. Stage the verified Gentle payload into the build tree (`scripts/stage-gentle-native`, `scripts/stage-gentle-shell`, then `scripts/stage-node-npm` for the npm CLI bundled in the locked Node archive), then run `scripts/build-iso` from the isolated builder image as root with the workspace bind-mounted. Do not install `live-build` on the host.
2. `scripts/build-iso` calls `scripts/verify-gentle-artifacts --check-staged` before invoking `lb config` and `lb build`; see [candidate provenance](gentle-artifacts.md) and [shell staging](shell-staging.md).
3. For the complete build, retain the ISO and SHA-256, Debian and Gentle version manifests, build duration and logs. Treat them as generated outputs, not Git sources. Run system acceptance against that exact ISO.

## One-command build (T10)

From a clean Git worktree (`git status` must be empty), build both deliverables and record provenance, SBOM, checksums and logs:

```sh
scripts/build-all dist/<name>
```

The output directory must not exist. The command verifies the staged Gentle payload, builds the hybrid ISO in the disposable non-privileged builder container from read-only allowlisted sources into separate output, moves the ISO, builds the Docker runtime image with npm, exports the loadable Docker archive, runs a non-root container smoke check, generates `SBOM.json`, `build-metadata.json` and `SHA256SUMS`, and preserves the ISO/Docker logs and component manifests. The builder container uses only `SYS_ADMIN` (plus unconfined seccomp for mounts), mounts sources read-only and writes only to the separate output directory; it shares no writable cache. Pending checks are recorded explicitly in `build-metadata.json`.
