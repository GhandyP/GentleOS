# Debian Gentle graphical smoke test

The launch script can be tested without booting Debian:

```sh
python3 tests/test_labwc_autostart.py
```

That test uses a stub executable and does not validate Wayland, rendering or any Gentle component. No runtime steps below have been run.

## Run once a Debian 13 test environment is available

1. Start Labwc as an ordinary user with the proposed `config/includes.chroot/etc/skel/.config/labwc/autostart` in that user's Labwc configuration. Verify that the actual `gentle-shell-gpui` executable is on the session's `PATH`. The draft config does not install it or select the graphical session at login.
2. Verify that GPUI opens automatically within Labwc. Record its Wayland application identifier before adding a Labwc rule that maximizes GPUI without affecting other windows.
3. Launch a disposable second graphical application from the GPUI terminal. Verify a separate window appears, `Alt+Tab` can switch in both directions, and window focus, clipboard and dialogs work. Do not bundle the test app.
4. Close GPUI and confirm local TTY login and graphical session recovery work without relying on GPUI.

Record Debian, Labwc and GPUI versions plus the result of each step in the ODD log. Keep runtime acceptance pending until these checks pass in a real graphical session.
