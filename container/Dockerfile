# Debian Gentle runtime image: Gentle Shell GPUI inside a minimal Debian 13
# userland. It is a client of the host existing Wayland compositor; no display
# manager, compositor or desktop is installed. Build after staging the verified
# payload with scripts/stage-gentle-native and scripts/stage-gentle-shell.
FROM debian:13-slim

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    PATH=/usr/local/bin:/opt/gentle/bin:/usr/bin:/bin

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates \
      fonts-dejavu-core \
      libcairo2 \
      libegl1 \
      libgl1 \
      libgl1-mesa-dri \
      libgstreamer1.0-0 \
      libgstreamer-plugins-base1.0-0 \
      libgtk-3-0t64 \
      libstdc++6 \
      libwayland-client0 \
      libwayland-egl1 \
      libwebkit2gtk-4.1-0 \
      libxcb1 \
      libxkbcommon-x11-0 \
      libxkbcommon0 \
 && rm -rf /var/lib/apt/lists/*

COPY config/includes.chroot/opt/gentle/bin/ /opt/gentle/bin/
COPY config/includes.chroot/opt/gentle/lib/ /opt/gentle/lib/
COPY config/includes.chroot/opt/gentle/runtime/ /opt/gentle/runtime/
COPY config/includes.chroot/usr/local/bin/ /usr/local/bin/
COPY container/entrypoint /usr/local/bin/gentle-entrypoint
RUN chmod 0755 /opt/gentle/bin/* /usr/local/bin/*

WORKDIR /data
ENTRYPOINT ["/usr/local/bin/gentle-entrypoint"]
