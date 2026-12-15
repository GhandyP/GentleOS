"""Verify the Labwc launch contract without a compositor or installed GPUI."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


AUTOSTART = (
    Path(__file__).resolve().parents[1]
    / "config/includes.chroot/etc/skel/.config/labwc/autostart"
)


class LabwcAutostartTest(unittest.TestCase):
    def run_autostart(self, app_present):
        with tempfile.TemporaryDirectory() as directory:
            if app_present:
                app = Path(directory) / "gentle-shell-gpui"
                app.write_text('#!/bin/sh\nprintf "GPUI launched with %s arguments\\n" "$#"\n')
                app.chmod(0o755)
            return subprocess.run(
                ["/bin/sh", str(AUTOSTART)],
                env=dict(os.environ, PATH=directory),
                capture_output=True,
                text=True,
                check=False,
            )

    def test_launches_gpui_with_no_arguments(self):
        result = self.run_autostart(app_present=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (0, "GPUI launched with 0 arguments\n", ""))

    def test_missing_gpui_does_not_fail_the_session(self):
        result = self.run_autostart(app_present=False)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (0, "", "Debian Gentle: gentle-shell-gpui is not on PATH\n"))


if __name__ == "__main__":
    unittest.main()
