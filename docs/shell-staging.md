# Gentle Shell npm runtime staging

Run after `scripts/stage-gentle-native`, in a disposable build tree. The runtime source must be a clean directory produced from the locked `build/gentle-runtime/package-lock.json` with `npm ci --ignore-scripts` under the pinned Node.js 24.23.0 archive (no lifecycle scripts, no user profile or cache outside the isolated workspace).

```sh
scripts/stage-gentle-native /path/to/archives
scripts/stage-gentle-shell /path/to/clean-runtime
scripts/stage-node-npm /path/to/archives
scripts/verify-gentle-artifacts --check-staged
```

`stage-gentle-shell` validates that `package.json` and `package-lock.json` match `build/gentle-runtime/`, checks the `gentle-pi` version against `build/gentle-artifacts.lock`, compares the package-local `.gentle-ai/v5.2.0/gentle-ai` binary and `integrity.json` with the staged native Gentle AI binary and pinned archive digest, then copies the runtime tree into `config/includes.chroot/opt/gentle/runtime` and writes command wrappers into `config/includes.chroot/usr/local/bin/`. Those generated paths are Git-ignored.

`verify-gentle-artifacts --check-staged` refuses image assembly unless staged native binaries, runtime metadata, the package-local Gentle AI match, the wrappers and all locked npm package directories match the committed `build/gentle-payload.lock` and npm metadata. The payload lock contains the verified binary digests and wrapper digests; the npm lock pins every package URL and integrity value.

`stage-node-npm` verifies the locked Node archive SHA-256, extracts only the regular npm tree into `/opt/gentle/lib/node_modules/npm`, rejects symlinks and unsafe paths, and writes the `npm` and `npx` wrappers. `--check` rejects modified, missing or extra staged entries. The source archive is the locked Node archive; the `npm` version currently staged is 11.21.3.

The wiring inside the image (`/opt/gentle`, `/usr/local/bin` on the default `PATH`, GUI libraries from Debian packages) still requires runtime verification on the generated ISO.
