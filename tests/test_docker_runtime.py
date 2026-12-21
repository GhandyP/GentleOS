"""Check the Docker runtime image contract without Docker or a Wayland display."""
from pathlib import Path
import os
import socket
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = ROOT / "container/Dockerfile"
IGNORE = ROOT / "container/Dockerfile.dockerignore"
LAUNCH = ROOT / "container/launch"
ENTRYPOINT = ROOT / "container/entrypoint"

class DockerRuntimeTest(unittest.TestCase):
    def test_dockerfile_is_minimal_debian13_runtime(self):
        text = DOCKERFILE.read_text()
        self.assertIn("FROM debian:13-slim", text)
        for package in ("libwebkit2gtk-4.1-0", "libxkbcommon-x11-0",
                        "fonts-dejavu-core", "libgtk-3-0t64", "libstdc++6"):
            self.assertIn(package, text)
        for unwanted in ("greetd", "labwc", "sudo", "docker.io", "live-build"):
            self.assertNotIn(unwanted, text)
        self.assertIn("COPY config/includes.chroot/opt/gentle/bin/ /opt/gentle/bin/", text)
        self.assertIn("COPY config/includes.chroot/opt/gentle/lib/ /opt/gentle/lib/", text)
        self.assertIn("COPY config/includes.chroot/opt/gentle/runtime/ /opt/gentle/runtime/", text)
        self.assertIn('ENTRYPOINT ["/usr/local/bin/gentle-entrypoint"]', text)
        self.assertIn('COPY container/entrypoint /usr/local/bin/gentle-entrypoint', text)
        self.assertNotIn("--privileged", text)

    def test_dockerignore_limits_context_to_staged_payload(self):
        text = IGNORE.read_text()
        self.assertEqual(text.splitlines()[0], "*")
        self.assertIn("!config/includes.chroot/opt/gentle/bin/**", text)
        self.assertIn("!config/includes.chroot/opt/gentle/lib/**", text)
        self.assertIn("!config/includes.chroot/opt/gentle/runtime/**", text)
        self.assertIn("!config/includes.chroot/usr/local/bin/**", text)
        self.assertNotIn(".local-vm", text)

    def test_launcher_rejects_missing_wayland_socket(self):
        with tempfile.TemporaryDirectory() as directory:
            env = {"PATH": os.environ["PATH"], "XDG_RUNTIME_DIR": directory,
                   "WAYLAND_DISPLAY": "missing-wayland"}
            result = subprocess.run(["/bin/sh", str(LAUNCH)], env=env,
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("no Wayland socket", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_image_entrypoint_rejects_missing_wayland_socket(self):
        with tempfile.TemporaryDirectory() as directory:
            env = {"PATH": os.environ["PATH"], "XDG_RUNTIME_DIR": directory,
                   "WAYLAND_DISPLAY": "missing"}
            result = subprocess.run(["/bin/sh", str(ENTRYPOINT)], env=env,
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("no Wayland socket", result.stderr)

    def test_launcher_uses_only_socket_volume_data_and_nonroot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wayland = root / "wayland-test"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                server.bind(str(wayland))
                bin_dir = root / "bin"
                bin_dir.mkdir()
                docker = bin_dir / "docker"
                docker.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$DOCKER_LOG"\n')
                docker.chmod(0o755)
                log = root / "docker.args"
                data = root / "data"
                env = {"PATH": str(bin_dir) + ":/usr/bin:/bin",
                       "XDG_RUNTIME_DIR": str(root),
                       "WAYLAND_DISPLAY": "wayland-test",
                       "GENTLE_DATA_HOME": str(data),
                       "GENTLE_IMAGE": "gentle-test:runtime",
                       "DOCKER_LOG": str(log)}
                result = subprocess.run(["/bin/sh", str(LAUNCH), "--help"], env=env,
                                        capture_output=True, text=True, check=False)
            finally:
                server.close()
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            args = log.read_text().splitlines()
        self.assertEqual(args[0], "run")
        self.assertIn("--rm", args)
        self.assertNotIn("--privileged", args)
        self.assertIn("--user", args)
        self.assertEqual(args[args.index("--user") + 1], f"{os.getuid()}:{os.getgid()}")
        self.assertIn(f"{wayland}:/run/gentle-wayland/wayland-0", args)
        self.assertIn(f"{data}:/data", args)
        volumes = [args[i + 1] for i, value in enumerate(args) if value == "--volume"]
        self.assertEqual(len(volumes), 2)
        self.assertEqual(volumes[0], f"{wayland}:/run/gentle-wayland/wayland-0")
        self.assertEqual(volumes[1], f"{data}:/data")
        joined = " ".join(args)
        self.assertNotIn("docker.sock", joined)
        self.assertNotIn("/var/run", joined)
        self.assertEqual(args[-2:], ["gentle-test:runtime", "--help"])
