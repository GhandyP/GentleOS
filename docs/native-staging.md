# Native Gentle staging (T3)

Run this in a **disposable build tree**, not the source checkout. The tool uses Python 3's standard library and needs no downloads, npm, or elevated privileges. Copy `scripts/stage-gentle-native`, `build/gentle-artifacts.lock`, `build/gentle-runtime/package.json`, and `build/gentle-runtime/package-lock.json` into the same relative locations in the build tree. Put the five already acquired public archives in one directory under the basenames in the artifact lock URLs. Run from the disposable tree:

```sh
scripts/stage-gentle-native /path/to/archives
scripts/stage-gentle-native --check /path/to/archives
```

`ARCHIVE_DIR` may be absolute or relative to the caller's current directory. The lock, npm metadata, and output paths are relative to the tree containing the script. Both commands are silent on success (`0`), report validation or I/O errors on stderr (`1`), and print usage to stderr on invalid arguments (`2`). Run one command at a time against a tree and archive directory that no other process is editing. If an I/O failure interrupts staging, use a fresh disposable tree.

Both commands validate the format-1 `amd64` artifact lock and check all five compressed archives against their locked digests (SHA-256 for native releases; SHA-512 SRI for `gentle-pi`). Before reading the payload members, they cross-check the exact `gentle-pi` dependency, its version/URL/integrity in npm's package lock, and the registry pin shape of the other npm entries. They also compare the tarball's exact `package/package.json` with the locked Gentle Shell identity, launcher, engine and dependency metadata. This is not an npm dependency installation or an independent publisher-signature check.

Only these exact native members are copied to `config/includes.chroot/opt/gentle/bin` as mode `0755` files. `{version}` comes from the corresponding artifact lock entry.

| Staged file | Exact archive member |
|---|---|
| `node` | `node-v{version}-linux-x64/bin/node` |
| `engram` | `engram` |
| `gentle-shell-gpui` | `gentle-shell-gpui-{version}/gentle-shell-gpui` |
| `gentle-ai` | `gentle-ai` |

Each selected member must be a unique, nonempty regular file. Other members (including the GPUI server, icons and npm package files) are not copied. Input validation runs before any staged files are written. Existing matching files are left alone, conflicting files are rejected before any write, and unrelated output entries are not managed by this tool. `--check` creates nothing: it repeats the source checks and compares the four actual staged files byte for byte against their archive members, including checking for mode `0755` and rejecting linked files. There is no digest stamp.

This unit covers native staging and verification for T3 / S2–S3. It does not stage the npm installation, establish a runnable desktop/session, or wire the stage into `live-build`. Those require separate integration and acceptance evidence.
