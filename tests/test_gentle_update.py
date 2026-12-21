import hashlib
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "config/includes.chroot/usr/lib/gentle/gentle-update"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class GentleUpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "root"
        (self.root / "opt/gentle/bin").mkdir(parents=True)
        (self.root / "opt/gentle/runtime").mkdir(parents=True)
        (self.root / "opt/gentle/lib").mkdir(parents=True)
        (self.root / "var/lib/gentle/updates").mkdir(parents=True)
        self.payload = self.root / "opt/gentle"
        (self.payload / "bin/gentle-shell-gpui").write_bytes(b"gpui-old")
        (self.payload / "bin/node").write_bytes(b"node-old")
        (self.payload / "runtime/user-state.txt").write_bytes(b"keep-me")

    def tearDown(self):
        self.tmp.cleanup()

    def run_helper(self, *args, env=None):
        full_env = os.environ.copy()
        full_env["GENTLE_UPDATE_ROOT"] = str(self.root)
        if env:
            full_env.update(env)
        return subprocess.run(
            [str(HELPER), *args], capture_output=True, text=True, env=full_env
        )

    def make_bundle(self, channel, version, files):
        bundle = Path(tempfile.mkdtemp(dir=self.tmp.name))
        lines = [f"channel={channel}", f"version={version}"]
        for rel, content in files.items():
            path = bundle / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            lines.append(f"file {rel} {digest(content)}")
        (bundle / "manifest").write_text("\n".join(lines) + "\n")
        return bundle

    def test_verify_accepts_valid_bundle(self):
        bundle = self.make_bundle("gpui", "0.1.36", {"bin/gentle-shell-gpui": b"gpui-new"})
        result = self.run_helper("verify", "gpui", str(bundle))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("verified gpui 0.1.36", result.stdout)

    def test_verify_rejects_tampered_or_extra_content(self):
        bundle = self.make_bundle("gpui", "0.1.36", {"bin/gentle-shell-gpui": b"gpui-new"})
        (bundle / "bin/gentle-shell-gpui").write_bytes(b"tampered")
        result = self.run_helper("verify", "gpui", str(bundle))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("integrity mismatch", result.stderr)
        self.assertEqual((self.payload / "bin/gentle-shell-gpui").read_bytes(), b"gpui-old")

        bundle2 = self.make_bundle("gpui", "0.1.36", {"bin/gentle-shell-gpui": b"gpui-new"})
        (bundle2 / "extra").write_text("nope")
        result = self.run_helper("verify", "gpui", str(bundle2))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("extra", result.stderr)

    def test_verify_rejects_wrong_channel_path_and_symlink(self):
        bundle = self.make_bundle("gpui", "0.1.36", {"bin/node": b"bad"})
        result = self.run_helper("verify", "gpui", str(bundle))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not allowed", result.stderr)

        bundle2 = self.make_bundle("runtime", "5.2.1", {"bin/node": b"node-new"})
        (bundle2 / "bin/evil").symlink_to("/etc/passwd")
        result = self.run_helper("verify", "runtime", str(bundle2))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("symlink", result.stderr)

    def test_apply_preserves_user_state_and_rollback_restores_payload(self):
        bundle = self.make_bundle(
            "runtime",
            "5.3.0",
            {
                "bin/node": b"node-new",
                "lib/new-component": b"new-file",
            },
        )
        result = self.run_helper("apply", "runtime", str(bundle))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.payload / "bin/node").read_bytes(), b"node-new")
        self.assertEqual((self.payload / "lib/new-component").read_bytes(), b"new-file")
        self.assertEqual((self.payload / "runtime/user-state.txt").read_bytes(), b"keep-me")
        status = self.run_helper("status")
        self.assertIn("runtime active=5.3.0 previous=bundled", status.stdout)

        rolled = self.run_helper("rollback", "runtime")
        self.assertEqual(rolled.returncode, 0, rolled.stderr)
        self.assertEqual((self.payload / "bin/node").read_bytes(), b"node-old")
        self.assertFalse((self.payload / "lib/new-component").exists())
        self.assertEqual((self.payload / "runtime/user-state.txt").read_bytes(), b"keep-me")
        second = self.run_helper("rollback", "runtime")
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("no rollback snapshot", second.stderr)

    def test_apply_rejects_same_version_and_failed_apply_keeps_old(self):
        bundle = self.make_bundle("gpui", "0.1.36", {"bin/gentle-shell-gpui": b"gpui-new"})
        self.assertEqual(self.run_helper("apply", "gpui", str(bundle)).returncode, 0)
        again = self.run_helper("apply", "gpui", str(bundle))
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("already active", again.stderr)
        bad = self.make_bundle("gpui", "0.1.37", {"bin/gentle-shell-gpui": b"gpui-37"})
        (bad / "bin/gentle-shell-gpui").write_bytes(b"corrupt")
        failed = self.run_helper("apply", "gpui", str(bad))
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual((self.payload / "bin/gentle-shell-gpui").read_bytes(), b"gpui-new")

    def test_debian_channel_invokes_apt_and_propagates_failure(self):
        fake = Path(self.tmp.name) / "apt-get"
        calls = Path(self.tmp.name) / "apt-calls"
        fake.write_text(
            "#!/bin/sh\n"
            f"printf '%s\\n' \"$*\" >> '{calls}'\n"
            "if [ \"$1\" = update ] && [ -n \"${FAIL_UPDATE:-}\" ]; then exit 1; fi\n"
            "exit 0\n"
        )
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        env = {"GENTLE_UPDATE_APT_GET": str(fake)}
        result = self.run_helper("debian-apply", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls.read_text().splitlines(), ["update", "-y upgrade"])
        self.assertFalse((self.root / "var/lib/gentle/updates/gpui.version").exists())

        calls.write_text("")
        failed = self.run_helper("debian-apply", env={**env, "FAIL_UPDATE": "1"})
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(calls.read_text().splitlines(), ["update"])


if __name__ == "__main__":
    unittest.main()
