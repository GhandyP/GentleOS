"""Check the Live image's session declarations without starting greetd or Labwc."""

from pathlib import Path
import shlex
import tomllib
import unittest


CONFIG = Path(__file__).resolve().parents[1] / "config"
GREETD = CONFIG / "includes.chroot/etc/greetd/config.toml"
GUI_PACKAGES = CONFIG / "package-lists/gui.list.chroot"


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
