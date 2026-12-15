# T4 — Footprint and security evidence

**Status: partial.** Static checks passed on the current configuration draft. No installed system or custom ISO was available, so this does not qualify the finished distro.

## Observed in the draft

| Check | Observed result |
|---|---|
| Image inputs | `config/` contains only the Labwc autostart template; there are no package lists or build hooks. |
| Launcher behavior | POSIX shell syntax passed. Both launch-contract tests passed with a stub executable. |
| Privileged operations and credentials | The autostart template contains no elevation, download, or credential-handling command. This does not establish the UID of GPUI in a real session. |
| VM-only artifacts | `git check-ignore` confirmed the guest password file, preseed, serial log, and disk are ignored. Their contents were not read. This is not proof that a future ISO excludes secrets. |

## Deferred system checks

1. **Measure before removing packages.** Compare a plain Debian 13 baseline with the Gentle session using the same VM profile. After boot and a fixed 60-second idle period, record memory as `MemTotal − MemAvailable` from `/proc/meminfo`, root filesystem used bytes from `df -B1 /`, and installed package name/version/size from `dpkg-query`. Record the VM profile, Debian revision, and timing alongside results. ISO size is a separate, later measurement.
2. **Protect the minimum runtime.** Do not remove security updates, console recovery or required network, graphics, or Gentle runtime components. Remove only packages with no demonstrated use, then repeat the applicable `tests/smoke.md` and Gentle integration checks under the same VM profile.
3. **Verify the runtime security floor.** Confirm `apt-get update` succeeds with `trixie-security`, GPUI and its agent run as an ordinary user, guest admin actions require explicit authorization, and a TTY remains usable after GPUI closes. Inspect the completed image inputs and a fresh user profile for absence of provider credentials and test memory without copying secrets into evidence.

T4 cannot close until those observations exist. No footprint target or security guarantee can be inferred from the current repository size.
