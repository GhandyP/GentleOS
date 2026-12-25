# GentleOS

**A minimal Debian 13 Live system that boots straight into Gentle Shell GPUI — with Gentle AI and Engram ready, and everything else one terminal command away.**

![Status](https://img.shields.io/badge/status-v0.4%20preview-blue)
![Base](https://img.shields.io/badge/base-Debian%2013%20trixie-A80030)
![Arch](https://img.shields.io/badge/arch-amd64-555)
![Session](https://img.shields.io/badge/session-Labwc%20%2B%20GPUI-7c3aed)

---

## What is GentleOS?

GentleOS is a small, single-purpose Linux distribution built around one idea: **Gentle Shell GPUI is the operating interface, not an app on top of a desktop**.

It ships an immutable Debian 13 Live image with only the pieces needed to work with Gentle:

- [Gentle Shell GPUI](https://github.com/Gentleman-Programming/gentle-shell-gpui) as the primary interface
- [Gentle Shell](https://www.npmjs.com/package/gentle-pi) (`gentle-pi`) and Gentle AI
- Engram persistent memory
- Node.js with npm, WebKitGTK and the minimal Wayland session needed to run them

No full desktop, no office suite, no preinstalled extras. If you need another tool, install it from the terminal.

The same verified Gentle stack is also packaged as a **minimal Docker runtime** that opens a native Wayland window on your Linux host without bundling a desktop or asking for host privileges.

### Two delivery formats

| Format | Purpose | State |
|---|---|---|
| **Live ISO** (`amd64`, BIOS + UEFI) | Boot directly into Gentle Shell GPUI on real or virtual hardware | Built and qualified as v8 (`7f3d5da1…`): terminal/agent, browser, Engram across restarts, second window with foot, session admin broker and APT via terminal verified in QEMU |
| **Docker runtime image** | Run Gentle Shell GPUI on an existing Wayland host with a persistent `/data` volume | Image/archive verified; visible window rendered on Sway headless Wayland; missing-display path verified |

Large artifacts are intentionally **not** committed to Git. They are built reproducibly from pinned inputs and published separately with checksums.

---

## What is inside

| Component | Version |
|---|---|
| Debian | 13 `trixie` (`amd64`) |
| Kernel | `6.12.122+deb13-amd64` |
| Gentle Shell GPUI | `0.1.35` |
| Gentle Shell (`gentle-pi`) | `5.2.1` |
| Gentle AI | `5.2.0` |
| Engram | `3.7.2` |
| Node.js | `24.23.0` |
| npm | `11.21.3` |
| Session | `greetd` + Labwc + Wayland |

The staged payload is verified against pinned checksums and a full-tree manifest before any image is assembled. See [artifact qualification](docs/gentle-artifacts.md).

---

## How it works

```mermaid
flowchart LR
    Boot[Debian Live boot] --> Greetd[greetd]
    Greetd -->|Live: verified boot token| GPUI[Gentle Shell GPUI]
    Greetd -->|Installed: PAM login required| GPUI
    GPUI --> Labwc[Labwc · Wayland]
    Labwc --> Windows[Parallel app windows & terminal]
    GPUI --> GentleAI[Gentle AI]
    GPUI --> Engram[Engram memory]
    User[Local console confirmation] --> Admin[gentle-admin broker]
    Admin --> Root[Session-scoped root actions]
    Updates[gentle-update channels] --> Payload[GPUI / runtime / Debian]
```

### Live vs installed

- **Live boot:** starts Labwc and Gentle Shell GPUI automatically as the ordinary `user` account. No graphical login prompt, no passwordless `sudo`, no automatic root.
- **Installed system:** the base greetd configuration always requires PAM authentication before launching the session. Live boot cannot prove installed behaviour; that remains a separate acceptance step (there is no disk installer in the ISO yet).
- **Recovery:** GPUI is supervised with bounded crash restarts, respects a deliberate exit, and leaves a rescue console available on another VT. See [recovery](docs/recovery.md).

### Administration is opt-in and session-scoped

GentleOS starts in **ordinary mode**. Gentle and GPUI run unprivileged.

- Raising the ceiling requires a **local console confirmation** (`CONFIRM` on a virtual terminal), not a GPUI pseudo-terminal.
- `gentle-admin grant once` permits one administrative action and is consumed atomically. From tty2 the prompt works through sudo’s pty; graphical tty7/pseudo-terminals are rejected.
- `gentle-admin grant full` delegates full Linux administration until explicitly revoked or the session ends.
- `gentle-admin revoke` lowers the ceiling and stops managed privileged jobs.
- Logout through greetd drops the grant via PAM; reboot clears `/run`.

Full details and limits: [administration](docs/administration.md).

### Updates are independent

Three channels are kept separate:

- `debian` — APT security updates
- `gpui` — the GPUI executable
- `runtime` — Node, Gentle AI, Engram, Gentle Shell and npm

Gentle bundles are checked against a manifest with SHA-256 digests, paths are allowlisted, and previous files are backed up for `rollback`. User data is never touched. Live media is updated by rebuilding the ISO; Docker is updated by replacing the image and keeping the data volume.

See [updates and rollback](docs/updates.md).

---

## Quick start

### Try the Docker runtime

Requires Docker and an existing Wayland session.

```sh
# Build the runtime image after staging the verified payload
docker build -f container/Dockerfile -t debian-gentle:runtime .

# Launch as your ordinary user against the host Wayland socket
container/launch
```

The launcher mounts only the Wayland socket and a data directory at `/data`, runs as `--user $(id -u):$(id -g)`, and never uses `--privileged` or the Docker socket. Without a Wayland socket, both the launcher and the image entrypoint exit with an actionable error.

See [Docker runtime](docs/docker-runtime.md).

### Download and verify

Prebuilt **v0.4.0-preview (ISO v8)** assets are attached to the [GitHub release](https://github.com/GhandyP/GentleOS/releases/tag/v0.4.0-preview):

- `live-image-amd64.hybrid.iso` — 854,589,440 bytes, SHA-256 `7f3d5da18ccc4ffe060e4d6867933abce0fc2cacd87b0b5eb7ec7ee6e446e1aa`
- `debian-gentle-runtime.tar.gz` — 506,107,966 bytes, SHA-256 `8648189ff3926df115798de3586d929f2025d7401541ee69ad661ae5fce686fa`
- `SHA256SUMS`, `SBOM.json`, `build-metadata.json`, `qemu-report.md` and QEMU evidence screenshots

```sh
sha256sum -c SHA256SUMS
```

The Docker archive loads with `docker load -i debian-gentle-runtime.tar.gz`; see [Docker runtime](docs/docker-runtime.md).

### Build from source

All builds run in a disposable builder container, never on the host package manager.

```sh
# Run the local test suite
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests

# Build the hybrid ISO + loadable Docker archive + SBOM + checksums + logs
scripts/build-all dist/v4
```

`scripts/build-all` requires a clean Git worktree and a new output directory. The ISO builder uses a named container, read-only allowlisted sources, a separate writable output directory and no shared writable cache. If the host restarts mid-build, rerun the same command to resume the existing container.

See [build](docs/build.md) and [isolated builder](scripts/build-iso-isolated).

### Run the ISO

```sh
qemu-system-x86_64 -enable-kvm -machine q35 -cpu host -m 3072 -smp 2 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
  -drive if=pflash,format=raw,file=OVMF_VARS.fd \
  -drive file=dist/v8/live-image-amd64.hybrid.iso,media=cdrom,readonly=on \
  -boot d -device virtio-vga
```

Expected: UEFI boot into Gentle Shell GPUI as `user`, no graphical login, onboarding reports 2 of 4 ready (Node/npm check), `npm --version` works, integrated terminal/agent works, built-in browser opens HTTPS, Engram memory survives an agent/daemon restart, and `sudo -n id` asks for a password. The Labwc rule maximizes only `dev.gentle-shell.gpui`. On tty2, `gentle-admin grant once` works with local `CONFIRM`, and `gentle-update` can verify/apply/rollback a `gpui` bundle through the admin broker. Evidence for the qualified v8 artifact is recorded in the [ODD feature log](odd/tasks/debian-gentle-build-first.md) and [QEMU report](https://github.com/GhandyP/GentleOS/releases/download/v0.4.0-preview/qemu-report.md); generated artifacts stay outside Git.

---

## Current status

GentleOS is in **v0.4 preview / build-first qualification**. Real progress is tracked in [the ODD feature record](odd/tasks/debian-gentle-build-first.md).

| Area | Status |
|---|---|
| Live autologin, no silent sudo, npm, terminal/agent, browser, Engram restart, second window (foot), recovery supervisor | Verified in QEMU on ISO v8 (v3/v5 prior evidence; digest-specific) |
| Full staged Gentle tree verification | Verified: 25,533 entries, hashes, modes and symlinks |
| Session admin broker | Verified in QEMU on ISO v8: full grant + APT install foot via terminal; v5 verified ordinary denial, once consumed, full grant, revoke |
| Independent updates and rollback | Verified in QEMU on ISO v5 for `gpui` verify/apply/rollback; Debian APT channel unit-tested |
| Docker runtime with npm + actionable display error | Built, exported, smoke-tested and rendered a visible Gentle Shell window on Sway headless Wayland |
| Isolated clean build (`build-all`) | ISO v8 built from clean sources; v6 repeat confirmed identical manifests/image ID; v7/v8 verified in QEMU by exact digest |
| Real hardware / USB qualification | Pending explicit USB write authorization |
| Installed-system runtime | Pending; ISO has no disk installer yet |

Known limitations are deliberately explicit: provider authentication is always user-owned, the Live image does not persist changes, and the installed-system login contract is only covered by static wrapper tests until an installation flow exists.

---

## How to collaborate

Contributions are welcome — especially testing on real hardware, Wayland setups, accessibility and packaging improvements.

1. **Open an issue first** for non-trivial changes. Describe the problem, evidence, reproduction steps and expected result. For security issues, follow private reporting if available instead of posting credentials or exploit details publicly.
2. **Fork and branch** from `main` (or the active feature branch), using a descriptive branch name such as `feat/window-maximize` or `fix/live-console-grant`.
3. **Keep changes reviewable.** Prefer small work units; keep tests and documentation with the behaviour they describe. Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`).
4. **Verify before opening a PR:**
   ```sh
   PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests
   ```
   If you change behaviour, add or update the focused test. If you touch the builder, also exercise the isolated flow. Never commit generated artifacts (`dist/`), secrets, provider tokens, private keys or guest home directories.
5. **Respect the security model.** Do not add passwordless `sudo`, automatic root, privileged runtime containers, Docker sockets or host root mounts to the runtime image. Session admin changes must stay opt-in, locally confirmed and revocable.
6. **Document new behaviour** in `docs/` and update the relevant ODD task/spec when a requirement or limitation changes.
7. **Open a pull request** with: what changed, why, how it was tested (include environment: QEMU/KVM UEFI, Wayland compositor, Docker version), evidence/screenshots when useful, and pending checks stated honestly.

### Development map

- `config/` — Debian Live configuration and chroot includes (session, admin, updates)
- `scripts/` — staging, verification and isolated build entry points
- `container/` — minimal Wayland Docker runtime and launcher
- `tests/` — deterministic local tests for every implemented rule
- `docs/` — build, artifacts, session, recovery, administration, updates and Docker guides
- `odd/` — Organic Driven Development specification, tasks and decision log
- `dist/` — generated artifacts, ignored by Git

### Design principles

- **Small and single-purpose:** if it is not needed to run Gentle, it is installed later from the terminal.
- **Honest evidence:** a build is not acceptance; every claim names the exact artifact digest and test.
- **Least privilege:** the AI is unprivileged; elevation is explicit, local and revocable.
- **Reproducible inputs:** pinned versions, verified archives and a full-tree gate before assembly.
- **User ownership:** provider credentials, persistence and hardware installation stay under the human's control.

---

## License

No license file has been added yet; publishing and licensing are maintainer decisions. Until a license is declared, treat the repository as source-available for review and collaboration.
