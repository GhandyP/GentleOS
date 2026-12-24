import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class IsolatedBuilderResumeTests(unittest.TestCase):
    def fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        repo = root / "repo"
        (repo / "scripts").mkdir(parents=True)
        (repo / "scripts/build-iso-isolated").write_text((ROOT / "scripts/build-iso-isolated").read_text())
        (repo / "scripts/build-iso-isolated").chmod(0o755)
        for rel in (
            "auto/config",
            "config/includes.chroot/file",
            "config/package-lists/base.list.chroot",
            "build/gentle-payload.lock",
            "build/gentle-payload.tree",
            "build/gentle-artifacts.lock",
            "build/gentle-runtime/package.json",
            "build/gentle-runtime/package-lock.json",
            "scripts/verify-gentle-artifacts",
            "scripts/build-iso",
        ):
            path = repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x\n")
        out = root / "out"
        out.mkdir()
        log = root / "docker.log"
        fake = root / "docker"
        fake.write_text(
            "#!/bin/sh\n"
            f"printf '%s\\n' \"$*\" >> '{log}'\n"
            "if [ \"$1\" = inspect ]; then\n"
            "  case \"${FAKE_STATE:-absent}\" in\n"
            "    running) printf 'running\\n'; exit 0 ;;\n"
            "    exited) printf 'exited\\n'; exit 0 ;;\n"
            "    *) exit 1 ;;\n"
            "  esac\n"
            "fi\n"
            "exit 0\n"
        )
        fake.chmod(0o755)
        return repo, out, log, fake

    def run_script(self, repo, fake, out, state):
        env = os.environ.copy()
        env["GENTLE_DOCKER"] = str(fake)
        env["FAKE_STATE"] = state
        return subprocess.run(
            [str(repo / "scripts/build-iso-isolated"), str(out)],
            cwd=repo, env=env, capture_output=True, text=True, timeout=15,
        )

    def test_absent_container_creates_persistent_nonprivileged_builder(self):
        repo, out, log, fake = self.fixture()
        result = self.run_script(repo, fake, out, "absent")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = log.read_text().splitlines()
        run = next(line for line in calls if line.startswith("run "))
        self.assertNotIn("--privileged", run)
        self.assertIn("--cap-add SYS_ADMIN", run)
        self.assertIn(":/src/config:ro", run)
        self.assertIn(f"{out}:/out", run)
        self.assertNotIn("--rm", run)
        self.assertTrue(any(line.startswith("rm gentle-iso-build-") for line in calls))

    def test_stopped_container_is_resumed_instead_of_recreated(self):
        repo, out, log, fake = self.fixture()
        result = self.run_script(repo, fake, out, "exited")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = log.read_text().splitlines()
        self.assertTrue(any(line.startswith("start -a gentle-iso-build-") for line in calls))
        self.assertFalse(any(line.startswith("run ") for line in calls))
        self.assertIn("resuming stopped container", result.stderr)

    def test_running_container_refuses_parallel_build(self):
        repo, out, log, fake = self.fixture()
        result = self.run_script(repo, fake, out, "running")
        self.assertEqual(result.returncode, 1)
        self.assertIn("already running", result.stderr)


if __name__ == "__main__":
    unittest.main()
