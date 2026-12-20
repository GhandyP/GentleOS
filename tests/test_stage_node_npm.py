"""Focused checks for staging the npm CLI bundled in the locked Node archive."""

import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/stage-node-npm"
VERSION = "1.0.0"
TOP = f"node-v{VERSION}-linux-x64"


def archive_bytes(members):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:xz") as tar:
        for name, data, kind in members:
            info = tarfile.TarInfo(name)
            if kind == "file":
                info.size = len(data)
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(data))
            elif kind == "dir":
                info.type = tarfile.DIRTYPE
                info.mode = 0o755
                tar.addfile(info)
            elif kind == "symlink":
                info.type = tarfile.SYMTYPE
                info.linkname = data
                tar.addfile(info)
    return stream.getvalue()


class StageNodeNpmTest(unittest.TestCase):
    def fixture(self, members=None, digest=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "scripts").mkdir()
        shutil.copy2(SCRIPT, root / "scripts/stage-node-npm")
        (root / "build").mkdir()
        if members is None:
            members = [
                (f"{TOP}/bin/node", b"node-bytes", "file"),
                (f"{TOP}/lib/node_modules/npm/package.json", b'{"name":"npm"}', "file"),
                (f"{TOP}/lib/node_modules/npm/.npmrc", b"", "file"),
                (f"{TOP}/lib/node_modules/npm/bin/npm-cli.js", b"npm-cli", "file"),
                (f"{TOP}/lib/node_modules/npm/bin/npx-cli.js", b"npx-cli", "file"),
            ]
        data = archive_bytes(members)
        (root / "archives").mkdir()
        (root / "archives" / f"{TOP}.tar.xz").write_bytes(data)
        actual = digest or hashlib.sha256(data).hexdigest()
        lock = {"format": 1, "architecture": "amd64", "artifacts": {
            "node": {"version": VERSION, "sha256": actual,
                     "url": f"https://nodejs.org/dist/v{VERSION}/{TOP}.tar.xz"}}}
        (root / "build/gentle-artifacts.lock").write_text(json.dumps(lock))
        return root

    def run_script(self, root, *args):
        return subprocess.run(
            ["python3", str(root / "scripts/stage-node-npm"), *args],
            cwd=root, capture_output=True, text=True, check=False)

    def test_stages_npm_and_wrappers_without_node_binary(self):
        root = self.fixture()
        result = self.run_script(root, str(root / "archives"))
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        npm = root / "config/includes.chroot/opt/gentle/lib/node_modules/npm"
        self.assertTrue((npm / "bin/npm-cli.js").is_file())
        self.assertFalse((root / "config/includes.chroot/opt/gentle/bin/node").exists())
        wrapper = root / "config/includes.chroot/usr/local/bin/npm"
        self.assertIn("/opt/gentle/lib/node_modules/npm/bin/npm-cli.js", wrapper.read_text())
        self.assertEqual(wrapper.stat().st_mode & 0o777, 0o755)

    def test_check_accepts_staged_tree_and_rejects_changes_and_extras(self):
        root = self.fixture()
        self.assertEqual(self.run_script(root, str(root / "archives")).returncode, 0)
        check = self.run_script(root, "--check", str(root / "archives"))
        self.assertEqual((check.returncode, check.stderr), (0, ""))
        npm = root / "config/includes.chroot/opt/gentle/lib/node_modules/npm"
        (npm / "bin/npm-cli.js").write_text("tampered")
        check = self.run_script(root, "--check", str(root / "archives"))
        self.assertEqual(check.returncode, 1)
        self.assertIn("differs", check.stderr)
        (npm / "bin/npm-cli.js").write_text("npm-cli")
        (npm / "extra.js").write_text("extra")
        check = self.run_script(root, "--check", str(root / "archives"))
        self.assertEqual(check.returncode, 1)
        self.assertIn("unexpected", check.stderr)

    def test_rejects_digest_mismatch(self):
        root = self.fixture(digest="0" * 64)
        result = self.run_script(root, str(root / "archives"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("digest", result.stderr)

    def test_rejects_symlink_in_npm_tree(self):
        members = [
            (f"{TOP}/lib/node_modules/npm/bin/npm-cli.js", b"npm-cli", "file"),
            (f"{TOP}/lib/node_modules/npm/link", "../../../../escape", "symlink"),
        ]
        root = self.fixture(members=members)
        result = self.run_script(root, str(root / "archives"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("symlink", result.stderr)
        self.assertFalse((root / "config/includes.chroot/opt/gentle/lib/node_modules/npm/link").exists())


if __name__ == "__main__":
    unittest.main()
