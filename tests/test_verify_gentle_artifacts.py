"""Check the staged-payload gate without real binaries or a build guest."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/verify-gentle-artifacts"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    return digest(path.read_bytes())


def write_tree_manifest(root):
    chroot = root / "config/includes.chroot"
    base = chroot / "opt/gentle"
    entries = []
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        current = Path(dirpath)
        for name in list(dirnames):
            candidate = current / name
            if candidate.is_symlink():
                dirnames.remove(name)
                filenames.append(name)
        for name in filenames:
            path = current / name
            rel = path.relative_to(chroot).as_posix()
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                entries.append(f"l {rel} {os.readlink(path)}")
            else:
                entries.append(f"f {rel} {file_digest(path)} {stat.S_IMODE(info.st_mode):04o}")
    (root / "build/gentle-payload.tree").write_text("# gentle-payload-tree 1\n" + "\n".join(sorted(entries)) + "\n")


class StagedPayloadGateTest(unittest.TestCase):
    def fixture(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "scripts").mkdir()
        shutil.copy2(SCRIPT, root / "scripts/verify-gentle-artifacts")
        chroot = root / "config/includes.chroot"
        (root / "build/gentle-runtime").mkdir(parents=True)
        (root / "build/gentle-runtime/package.json").write_text('{"dependencies":{"gentle-pi":"5.2.1"}}')
        lock = {"lockfileVersion": 3, "packages": {"": {}, "node_modules/gentle-pi": {"version": "5.2.1"}}}
        (root / "build/gentle-runtime/package-lock.json").write_text(json.dumps(lock))
        (root / "build/gentle-artifacts.lock").write_text(json.dumps({"artifacts": {
            "gentle-pi": {"version": "5.2.1"},
            "gentle-ai": {"version": "5.2.0", "sha256": "a" * 64},
        }}))
        runtime = chroot / "opt/gentle/runtime"
        runtime.mkdir(parents=True)
        for name in ("package.json", "package-lock.json"):
            shutil.copy2(root / "build/gentle-runtime" / name, runtime / name)
        pi = runtime / "node_modules/gentle-pi"
        ai = pi / ".gentle-ai/v5.2.0"
        ai.mkdir(parents=True)
        (pi / "package.json").write_text('{"name":"gentle-pi","version":"5.2.1"}')
        (ai / "gentle-ai").write_bytes(b"native")
        (ai / "gentle-ai").chmod(0o755)
        (ai / "integrity.json").write_text(json.dumps({
            "version": "5.2.0",
            "assetSha256": "a" * 64,
            "binarySha256": digest(b"native"),
        }))
        native = chroot / "opt/gentle/bin/gentle-ai"
        native.parent.mkdir(parents=True)
        native.write_bytes(b"native")
        native.chmod(0o755)
        wrapper = chroot / "usr/local/bin/gentle-shell"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text("#!/bin/sh\nexec gentle-shell\n")
        wrapper.chmod(0o755)
        payload = {"format": 1, "native": {
            "opt/gentle/bin/gentle-ai": digest(b"native"),
        }, "wrappers": {
            "gentle-shell": digest(wrapper.read_bytes()),
        }}
        (root / "build/gentle-payload.lock").write_text(json.dumps(payload))
        write_tree_manifest(root)
        return root

    def run_gate(self, root, *args):
        return subprocess.run([sys.executable, str(root / "scripts/verify-gentle-artifacts"), *args],
                              capture_output=True, text=True, check=False)

    def test_valid_payload_passes(self):
        result = self.run_gate(self.fixture(), "--check-staged")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_altered_binary_fails(self):
        root = self.fixture()
        (root / "config/includes.chroot/opt/gentle/bin/gentle-ai").write_bytes(b"tampered")
        result = self.run_gate(root, "--check-staged")
        self.assertEqual(result.returncode, 1)
        self.assertIn("digest mismatch: opt/gentle/bin/gentle-ai", result.stderr)

    def test_missing_package_fails(self):
        root = self.fixture()
        (root / "config/includes.chroot/opt/gentle/runtime/node_modules/gentle-pi/package.json").unlink()
        result = self.run_gate(root, "--check-staged")
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing locked npm package", result.stderr)

    def test_extra_file_and_escaping_symlink_fail(self):
        root = self.fixture()
        (root / "config/includes.chroot/opt/gentle/runtime/extra.txt").write_text("nope")
        result = self.run_gate(root, "--check-staged")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unexpected file in payload tree", result.stderr)

        root2 = self.fixture()
        link = root2 / "config/includes.chroot/opt/gentle/runtime/escape"
        link.symlink_to("/etc/passwd")
        write_tree_manifest(root2)
        result = self.run_gate(root2, "--check-staged")
        self.assertEqual(result.returncode, 1)
        self.assertIn("escaping symlink", result.stderr)

    def test_extra_wrapper_fails(self):
        root = self.fixture()
        extra = root / "config/includes.chroot/usr/local/bin/extra"
        extra.write_text("#!/bin/sh\n")
        extra.chmod(0o755)
        result = self.run_gate(root, "--check-staged")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unexpected or missing wrapper", result.stderr)

    def test_unknown_arguments_rejected(self):
        result = self.run_gate(self.fixture())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
