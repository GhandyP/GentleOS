# Debian Gentle Docker runtime (T9)

The runtime image runs Gentle Shell GPUI as an ordinary non-root process inside
minimal Debian 13 userland and displays its window on the Linux host existing
Wayland compositor. It contains no greetd, Labwc, desktop or builder
tooling and never receives host administration.

## Build

Stage the verified payload first, then build from the repository root:

```sh
scripts/stage-gentle-native --stage .local-vm/upstream
scripts/stage-gentle-shell
docker build -f container/Dockerfile -t debian-gentle:runtime .
```

The image inherits the pinned Gentle payload (Node, Gentle AI, Engram, Gentle
Shell GPUI and gentle-pi) and its verified runtime tree. To share the image
without a registry:

```sh
docker save debian-gentle:runtime | gzip > debian-gentle-runtime.tar.gz
docker load < debian-gentle-runtime.tar.gz
```

## Run

From a Wayland session:

```sh
container/launch
```

The image entrypoint `/usr/local/bin/gentle-entrypoint` also refuses to start GPUI without a Wayland socket with an actionable error and exit 2. The launcher refuses to run without a Wayland socket, runs with `--rm`,
`--user $(id -u):$(id -g)`, mounts only the selected Wayland socket
(`$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY`, normally `wayland-0`) and a persistent
data directory at `/data` (default `${XDG_DATA_HOME:-$HOME/.local/share}/debian-gentle`,
override with `GENTLE_DATA_HOME`, image with `GENTLE_IMAGE`). It passes no
`--privileged`, no Docker socket, no host root mount and no host display
server. Network access is the container normal network, needed for AI
provider APIs; provider sign-in stays user-owned.

## Scope and limits

This is the runtime image requested alongside the Live ISO, not the privileged
builder image used by `scripts/build-iso`. Administration of the host from
Gentle is not part of this container; T7/T8 helpers belong to the ISO system
image, and Docker updates replace the image while preserving the `/data`
volume. Runtime display verification is pending until a Wayland test host is
available; the missing-display path is verified.
