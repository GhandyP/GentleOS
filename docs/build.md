# Build Debian Gentle

The first build target is a complete `amd64` Debian 13 Live ISO. The build environment is separate from the VM that will eventually boot the image. Do not use the interrupted reference guest as a build root.

## Current state

- `auto/config` selects Debian `trixie`, an `amd64` hybrid ISO, ordinary updates and security updates. The initial image does not include a disk installer.
- `config/package-lists/base.list.chroot` explicitly adds the CA bundle for HTTPS. This is not the complete distro package inventory.
- A local test captures the arguments to `lb` without running it: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests`. A real invocation of Debian's `live-build` has not been observed yet.

## Before building the first candidate

1. Prepare an isolated Debian 13 build environment with `live-build`. The host has QEMU and Docker's CLI, but no `lb`; two daemon probes did not complete and Docker is not qualified as the build environment. Do not use a privileged host container as a substitute for isolation. A Debian cloud checksum was available, but the tested signature endpoint returned 404. A separate disposable build guest is now being prepared from the previously signature-verified Debian 13.8.0 netinst ISO; only the guest will install `live-build`. The older reference VM remains untouched.
2. Confirm the graphical session and stage the verified, pinned Gentle stack. `scripts/build-iso` calls `scripts/verify-gentle-artifacts --check-staged` before invoking `lb config` and `lb build`. The verifier must validate the actual staged contents; it is not implemented yet, so the entry point deliberately refuses the real build. See [candidate provenance](gentle-artifacts.md).
3. For the complete build, retain the ISO and SHA-256, Debian and Gentle version manifests, build duration and logs. Treat them as generated outputs, not Git sources. Run system acceptance against that exact ISO.
