# Session recovery (T2)

The graphical session is supervised by `/usr/lib/gentle/start-gpui`, launched from the Labwc skel autostart. It supervises only Gentle Shell GPUI:

- A clean exit (status 0) is deliberate and is not restarted.
- Unexpected exits restart GPUI up to 3 times within a 60-second window.
- After the bound is exceeded it exits with a message; Labwc and the console remain usable, and no privilege is added.
- The counters live under `${XDG_RUNTIME_DIR:-/tmp}/gentle-gpui-<uid>` and are discarded at reboot.

## If GPUI or the session is broken

1. Switch to a text console with `Ctrl+Alt+F1` (or `Ctrl+Alt+F2`). On Live the console is available as the ordinary account; on an installed system use the normal PAM login.
2. Check the session output and, if needed, move aside the user configuration causing the problem (`~/.config/labwc/` or the GPUI user configuration). Do not delete user data.
3. Restore the default autostart if it was changed: log out and back in (or reboot). On Live, rebooting discards temporary changes; on an installed system keep a copy of the working configuration.
4. If the console itself is unavailable, reboot and choose the Live fail-safe boot entry when testing media. Hardware recovery beyond that is separate from this Live baseline.

Recovery keeps the security boundary unchanged: `LIVE_CONFIG_NOROOT=true` prevents automatic sudo/polkit administration, and configurable administration remains T7. The supervisor's environment knobs (`GENTLE_GPUI_BIN`, `GENTLE_STATE_DIR`, `GENTLE_RESTART_LIMIT`, `GENTLE_RESTART_WINDOW`, `GENTLE_RESTART_DELAY`) exist for tests and local diagnostics and never grant privileges.
