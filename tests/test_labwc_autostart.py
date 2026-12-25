"""Verify the Labwc launch and bounded GPUI supervision contract without a compositor."""

import os
import xml.etree.ElementTree as ET
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
AUTOSTART = ROOT / "config/includes.chroot/etc/skel/.config/labwc/autostart"
SUPERVISOR = ROOT / "config/includes.chroot/usr/lib/gentle/start-gpui"
RC_XML = ROOT / "config/includes.chroot/etc/skel/.config/labwc/rc.xml"


class LabwcAutostartTest(unittest.TestCase):
    def run_autostart(self, app_present):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            if app_present:
                app = temp / "gentle-shell-gpui"
                app.write_text('#!/bin/sh\nprintf "GPUI launched with %s arguments\\n" "$#"\n')
                app.chmod(0o755)
            script = temp / "autostart"
            script.write_text(AUTOSTART.read_text().replace(
                "/usr/lib/gentle/start-gpui", str(SUPERVISOR)))
            script.chmod(0o755)
            return subprocess.run(
                ["/bin/sh", str(script)],
                env={"PATH": directory + ":/usr/bin:/bin",
                     "GENTLE_STATE_DIR": str(temp / "state")},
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

    def test_autostart_delegates_to_the_supervisor(self):
        self.assertIn("exec /usr/lib/gentle/start-gpui", AUTOSTART.read_text())

    def test_labwc_maximizes_only_the_observed_gpui_app_id(self):
        root = ET.parse(RC_XML).getroot()
        self.assertEqual(root.tag, "labwc_config")
        rules = root.findall("./windowRules/windowRule")
        self.assertEqual(len(rules), 1)
        rule = rules[0]
        self.assertEqual(rule.get("identifier"), "dev.gentle-shell.gpui")
        actions = rule.findall("./action")
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0].get("name"), "Maximize")
        self.assertEqual(actions[0].get("direction"), "both")
        for attr in ("title", "type", "sandboxEngine", "sandboxAppId"):
            self.assertIsNone(rule.get(attr))


class GpuiSupervisorTest(unittest.TestCase):
    def run_supervisor(self, stub, extra_env=None, state=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / "gpui"
            script.write_text(stub)
            script.chmod(0o755)
            log = root / "launches"
            state_dir = state or root / "state"
            env = {
                "PATH": "/usr/bin:/bin",
                "GENTLE_GPUI_BIN": str(script),
                "GENTLE_STATE_DIR": str(state_dir),
                "GENTLE_RESTART_DELAY": "0",
                "GENTLE_LOG": str(log),
            }
            env.update(extra_env or {})
            result = subprocess.run(
                ["/bin/sh", str(SUPERVISOR)], env=env,
                capture_output=True, text=True, check=False,
            )
            launches = len(log.read_text().splitlines()) if log.exists() else 0
            return result, launches

    def test_respects_deliberate_clean_exit(self):
        result, launches = self.run_supervisor(
            '#!/bin/sh\nprintf "x\\n" >> "$GENTLE_LOG"\nexit 0\n')
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(launches, 1)

    def test_restarts_a_crash_then_stops_on_clean_exit(self):
        result, launches = self.run_supervisor(
            '#!/bin/sh\nprintf "x\\n" >> "$GENTLE_LOG"\n'
            'test "$(wc -l < "$GENTLE_LOG")" -ge 2\n',
            {"GENTLE_RESTART_LIMIT": "3", "GENTLE_RESTART_WINDOW": "60"})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(launches, 2)

    def test_stops_after_bounded_crashes(self):
        result, launches = self.run_supervisor(
            '#!/bin/sh\nprintf "x\\n" >> "$GENTLE_LOG"\nexit 7\n',
            {"GENTLE_RESTART_LIMIT": "2", "GENTLE_RESTART_WINDOW": "60"})
        self.assertEqual(result.returncode, 1)
        self.assertEqual(launches, 3)
        self.assertIn("not restarting", result.stderr)
        self.assertIn("Labwc and the rescue console remain available", result.stderr)

    def test_ignores_crash_history_outside_the_window(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state"
            state.mkdir()
            (state / "crashes").write_text("1\n2\n")
            result, launches = self.run_supervisor(
                '#!/bin/sh\nprintf "x\\n" >> "$GENTLE_LOG"\n'
                'test "$(wc -l < "$GENTLE_LOG")" -ge 2\n',
                {"GENTLE_RESTART_LIMIT": "1", "GENTLE_RESTART_WINDOW": "60"},
                state=state)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(launches, 2)


if __name__ == "__main__":
    unittest.main()
