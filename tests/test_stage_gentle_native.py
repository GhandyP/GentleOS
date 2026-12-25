"""Exercise the native stage and check commands in disposable work trees."""

import base64
import hashlib
import io
import json
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/stage-gentle-native'
USAGE = 'Usage: scripts/stage-gentle-native [--check] ARCHIVE_DIR\n'
VERSION = '1.2.3'
MEMBERS = {
    'node': ('node-v1.2.3-linux-x64.tar.xz', 'node-v1.2.3-linux-x64/bin/node'),
    'engram': ('engram_1.2.3_linux_amd64.tar.gz', 'engram'),
    'gentle-shell-gpui': ('gentle-shell-gpui-1.2.3-linux-x86_64.tar.gz',
                          'gentle-shell-gpui-1.2.3/gentle-shell-gpui'),
    'gentle-ai': ('gentle-ai_1.2.3_linux_amd64.tar.gz', 'gentle-ai'),
    'gentle-pi': ('gentle-pi-1.2.3.tgz', 'package/package.json'),
}


def sri(data):
    return 'sha512-' + base64.b64encode(hashlib.sha512(data).digest()).decode()


def dump(path, data):
    path.write_text(json.dumps(data), encoding='utf-8')


class NativeStagingTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.root = self.work / 'tree'
        self.archives = self.work / 'archives'
        self.archives.mkdir()
        self.script = self.root / 'scripts' / SCRIPT.name
        self.script.parent.mkdir(parents=True)
        if SCRIPT.exists():
            shutil.copy2(SCRIPT, self.script)
        self.runtime = self.root / 'build/gentle-runtime'
        self.runtime.mkdir(parents=True)
        self.dest = self.root / 'config/includes.chroot/opt/gentle/bin'
        self.lock = {'format': 1, 'architecture': 'amd64', 'artifacts': {}}
        self.payloads = {name: name.encode() + b' fixture\0\n' for name in MEMBERS
                         if name != 'gentle-pi'}
        self.payloads['gentle-shell-server'] = b'gentle-shell-server fixture\0\n'
        self.pi = {'name': 'gentle-pi', 'version': VERSION,
                   'bin': {'gentle-shell': 'bin/gentle-shell.mjs'},
                   'engines': {'node': '^22.19.0 || >=23.6.0'}}
        for name, (archive, member) in MEMBERS.items():
            url = f'https://example.invalid/releases/{archive}'
            if name == 'gentle-pi':
                url = f'https://registry.npmjs.org/gentle-pi/-/{archive}'
            self.lock['artifacts'][name] = {'version': VERSION, 'url': url}
            data = json.dumps(self.pi).encode() if name == 'gentle-pi' else self.payloads[name]
            entries = [(member, data), ('other/' + Path(member).name, b'decoy'),
                       ('../../not-staged', b'unrelated')]
            if name == 'gentle-shell-gpui':
                entries.append(('gentle-shell-gpui-1.2.3/gentle-shell-server',
                                self.payloads['gentle-shell-server']))
            self.write_archive(name, entries)
        pin = self.lock['artifacts']['gentle-pi']
        package = {'name': 'fixture-runtime', 'version': '0.0.0', 'private': True,
                   'dependencies': {'gentle-pi': VERSION}}
        dump(self.runtime / 'package.json', package)
        self.npm_lock = {'name': package['name'], 'version': package['version'],
                         'lockfileVersion': 3, 'packages': {
                             '': {k: v for k, v in package.items() if k != 'private'},
                             'node_modules/gentle-pi': {
                                 'version': VERSION, 'resolved': pin['url'],
                                 'integrity': pin['integrity'], 'bin': self.pi['bin'],
                                 'engines': self.pi['engines'],
                             },
                             'node_modules/example': {
                                 'version': '2.3.4', 'resolved': 'https://registry.npmjs.org/example/-/example-2.3.4.tgz',
                                 'integrity': sri(b'fixture dependency'),
                             },
                         }}
        dump(self.runtime / 'package-lock.json', self.npm_lock)

    def repin(self, name):
        path = self.archives / MEMBERS[name][0]
        pin = self.lock['artifacts'][name]
        if name == 'gentle-pi':
            pin['integrity'] = sri(path.read_bytes())
        else:
            pin['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        dump(self.runtime.parent / 'gentle-artifacts.lock', self.lock)

    def write_archive(self, name, entries):
        archive = self.archives / MEMBERS[name][0]
        with tarfile.open(archive, 'w:xz' if archive.suffix == '.xz' else 'w:gz') as tar:
            for member, data in entries:
                info = tarfile.TarInfo(member)
                if isinstance(data, bytes):
                    info.size, info.mode = len(data), 0o755
                    tar.addfile(info, io.BytesIO(data))
                else:
                    info.type, info.linkname = data
                    tar.addfile(info)
        self.repin(name)

    def invoke(self, *args):
        return subprocess.run([sys.executable, '-B', str(self.script), *args], cwd=self.work,
                              capture_output=True, text=True, check=False)

    def assert_result(self, result, status, stderr=''):
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (status, '', stderr))

    def assert_rejected(self, message, *flags):
        self.assert_result(self.invoke(*flags, 'archives'), 1, f'stage-gentle-native: {message}\n')

    def test_usage(self):
        for args in ((), ('--check',), ('--wrong', 'archives'), ('archives', 'extra')):
            with self.subTest(args=args):
                self.assert_result(self.invoke(*args), 2, USAGE)
                self.assertFalse(self.dest.exists())

    def test_stages_only_exact_native_members_then_checks_read_only(self):
        self.assert_result(self.invoke('archives'), 0)
        self.assertEqual({p.name for p in self.dest.iterdir()}, set(self.payloads))
        self.assertEqual({p.name for p in self.work.iterdir()}, {'tree', 'archives'})
        for name, data in self.payloads.items():
            path = self.dest / name
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o755)
        before = self.snapshot()
        self.assert_result(self.invoke('--check', 'archives'), 0)
        self.assert_result(self.invoke('archives'), 0)
        self.assertEqual(self.snapshot(), before)

    def snapshot(self):
        return {p.name: (p.read_bytes(), p.stat().st_mode, p.stat().st_mtime_ns, p.stat().st_ino)
                for p in self.dest.iterdir()}

    def test_each_locked_archive_blocks_staging_on_missing_or_corrupt_input(self):
        for name, (archive, _) in MEMBERS.items():
            with self.subTest(name=name):
                path = self.archives / archive
                original = path.read_bytes()
                path.unlink()
                self.assert_rejected(f'{name}: missing archive {archive}')
                self.assertFalse(self.dest.exists())
                path.write_bytes(original + b'tampering')
                self.assert_rejected(f'{name}: archive digest mismatch')
                self.assertFalse(self.dest.exists())
                path.write_bytes(original)

    def test_all_digests_and_npm_lock_checked_before_reading_tar_members(self):
        (self.archives / MEMBERS['node'][0]).write_bytes(b'not a tar archive')
        self.repin('node')
        pi = self.archives / MEMBERS['gentle-pi'][0]
        original = pi.read_bytes()
        pi.write_bytes(b'bad npm archive')
        self.assert_rejected('gentle-pi: archive digest mismatch')
        pi.write_bytes(original)
        self.npm_lock['packages']['node_modules/gentle-pi']['resolved'] = 'https://wrong.invalid/pi.tgz'
        dump(self.runtime / 'package-lock.json', self.npm_lock)
        self.assert_rejected('npm package-lock.json: gentle-pi pin does not match artifact lock')
        self.assertFalse(self.dest.exists())

    def test_npm_metadata_must_match_locked_input(self):
        package = self.runtime / 'package.json'
        original = package.read_bytes()
        dump(package, {'dependencies': {'gentle-pi': 'latest'}})
        self.assert_rejected('npm package.json: expected exact gentle-pi dependency')
        self.assertFalse(self.dest.exists())
        package.write_bytes(original)
        transitive = self.npm_lock['packages']['node_modules/example']
        original_integrity = transitive.pop('integrity')
        dump(self.runtime / 'package-lock.json', self.npm_lock)
        self.assert_rejected('npm package-lock.json: invalid registry pin for node_modules/example')
        self.assertFalse(self.dest.exists())
        transitive['integrity'] = original_integrity
        self.pi['name'] = 'not-gentle-pi'
        self.write_archive('gentle-pi', [(MEMBERS['gentle-pi'][1], json.dumps(self.pi).encode())])
        self.npm_lock['packages']['node_modules/gentle-pi']['integrity'] = self.lock['artifacts']['gentle-pi']['integrity']
        dump(self.runtime / 'package-lock.json', self.npm_lock)
        self.assert_rejected('gentle-pi: package/package.json does not match npm metadata')
        self.assertFalse(self.dest.exists())

    def test_invalid_lock_metadata_is_rejected(self):
        self.lock['architecture'] = 'arm64'
        dump(self.runtime.parent / 'gentle-artifacts.lock', self.lock)
        self.assert_rejected('artifact lock: expected format 1 for amd64')
        self.assertFalse(self.dest.exists())

    def test_missing_duplicate_and_link_members_are_not_extracted(self):
        member = MEMBERS['gentle-ai'][1]
        for entries in ([('other/' + member, b'wrong')], [(member, b'one'), (member, b'two')],
                        [(member, (tarfile.SYMTYPE, 'other/node'))],
                        [(member, (tarfile.LNKTYPE, 'other/node'))]):
            with self.subTest(entries=entries):
                self.write_archive('gentle-ai', entries)
                self.assert_rejected(f'gentle-ai: expected one regular nonempty member {member}')
                self.assertFalse(self.dest.exists())

    def test_check_revalidates_archive_and_tampered_staged_bytes(self):
        self.assert_result(self.invoke('archives'), 0)
        node = self.dest / 'node'
        node.write_bytes(b'tampering')
        before = self.snapshot()
        self.assert_rejected('node: staged bytes differ from archive', '--check')
        self.assert_rejected('node: staged bytes differ from archive')
        self.assertEqual(self.snapshot(), before)
        (self.archives / MEMBERS['gentle-pi'][0]).write_bytes(b'tampering')
        self.assert_rejected('gentle-pi: archive digest mismatch', '--check')
        self.assertEqual(self.snapshot(), before)

    def test_check_never_stages_and_rejects_wrong_mode_or_link(self):
        self.assert_rejected('node: staged binary is missing', '--check')
        self.assertFalse(self.dest.exists())
        self.assert_result(self.invoke('archives'), 0)
        node = self.dest / 'node'
        node.chmod(0o644)
        before = self.snapshot()
        self.assert_rejected('node: staged binary must be a regular file with mode 0755', '--check')
        self.assertEqual(self.snapshot(), before)
        node.unlink()
        outside = self.work / 'outside'
        outside.write_bytes(self.payloads['node'])
        outside.chmod(0o755)
        node.symlink_to(outside)
        self.assert_rejected('node: staged binary must be a regular file with mode 0755', '--check')
        self.assertTrue(node.is_symlink())
        self.assertEqual(outside.read_bytes(), self.payloads['node'])

    def test_staging_rejects_symlinked_output_ancestor(self):
        outside = self.work / 'outside'
        outside.mkdir()
        (self.root / 'config').symlink_to(outside, target_is_directory=True)
        self.assert_rejected('output path component is not a real directory: config')
        self.assertTrue((self.root / 'config').is_symlink())
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
