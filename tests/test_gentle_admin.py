import getpass
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "config/includes.chroot/usr/lib/gentle/gentle-admin"
PAM_HOOK = ROOT / "config/includes.chroot/usr/lib/gentle/gentle-admin-session-close"
SUDOERS = ROOT / "config/includes.chroot/etc/sudoers.d/gentle-admin"


class GentleAdminTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def helper(self, *args, stdin=None, env=None):
        e = os.environ.copy()
        e["GENTLE_ADMIN_ROOT"] = str(self.root)
        if env:
            e.update(env)
        return subprocess.run(
            [str(HELPER), *args],
            input=stdin,
            capture_output=True,
            text=True,
            env=e,
            timeout=15,
        )

    def grant(self, mode):
        return self.helper("grant", mode, stdin="CONFIRM\n")

    def exec_cmd(self, command, root=None):
        e = os.environ.copy()
        if root is not None:
            e["GENTLE_ADMIN_ROOT"] = root
        else:
            e["GENTLE_ADMIN_ROOT"] = str(self.root)
        return subprocess.run(
            [str(HELPER), "exec"],
            input=command,
            capture_output=True,
            text=True,
            env=e,
            timeout=15,
        )

    def test_ordinary_mode_denies_administration_without_side_effects(self):
        status = self.helper("status")
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertEqual(status.stdout.strip(), "ordinary")
        marker = self.root / "marker"
        denied = self.exec_cmd(f"touch {marker}")
        self.assertNotEqual(denied.returncode, 0)
        self.assertIn("ordinary mode", denied.stderr)
        self.assertFalse(marker.exists())

    def test_grant_requires_exact_local_confirmation(self):
        rejected = self.helper("grant", "full", stdin="yes\n")
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("confirmation rejected", rejected.stderr)
        self.assertEqual(self.helper("status").stdout.strip(), "ordinary")
        self.assertFalse((self.root / "run/gentle-admin").exists())

    def test_direct_production_call_is_rejected_for_non_root(self):
        e = os.environ.copy()
        e.pop("GENTLE_ADMIN_ROOT", None)
        result = subprocess.run(
            [str(HELPER), "grant", "once"],
            input="CONFIRM\n",
            capture_output=True,
            text=True,
            env=e,
            timeout=10,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must run as root", result.stderr)

    def test_once_grant_allows_one_action_and_is_consumed(self):
        granted = self.grant("once")
        self.assertEqual(granted.returncode, 0, granted.stderr)
        count = self.root / "count"
        first = self.exec_cmd(f"printf 1 >> {count}")
        self.assertEqual(first.returncode, 0, first.stderr)
        second = self.exec_cmd(f"printf 2 >> {count}")
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("ordinary mode", second.stderr)
        self.assertEqual(count.read_text(), "1")
        self.assertEqual(self.helper("status").stdout.strip(), "ordinary")

    def test_full_grant_allows_multiple_actions_until_revoked(self):
        self.assertEqual(self.grant("full").returncode, 0)
        self.assertIn("mode=full", self.helper("status").stdout)
        out = self.root / "out"
        for index in range(2):
            result = self.exec_cmd(f"printf {index} >> {out}")
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(out.read_text(), "01")
        revoked = self.helper("revoke")
        self.assertEqual(revoked.returncode, 0, revoked.stderr)
        self.assertEqual(self.helper("status").stdout.strip(), "ordinary")
        denied = self.exec_cmd(f"printf 3 >> {out}")
        self.assertNotEqual(denied.returncode, 0)
        self.assertEqual(out.read_text(), "01")

    def test_revoke_ends_managed_privileged_job(self):
        self.assertEqual(self.grant("full").returncode, 0)
        e = os.environ.copy()
        e["GENTLE_ADMIN_ROOT"] = str(self.root)
        proc = subprocess.Popen(
            [str(HELPER), "exec"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=e,
        )
        proc.stdin.write("sleep 30\n")
        proc.stdin.close()
        jobs = self.root / "run/gentle-admin" / f"{os.getuid()}.jobs"
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if jobs.exists() and jobs.read_text().strip():
                break
            time.sleep(0.05)
        self.assertTrue(jobs.exists() and jobs.read_text().strip(), "job was not recorded")
        revoked = self.helper("revoke")
        self.assertEqual(revoked.returncode, 0, revoked.stderr)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            self.fail("managed job survived revocation")
        self.assertFalse((self.root / "run/gentle-admin" / f"{os.getuid()}.state").exists())
        proc.stdout.close()
        proc.stderr.close()

    def test_pam_close_hook_drops_state_and_kills_jobs(self):
        self.assertEqual(self.grant("full").returncode, 0)
        e = os.environ.copy()
        e["GENTLE_ADMIN_ROOT"] = str(self.root)
        e["PAM_TYPE"] = "close_session"
        e["PAM_USER"] = getpass.getuser()
        hook = subprocess.run(
            [str(PAM_HOOK)], capture_output=True, text=True, env=e, timeout=10
        )
        self.assertEqual(hook.returncode, 0, hook.stderr)
        self.assertEqual(self.helper("status").stdout.strip(), "ordinary")

    def test_sudoers_limits_broker_commands(self):
        text = SUDOERS.read_text()
        self.assertIn("/usr/lib/gentle/gentle-admin grant once", text)
        self.assertIn("/usr/lib/gentle/gentle-admin grant full", text)
        self.assertIn("/usr/lib/gentle/gentle-admin revoke", text)
        self.assertIn("/usr/lib/gentle/gentle-admin exec", text)
        self.assertNotIn("NOPASSWD: ALL", text)
        self.assertNotIn("/usr/lib/gentle/gentle-admin *", text)
        build = (ROOT / "scripts/build-iso").read_text()
        self.assertIn("/bin/chmod 0440 config/includes.chroot/etc/sudoers.d/gentle-admin", build)


if __name__ == "__main__":
    unittest.main()
