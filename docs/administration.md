# Administration by session (T7)

Debian Gentle starts in **ordinary mode**: GPUI and the user session are unprivileged. Silent elevation (`sudo -n id` without a grant) is denied.

The broker is `/usr/lib/gentle/gentle-admin` (invoked through `/usr/bin/gentle-admin` as `user` with fixed sudoers subcommands), and its state lives in `/run/gentle-admin/`.

## Granting administration

The ceiling can be raised only by a local console confirmation on a virtual terminal (for example tty2), not from a GPUI terminal or pseudo-terminal:

```sh
gentle-admin grant once   # one administrative action, consumed atomically
gentle-admin grant full   # full administration for this session until revoked
```

The broker prompts on `/dev/tty` and requires typing `CONFIRM`. Non-console ttys are rejected. Grants are recorded in `/run/gentle-admin/<uid>.state`.

## Using a grant

A granted action runs through the broker, with the command read from stdin:

```sh
printf '%s\n' 'apt-get update' | gentle-admin exec
```

`once` consumes the grant before running. `full` keeps it until revocation. GPUI itself remains unprivileged; any root work goes through the broker, and `full` means full root (it can modify the OS or persist changes; revocation cannot undo changes already made).

## Lowering the ceiling

```sh
gentle-admin revoke
```

Revocation is always allowed and is immediately effective: it removes the grant and terminates managed privileged process groups (SIGTERM, then SIGKILL). Logout from a greetd session runs the PAM session hook `/usr/lib/gentle/gentle-admin-session-close`, which drops the grant and kills managed jobs; reboot clears `/run`.

## Limits

- Ordinary users cannot open a local console confirmation from GPUI: no controlling virtual console is available to the AI process, and grants require typing `CONFIRM` on a local VT.
- A full root grant is intentionally powerful; use disposable VMs when exercising it.
- Live media has no persistence and no default sudo password; installation/persistence is outside this mechanism.
