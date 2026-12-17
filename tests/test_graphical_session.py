"""Check the Live image's session declarations without starting greetd or Labwc."""

from pathlib import Path
import os
import shlex
import subprocess
import tempfile
import tomllib
import unittest


CONFIG = Path(__file__).resolve().parents[1] / "config"
GREETD = CONFIG / "includes.chroot/etc/greetd/config.toml"
GUI_PACKAGES = CONFIG / "package-lists/gui.list.chroot"
LIVE_NO_ROOT = CONFIG / "includes.chroot/etc/live/config.conf.d/90-gentle.conf"
GREETD_DROPIN = CONFIG / "includes.chroot/etc/systemd/system/greetd.service.d/90-gentle.conf"
WRAPPER = CONFIG / "includes.chroot/usr/lib/gentle/start-greetd"


class GraphicalSessionTest(unittest.TestCase):
    def read_greetd(self):
        with GREETD.open("rb") as stream:
            return tomllib.load(stream)

    def test_greeter_uses_debians_vt_separate_from_live_gettys(self):
        terminal = self.read_greetd()["terminal"]
        self.assertEqual(terminal, {"vt": 7, "switch": True})

    def test_only_the_authenticated_greeter_can_start_labwc(self):
        config = self.read_greetd()
        self.assertNotIn("initial_session", config)
        session = config["default_session"]
        self.assertEqual(session["user"], "_greetd")
        self.assertEqual(
            shlex.split(session["command"]),
            ["/usr/sbin/agreety", "--cmd", "/usr/bin/labwc"],
        )

    def test_image_declares_the_graphics_and_user_session_runtime(self):
        packages = [
            package
            for line in GUI_PACKAGES.read_text().splitlines()
            if (package := line.partition("#")[0].strip())
        ]
        for package in (
            "greetd", "labwc", "dbus-user-session", "libegl-mesa0",
            "libgl1-mesa-dri", "libwebkit2gtk-4.1-0", "libxkbcommon-x11-0",
            "libgstreamer1.0-0", "libgstreamer-plugins-base1.0-0",
            "fonts-dejavu-core",
        ):
            self.assertIn(package, packages)

    def test_live_config_disables_passwordless_admin(self):
        text = LIVE_NO_ROOT.read_text()
        self.assertIn('LIVE_CONFIG_NOROOT="true"', text)
        self.assertNotIn("LIVE_CONFIG_CMDLINE", text)

    def test_dropin_keeps_greetd_running_and_ordered_after_live_config(self):
        text = GREETD_DROPIN.read_text()
        self.assertIn("After=live-config.service", text)
        self.assertNotRegex(text, r"^\s*Condition\w*=")
        self.assertEqual(text.count("ExecStart="), 2)
        self.assertIn("ExecStart=/usr/lib/gentle/start-greetd", text)

    def test_wrapper_autologins_only_on_a_verified_live_boot(self):
        self.assertTrue(os.access(WRAPPER, os.X_OK))

        def run(cmdline, password=True, initial=False, user=True):
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / "proc").mkdir()
                (root / "proc/cmdline").write_text(cmdline + "\n")
                (root / "etc/greetd").mkdir(parents=True)
                base = GREETD.read_text()
                if initial:
                    base += '\n[initial_session]\ncommand = "/bin/true"\nuser = "existing"\n'
                (root / "etc/greetd/config.toml").write_text(base)
                (root / "etc/passwd").write_text(
                    "user:x:1000:1000::/home/user:/bin/bash\n" if user else "root:x:0:0::/root:/bin/sh\n")
                stub = root / "usr/sbin"
                stub.mkdir(parents=True)
                greetd = stub / "greetd"
                greetd.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
                greetd.chmod(0o755)
                result = subprocess.run(
                    ["/bin/sh", str(WRAPPER)], capture_output=True, text=True,
                    env={"PATH": os.environ["PATH"], "GENTLE_ROOT": str(root)}, check=False)
                runtime = root / "run/greetd/config.toml"
                config = tomllib.loads(runtime.read_text()) if runtime.exists() else None
                return (result, str(runtime), str(root / "etc/greetd/config.toml"), config)

        live = "BOOT_IMAGE=(cd0)/live/vmlinuz boot=live components quiet"
        result, runtime, base, config = run(live)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(result.stdout.splitlines(), ["--config", runtime])
        self.assertEqual(config["terminal"], {"vt": 7, "switch": True})
        self.assertEqual(shlex.split(config["default_session"]["command"]),
                         ["/usr/sbin/agreety", "--cmd", "/usr/bin/labwc"])
        self.assertEqual(config["initial_session"],
                         {"command": "/usr/bin/labwc", "user": "user"})
        for bad in (live.replace("boot=live", "boot=notlive"),
                    "BOOT_IMAGE=/live/vmlinuz foo=boot=live quiet"):
            result, runtime, base, config = run(bad)
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            self.assertEqual(result.stdout.splitlines(), ["--config", base])
            self.assertIsNone(config)
        for kwargs in ({"user": False}, {"initial": True}):
            result, runtime, base, config = run(live, **kwargs)
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            self.assertEqual(result.stdout.splitlines(), ["--config", base])
            self.assertIsNone(config)
