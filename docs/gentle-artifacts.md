# Gentle Live ISO artifact qualification

These are candidate inputs, **not** an approved staging manifest. The three Linux `amd64` archives downloaded from the exact GitHub release tags matched the checksums published with their releases. No archive has been included in a Live image. Static ELF inspection found an `x86-64` GPUI build that references GLIBC up to `2.35` and links WebKitGTK 4.1, GTK 3, libsoup 3, XCB and xkbcommon among its dependencies. Gentle AI and Engram showed no ELF interpreter or `DT_NEEDED` libraries. This is not a runtime check on Debian 13.

| Component | Version | Archive | SHA-256 |
|---|---|---|---|
| [Gentle Shell GPUI](https://github.com/Gentleman-Programming/gentle-shell-gpui/releases/tag/v0.1.35) | `0.1.35` | `gentle-shell-gpui-0.1.35-linux-x86_64.tar.gz` | `3ef966d1d329155d421a6ae3d51e6434bfe51d3a026b0ddbe4a31bd921b68df7` |
| [Gentle AI](https://github.com/Gentleman-Programming/gentle-ai/releases/tag/v5.2.0) | `5.2.0` | `gentle-ai_5.2.0_linux_amd64.tar.gz` | `da6615388351f0ace4086dd02b330eada49e1e8bbc544ffcab8243ecff51d7c0` |
| [Engram](https://github.com/Gentleman-Programming/engram/releases/tag/v3.7.2) | `3.7.2` | `engram_3.7.2_linux_amd64.tar.gz` | `8db9d5db1c1574b8b830aac4ffbe86c024014aed6b9a3f0406ac3361a152cdf0` |

The `gentle-pi` 5.2.1 tarball matched its registry SHA-512, `sha512-t6cSWs4OwWJcdtQmY0oXvE/RrwPPLSUinis80Wl+2pUSHbeTbNQHR9ca0hNneFFEqaiEOU8KMVzFIRrXl+3+kg==`. It supplies `gentle-shell` and requires Node.js `^22.19.0 || >=23.6.0`. The [Node.js 24.23.0 Linux x64 release](https://nodejs.org/dist/v24.23.0/) matched SHA-256 `2fc22187ff0f84142061112bb34fa8e1f5161172f0735b8aa98ba45917fa2369` from its signed checksum list; `gpgv` verified the signature with the project's release keyring. The npm dependency graph is recorded in `build/gentle-runtime/package-lock.json` (202 entries with npm registry URLs and integrity fields). `npm ci --ignore-scripts` materialized 184 applicable Linux packages from those entries in a disposable directory. npm reported a `node-domexception` deprecation; this was not an install failure.

The verified `gentle-pi` archive contains a postinstall that sets up a package-local Gentle AI binary and manifest. Its source pins the native version to `5.2.0` and documents fixed archive and executable digests. Running its targeted native setup in the disposable directory installed the package-local binary without changing host Pi settings. That binary reported `gentle-ai 5.2.0`, and the launcher reported `gentle-shell 5.2.1` / `pi 1.8.0` with an isolated agent home. The actual archives match `build/gentle-artifacts.lock`. This does not verify installed first-run behavior, Engram integration or the staged Live payload.

The Gentle AI release provides `checksums.txt.minisig`; the signature file was downloaded, but signature verification has **not** been performed. Matching the release's own checksum is not independent publisher-signature verification. Determine trusted keys, available verification methods and redistribution terms before accepting each candidate. Do not propagate archive contents into the image until a staging allowlist and a verifier for the actual staged payload exist.

## Full staged tree gate (T3)

`build/gentle-payload.tree` records every regular file and symlink under `config/includes.chroot/opt/gentle` with its SHA-256 and mode (symlinks record their target). `scripts/verify-gentle-artifacts --check-staged` now also:

- rejects any missing, extra or special file under the payload tree;
- rejects modified contents or modes;
- rejects symlinks whose target is absolute, differs from the manifest, or resolves outside `opt/gentle`;
- rejects extra or missing wrappers in `usr/local/bin`;
- checks every locked npm package version and the package-local Gentle AI binary/integrity manifest.

Regenerate the tree manifest only after staging verified artifacts, from the repository root:

```sh
python3 - <<'PY'
import hashlib, os, stat
from pathlib import Path
root = Path('.').resolve(); chroot = root / 'config/includes.chroot'
entries = []
for dirpath, dirnames, filenames in os.walk(chroot / 'opt/gentle', followlinks=False):
    current = Path(dirpath)
    for name in list(dirnames):
        p = current / name
        if p.is_symlink():
            dirnames.remove(name); filenames.append(name)
    for name in filenames:
        p = current / name
        rel = p.relative_to(chroot).as_posix()
        info = p.lstat()
        if stat.S_ISLNK(info.st_mode):
            entries.append(f'l {rel} {os.readlink(p)}')
        else:
            h = hashlib.sha256()
            with p.open('rb') as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b''):
                    h.update(chunk)
            entries.append(f'f {rel} {h.hexdigest()} {stat.S_IMODE(info.st_mode):04o}')
(root / 'build/gentle-payload.tree').write_text('# gentle-payload-tree 1\n' + '\n'.join(sorted(entries)) + '\n')
PY
```
