# Debian 13 Live graphical session (T2)

## Live startup, installed login and recovery

On a verified Debian Live boot, greetd starts Labwc and Gentle Shell GPUI as the ordinary Live account without asking for a login. The Live-only configuration is generated under `/run` at boot; the persistent base configuration keeps `agreety` and requires PAM authentication on installed systems and on any boot where Live detection or the Live account is unavailable. After a Live logout, `agreety` requires credentials; a reboot starts GPUI automatically again.

`LIVE_CONFIG_NOROOT="true"` stops stock `live-config` from granting passwordless sudo or polkit rules, and removes `sudo` from the Live account's default groups. Entering the Live session therefore never grants administrative control to Gentle. Configurable, user-authorized administration is documented in [administration](administration.md). Switching to the Debian Live text console with `Ctrl+Alt+F1` keeps the rescue session available as the ordinary user; `Ctrl+Alt+F7` returns to greetd or Labwc. No getty or shell profiles are changed.

## GPUI and other windows

The Labwc skel autostart delegates to `/usr/lib/gentle/start-gpui`, which launches `gentle-shell-gpui` from the user's `PATH` and allows bounded restart after unexpected exits: up to three restarts within 60 seconds, while a clean exit 0 stops supervision. If the bound is reached, `start-gpui` exits with a message and Labwc plus the rescue console remain available. See [recovery](recovery.md). The package list brings in the compositor, systemd-backed D-Bus user session, Mesa EGL/DRI and WebKitGTK 4.1. It does not add a desktop suite or a second GUI app; Debian's Labwc package also depends on Xwayland.

Keep Labwc's stock window policy: `Alt+Tab` cycles windows and `Super+A` toggles maximize on the focused window. `etc/skel/.config/labwc/rc.xml` adds one window rule matching only the observed GPUI app identifier `dev.gentle-shell.gpui`, maximizing it with `Maximize direction=both`; no other application or title is matched. The layout still permits additional windows (S4) without changing their initial size.

## Verification boundary

Run `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p test_graphical_session.py`. The checks parse the image inputs, test the wrapper with a `GENTLE_ROOT` sandbox for Live, non-Live, missing-account and predeclared-session paths, confirm `noroot` and the systemd ordering, and exercise the autostart and supervisor with stubs for clean exit, a crash followed by recovery, bounded crashes and stale crash history. `GENTLE_ROOT` exists only as a test seam; systemd does not set it.

On the built ISO in T5, verify that Live opens Labwc and GPUI automatically as an ordinary user without a login, and that passwordless administration fails on the graphical session and rescue console. Separately, on a future installed system, verify mandatory login, invalid-credential rejection, GPUI after login and return to the greeter after logout. Live boot cannot prove installed behavior. Verify window switching and that only the shipped GPUI identifier (`dev.gentle-shell.gpui`) is maximized automatically. Static checks do not exercise PAM, VT switching, graphics or actual windows.

Debian trixie references: [greetd(5)](https://manpages.debian.org/trixie/greetd/greetd.5.en.html), [Debian's VT7 service adjustment](https://sources.debian.org/src/greetd/0.10.3-4/debian/patches/systemd_service_tweaks.patch/), [live-config(7)](https://manpages.debian.org/trixie/live-config-doc/live-config.7.en.html), and [labwc-config(5)](https://manpages.debian.org/trixie/labwc/labwc-config.5.en.html).
