# Debian 13 Live graphical session (T2)

## Login and recovery

The Live image declares `greetd` and uses its bundled text greeter, `agreety`, on VT7. Enter the Live account's username and password. With stock Debian `live-config`, these are `user` and the public Live default `live`; if provisioning changes them, use the provisioned credentials. This checks credentials through Debian PAM, but the public default is not an access-control boundary. This project sets no password, adds no PAM exception and configures no graphical autologin. `_greetd` runs the prompt, not the desktop.

VT7 matches Debian's packaged greetd service. `Ctrl+Alt+F1` switches to Debian Live's separate text session for recovery; it retains the stock Live console-autologin policy where enabled. `Ctrl+Alt+F7` returns to greetd or Labwc. For a Live boot that must prompt on the console too, Debian supports the `live-config.nottyautologin` boot parameter. Neither getty nor shell profiles are changed by this configuration.

## GPUI and other windows

After a successful login, greetd starts Labwc as the authenticated user. The existing Labwc skel autostart launches `gentle-shell-gpui` from that user's `PATH`; the greeter does not run GPUI. The package list brings in the compositor, the systemd-backed D-Bus user session, Mesa EGL/DRI and WebKitGTK 4.1. It does not explicitly add a desktop suite or a second GUI app; Debian's Labwc package also depends on Xwayland.

Keep Labwc's stock window policy: `Alt+Tab` cycles windows and `Super+A` toggles maximize on the focused window. No app identifier or global maximize rule is configured. Automatic GPUI-only maximization (S3) is deferred until the shipped GPUI window identifier has been observed. The layout permits additional windows (S4) without changing those windows' initial size.

## Verification boundary

Run the local configuration checks with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p test_graphical_session.py`. They parse the image inputs and pin the VT, authenticated session command and runtime package list; the existing autostart tests separately exercise the launcher with and without a stub GPUI executable.

On the built ISO in T5, verify that the greeter rejects a wrong password and accepts the Live account; that Labwc and GPUI run as that ordinary user; and that closing or failing to start GPUI leaves Labwc and the text console usable. Verify a second GUI window and window switching, and observe the shipped GPUI identifier before adding any maximization rule. The static checks do not exercise package installation, PAM, VT switching, graphics or actual windows.

Debian trixie references: [greetd(5)](https://manpages.debian.org/trixie/greetd/greetd.5.en.html), [Debian's VT7 service adjustment](https://sources.debian.org/src/greetd/0.10.3-4/debian/patches/systemd_service_tweaks.patch/), [live-config(7)](https://manpages.debian.org/trixie/live-config-doc/live-config.7.en.html), and [labwc-config(5)](https://manpages.debian.org/trixie/labwc/labwc-config.5.en.html).
