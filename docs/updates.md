# Independent updates and rollback (T8)

Debian Gentle keeps three channels separate:

- **debian**: package/security updates through APT (`debian-check`, `debian-apply`).
- **gpui**: the GPUI executable under `/opt/gentle/bin/gentle-shell-gpui`.
- **runtime**: Node, Gentle AI, Engram, Gentle Shell runtime and npm under `/opt/gentle/bin`, `/opt/gentle/runtime` and `/opt/gentle/lib`.

The helper is `/usr/lib/gentle/gentle-update` (run as root or through the session admin broker). Only `/opt/gentle` and `/var/lib/gentle/updates` change; user files such as `/data` or the user home are never touched.

## Bundle format

A Gentle bundle is a directory with a plain `manifest` and the payload files:

```
channel=gpui
version=0.1.36
file bin/gentle-shell-gpui <64-hex-sha256>
```

- `channel` must match the requested channel.
- Paths are relative, regular files only; no symlinks, no extra, missing or duplicate entries.
- `gpui` allows only `bin/gentle-shell-gpui`; `runtime` allows `bin/node`, `bin/gentle-ai`, `bin/engram`, `runtime/*` and `lib/*`.
- Every file must match its SHA-256 in the manifest before anything is changed.

## Operations

```sh
gentle-update status
gentle-update verify gpui /path/to/bundle
gentle-update apply gpui /path/to/bundle
gentle-update rollback gpui
gentle-update apply runtime /path/to/bundle
gentle-update rollback runtime
gentle-update debian-check
gentle-update debian-apply
```

`apply` backs up the affected files under `/var/lib/gentle/updates/backups/<channel>` before replacing them. If copying fails midway, the previous files are restored. `rollback` restores the previous files and removes files that did not exist before the update; only one rollback level is retained. Applying the same active version is rejected.

The Debian channel invokes the system `apt-get` (`update`, simulated `upgrade` for check, `-y upgrade` for apply). Package rollback is not automated; reinstall the previous package version explicitly if needed.

## Immutable media

For the Live ISO, rebuild the ISO with the new pinned payload instead of modifying read-only media. For Docker, replace the image while keeping the user volume. A failed Docker update is rolled back by starting the previous image ID; a failed Gentle bundle update uses `rollback`.

## State and non-goals

State is in `/var/lib/gentle/updates/<channel>.version` and `.previous`. No network publisher or signature service is assumed here: integrity is checked against the manifest supplied with the bundle; transport authenticity is the operator's responsibility. Existing user state is preserved by construction and verified by tests.
