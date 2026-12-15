# Debian Gentle — ODD implementation plan

**Goal:** A minimal, security-updated Debian 13 image that opens Gentle Shell GPUI as the primary desktop, with Gentle Shell, Gentle AI and Engram ready to use.
**Status:** Execution authorized. VM work deferred by the user. T2 has a static launch draft; boot and GUI acceptance are deferred.

## Specs

These are the user's original requirements. The task details below distinguish implementation choices from acceptance checks.

- **S1 — Debian base and footprint:** “la version mas ligera posible de Debian 13 la ultima version para mayor seguridad”
- **S2 — Bundled stack:** “todo lo de gentle shell , gentle ai,. engram y gentle shell gpui ya listo para usar y nada mas”
- **S3 — Primary interface:** “desde gentle gpui controlar toda el linux” and “obiamente que sea funcional pero que lo demas sea apartir de gentle shell gpui”
- **S4 — Parallel applications:** “se puede abrir otra apricacion en paralelo si fuera necesario en ese diseño ?” — captured as a capability to verify, not a requirement to bundle a second application.

## Tasks

| ID | Deliverable | Specs | Depends on | Route | Status | Commit |
|---|---|---|---|---|---|---|
| T1 | Clean Debian 13 reference VM | S1 | — | Inline | Deferred by user | — |
| T2 | GPUI-first, multiwindow graphical session | S2–S4 | T1 for runtime only | Inline | Draft checked; runtime deferred | — |
| T3 | Working Gentle stack and first-run flow | S2–S3 | T2 for guest integration | Explorer for upstream discovery; inline for integration | Pending | — |
| T4 | Measured footprint and security checks | S1–S4 | T3 for runtime only | Inline; verify high-risk changes independently | Static audit passed; runtime deferred | — |
| T5 | Versioned Live ISO build | S1–S4 | T4 | Inline; verify build and boot independently | Pending | — |
| T6 | ISO acceptance in VM and on hardware | S1–S4 | T5 | Functional verification | Pending | — |

### Design and boundaries

- **Boot path:** firmware → Debian kernel and systemd → user login → Labwc graphical session → maximized GPUI. Labwc is the first candidate, not a proven dependency; replace it only if it fails the checks below. No GNOME, KDE or XFCE, no separate browser or launcher unless a demonstrated need changes the scope.
- **Session path:** GPUI opens Gentle Shell sessions over RPC; Gentle AI provides the agent setup and Engram stores state per user. For v1, administer Linux from GPUI's integrated terminal with normal Debian privilege boundaries. A graphical settings panel is not in scope.
- **Security and recovery:** keep Debian's supported kernel and official `trixie-security` updates. Run GPUI and its agents as the ordinary user; keep explicit elevation for administrative actions and a local rescue TTY. Never turn an authenticated or used VM into the release image. Build a fresh image from versioned inputs.
- **First deliverable:** a bootable Live ISO for `amd64`. UEFI is the initial test target. Installation to disk, Secure Boot and other hardware or architectures are not assumed supported; handle them as separately verified scope. Live memory is ephemeral across reboot without persistence; T3 proves persistence on the installed reference VM, not on a disposable Live boot.

### Planned repository structure

```text
README.md                             # Build prerequisites, commands, smoke-test entry point
odd/tasks/debian-gentle.md             # This task ledger and evidence log
docs/reference-vm.md                  # Guest setup, resource baseline, and rescue procedure
build/gentle-artifacts.lock            # Versions, trusted sources, verification material
scripts/verify-gentle-artifacts       # Reject unverified or incompatible build inputs
scripts/build-iso                     # Documented live-build entry point
auto/config                           # live-build suite, architecture and image options
config/package-lists/base.list.chroot # Base image policy
config/package-lists/gui.list.chroot  # Compositor and verified runtime dependencies
config/includes.chroot/               # Files installed into the guest, not user state
config/hooks/live/                    # Only actions not expressible as packages or files
tests/smoke.md                        # Acceptance steps and expected results
.gitignore                            # Excludes generated output, VM disks and logs
```

Apart from this plan, all paths are proposed, not created. The two scripts are planned interfaces and do not run yet. Choose actual session file locations after the T2 prototype. Keep ISOs, VM disks and raw logs out of Git; record sanitized evidence and artifact digests in the log.

### T1 — Establish the reference VM

1. Check KVM and UEFI firmware availability; record whether acceleration works. Use a dedicated VM, no physical disk passthrough and no host home mount.
2. Verify the official Debian installer image against Debian's signed checksums. Install Debian 13 `amd64` without any desktop task on the disposable VM disk. Create an ordinary user and confirm the expected administrative login path.
3. Confirm `VERSION_CODENAME=trixie` in `/etc/os-release`, refresh APT and confirm the security suite is enabled. Record image revision, VM hardware settings and a clean snapshot. Document the inputs in `docs/reference-vm.md`.

**Pass:** Debian starts after a guest reboot, a local console login works, and APT reaches the official security suite. A failure here blocks T2.

### T2 — Validate a minimal multiwindow session

1. Write the session acceptance checks in `tests/smoke.md`. On the T1 baseline, confirm there is no configured GPUI session yet.
2. Install and verify one pinned upstream GPUI build and its runtime dependencies (including WebKitGTK 4.1). Try Labwc first. Add only the session configuration needed to start GPUI maximized on user login, and keep the rescue console independent of the graphical session.
3. Launch a temporary GUI test app from the GPUI terminal; switch between windows with `Alt+Tab`, confirm a dialog and clipboard work, and stop GPUI to test recovery from the TTY. Remove the temporary app from the image policy.

**Pass:** GPUI opens without manually entering a launch command, a second window coexists without disturbing the Gentle session, and console recovery works. If Labwc fails, capture the exact failure and try a lightweight alternative before changing the rest of the design.

### T3 — Qualify the Gentle stack

1. Check upstream release and install docs for a compatible set: GPUI, Gentle Shell (`gentle-pi`), Gentle AI, Engram and the required Node.js runtime. Record exact versions, artifact provenance and available upstream integrity checks in `build/gentle-artifacts.lock`; do not install floating `latest` versions during the ISO build.
2. Set up and check each component as the ordinary user: start GPUI, execute a terminal command, open a test page in its integrated browser, start an agent session and run a benign test prompt. Keep the real provider sign-in in a disposable test profile, not in build inputs.
3. Save a unique dummy memory item via Gentle, reboot the installed guest and recover the same item from a new session. Verify the fresh-user flow opens provider sign-in without requiring the user to install the Gentle stack.

**Pass:** The four components interoperate, memory survives an installed-system reboot, and credentials are supplied by the user after boot.

### T4 — Verify the footprint and safety floor

1. Measure installed size and idle RAM in the same VM profile after a fresh boot and a fixed idle period. Record both the baseline and the Gentle session measurements before claiming any reduction. Keep the measurement procedure and results with the evidence.
2. Review installed packages and services; remove only packages with no demonstrated role. Repeat T2/T3 checks after each removal group. Keep firmware or other hardware dependencies only when needed for the supported target.
3. Verify GPUI runs without root, authorized system administration works from its terminal, APT security sources are present, and provider credentials and Engram test state are absent from the build inputs. Verify recovery after a graphical failure. Apply independent verification and due native review to any implemented high-risk unit under the active repository policy.

**Pass:** The package list accounts for the retained runtime, the functional checks still pass, and any security or footprint claim is backed by recorded evidence. Do not trade away updates or recovery just to shrink the image.

### T5 — Build a fresh Live ISO

1. Translate the validated guest configuration to `auto/config`, `config/package-lists/` and `config/includes.chroot/`. Use a hook only if a package or declarative file cannot express the behavior.
2. Add tests first for deterministic build rules, such as rejecting artifact verification failures. Run the failing check before adding the minimum implementation and rerun it afterward. Guest and hardware behavior use the functional checks instead.
3. In a clean Debian build VM, build from a clean checkout using `scripts/build-iso`; run privileged build steps only there. Record the suite, build tools, package versions, Gentle pins, output SHA-256 and build log. Boot the result before handing it to T6.

**Pass:** A clean checkout produces a bootable ISO and its package manifest and SHA-256. A repeatable build procedure is required; byte-identical builds are not implied by a package manifest or a live mirror.

### T6 — Accept the artifact

1. Attach the ISO to a fresh UEFI VM and boot it without using the T1 disk. Repeat the applicable T2/T3 checks, including a fresh user profile with no test credentials or memory. Record Live-mode persistence limitations explicitly.
2. Boot a spare USB on the target hardware without installing to, or writing to, its system disk. Verify keyboard, graphics, networking and the first Gentle session; capture the hardware model and outcome. A USB write or a disk install is a separate explicitly authorized operation.
3. Record tested configurations, gaps and the final artifact checksum. If installation becomes part of delivery, add and verify an installer task on blank virtual disks before testing any physical install. Publishing remains separate.

**Pass:** VM and real-hardware results are both observed; no claim of hardware or installer support without matching evidence.

### Execution and handoff

On implementation start, reconcile this ledger with the Engram mirror and active checklist, prepare the feature branch before source writes, and take the first pending task. For each unit, link the relevant S-numbers, record RED/GREEN or explain why functional verification applies, capture evidence, and only then mark it done and record its work-unit commit. Do not push or publish as part of this plan.

References: [Debian 13](https://www.debian.org/releases/trixie/), [Debian Live Manual](https://live-team.pages.debian.net/live-manual/html/live-manual.en.html), [Labwc in Debian](https://packages.debian.org/trixie/labwc), [GPUI upstream](https://github.com/Gentleman-Programming/gentle-shell-gpui), [GPUI install documentation](https://github.com/Gentleman-Programming/gentle-shell-gpui/blob/main/docs/install.md).

## Log

- **L1 — Current request (verbatim):** “pero puedes hacer y continuar construyendo un odd para lograr ese objetivo con los elementos y estructuras necesarias”
- **L2 — Planning baseline:** The workspace had no Git repository or distro source tree at planning time. GPUI-on-Labwc, the resolved upstream version set, installed footprint and ISO boot remain unverified. No VM, host package or build was changed.
- **L3 — Execution authorization (verbatim):** “ok vamos a ejecutar ese plan en paralelo con subagentes con un x100 de velocidad y manteniendo la calidad y los elementos y las estructuras necesarias”
- **L4 — Parallel route:** T1 establishes the guest while an independent explorer researches T3 upstream releases. No downstream implementation assumes guest or upstream compatibility.
- **L5 — T1 preflight:** Initialized `feat/debian-gentle`, created an ignored 32 GiB QCOW2 guest disk and separate variable store. QEMU rejected loading the split OVMF image via `-bios`; initialization with separate pflash drives succeeded and QMP returned KVM enabled. This proves launch configuration, not guest boot. Debian media verification and guest installation were pending at this point.
- **L6 — T1 update:** The official Debian 13.8.0 amd64 netinst image passed the Debian CD OpenPGP signature and SHA-512 checks. QEMU reached the Debian 13.8.0 UEFI installer menu. Closed the VM before installing Debian. The upstream explorer stalled at startup for four minutes and produced no findings; its output remains unavailable.
- **L7 — Pause (verbatim):** “espera ya creaste la distro ?” No Debian guest installation or custom ISO was created.
- **L8 — Resume (verbatim):** “ok continua”
- **L9 — Scope change (verbatim):** “que tal si salta eso y ve al siguiente oasi”; the user selected “Omitir la VM por ahora”. Job-2 was stopped. Do not assume the partial guest disk is a usable installation. Continue with static Labwc/GPUI configuration only; no boot or compatibility claims.
- **L10 — T2 draft evidence:** Added a Labwc autostart template and two launch-contract checks. RED: both checks failed because the script did not exist. GREEN: both passed with the script; syntax and executable checks also passed. The smoke runbook records remaining checks, including application identifier, maximization, multiwindow and recovery; none were run.
- **L11 — T4 direction (verbatim):** “Ve a T4”. Static audit passed; no package lists or hooks exist yet, the launcher syntax and stub tests passed, and disposable guest paths were verified ignored. See [T4 evidence](../../docs/t4-footprint-security.md). Installed footprint, security updates and recovery still require the deferred runtime.
