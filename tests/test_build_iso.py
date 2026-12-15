"""Check the Debian Live configuration through the lb command boundary."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class LiveConfigTest(unittest.TestCase):
    def test_configures_the_debian_13_live_base(self):
        with tempfile.TemporaryDirectory() as directory:
            lb = Path(directory) / 'lb'
            lb.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            lb.chmod(0o755)
            result = subprocess.run(
                ['/bin/sh', str(ROOT / 'auto/config')], cwd=ROOT,
                env=dict(os.environ, PATH=directory), capture_output=True,
                text=True, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        self.assertEqual(result.stdout.splitlines(), [
            'config', 'noauto', '--mode', 'debian', '--distribution', 'trixie',
            '--architectures', 'amd64', '--binary-images', 'iso-hybrid',
            '--security', 'true', '--updates', 'true', '--debian-installer', 'none',
        ])


class BuildEntryPointTest(unittest.TestCase):
    def run_build(self, verifier_exit):
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory)
            scripts = fixture / 'scripts'
            scripts.mkdir()
            wrapper = scripts / 'build-iso'
            source = ROOT / 'scripts/build-iso'
            if source.exists():
                wrapper.write_bytes(source.read_bytes())
            verifier = scripts / 'verify-gentle-artifacts'
            if verifier_exit is not None:
                verifier.write_text(f'#!/bin/sh\nprintf "verify %s\\n" "$*"\nexit {verifier_exit}\n')
                verifier.chmod(0o755)
            lb = fixture / 'lb'
            lb.write_text('#!/bin/sh\nprintf "lb %s\\n" "$*"\n')
            lb.chmod(0o755)
            return subprocess.run(
                ['/bin/sh', str(wrapper)], cwd=fixture,
                env=dict(os.environ, PATH=str(fixture)), capture_output=True,
                text=True, check=False,
            )

    def test_missing_verifier_refuses_before_lb(self):
        result = self.run_build(verifier_exit=None)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, '', 'build-iso: missing executable scripts/verify-gentle-artifacts\n'))

    def test_rejected_payload_never_invokes_lb(self):
        result = self.run_build(verifier_exit=7)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (7, 'verify --check-staged\n', ''))

    def test_verified_payload_configures_then_builds(self):
        result = self.run_build(verifier_exit=0)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (0, 'verify --check-staged\nlb config\nlb build\n', ''))


if __name__ == '__main__':
    unittest.main()
