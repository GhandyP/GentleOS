import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/build-all"


class BuildAllTests(unittest.TestCase):
    def test_rejects_missing_or_existing_output(self):
        result = subprocess.run([str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp) / "out"
            existing.mkdir()
            result = subprocess.run([str(SCRIPT), str(existing)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("already exists", result.stderr)

    def test_builds_outputs_and_evidence_with_fake_docker(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            repo = temp / "repo"
            repo.mkdir()
            (repo / "scripts").mkdir()
            (repo / "build/gentle-runtime").mkdir(parents=True)
            (repo / "container").mkdir()
            (repo / "container/Dockerfile").write_text("FROM scratch\n")
            (repo / "scripts/build-all").write_text(SCRIPT.read_text())
            (repo / "scripts/build-all").chmod(0o755)
            shutil.copy2(ROOT / "scripts/build-iso-isolated", repo / "scripts/build-iso-isolated")
            for rel in ("auto/config", "config/includes.chroot/d.x", "config/package-lists/base.list.chroot",
                        "scripts/build-iso", "build/gentle-runtime/package.json"):
                path = repo / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("x\n")
            (repo / "scripts/verify-gentle-artifacts").write_text("#!/bin/sh\nexit 0\n")
            (repo / "scripts/verify-gentle-artifacts").chmod(0o755)
            (repo / "build/gentle-payload.tree").write_text("# gentle-payload-tree 1\n")
            (repo / "build/gentle-artifacts.lock").write_text(json.dumps({"artifacts": {
                "gentle-shell-gpui": {"version": "0.1.35", "sha256": "a" * 64},
                "gentle-ai": {"version": "5.2.0", "sha256": "b" * 64},
                "engram": {"version": "3.7.2", "sha256": "c" * 64},
                "node": {"version": "24.23.0", "sha256": "d" * 64},
                "gentle-pi": {"version": "5.2.1"},
            }}))
            (repo / "build/gentle-payload.lock").write_text(json.dumps({"format": 1}))
            (repo / "build/gentle-runtime/package.json").write_text("{}")
            (repo / "build/gentle-runtime/package-lock.json").write_text(json.dumps({"packages": {
                "": {}, "node_modules/x": {"version": "1.0.0", "resolved": "https://example/x.tgz", "integrity": "sha512-abc"}
            }}))
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            docker = bin_dir / "docker"
            docker.write_text(
                "#!/bin/sh\n"
                "set -eu\n"
                "if [ \"$1\" = run ]; then\n"
                "  outdir=\"\"\n"
                "  prev=\"\"\n"
                "  for arg in \"$@\"; do\n"
                "    if [ \"$prev\" = \"--volume\" ]; then\n"
                "      case \"$arg\" in *:/out) outdir=${arg%:/out} ;; esac\n"
                "    fi\n"
                "    prev=\"$arg\"\n"
                "  done\n"
                "  if [ -n \"$outdir\" ]; then\n"
                "    printf 'iso-bytes' > \"$outdir/live-image-amd64.hybrid.iso\"\n"
                "    printf 'a\\nb\\n' > \"$outdir/filesystem.packages\"\n"
                "  else\n"
                "    printf 'v24.23.0\\nnpm 11.21.3\\n'\n"
                "  fi\n"
                "elif [ \"$1\" = build ]; then\n"
                "  :\n"
                "elif [ \"$1\" = image ] && [ \"$2\" = inspect ]; then\n"
                "  case \"$5\" in *Size*) printf '1234\\n' ;; *) printf 'sha256:abc\\n' ;; esac\n"
                "elif [ \"$1\" = save ]; then\n"
                "  printf 'tar-bytes'\n"
                "else\n"
                "  exit 1\n"
                "fi\n"
            )
            docker.chmod(0o755)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "t"], cwd=repo, check=True)
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "fixture"], cwd=repo, check=True)
            out = temp / "out"
            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            result = subprocess.run([str(repo / "scripts/build-all"), str(out)], cwd=repo, capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((out / "live-image-amd64.hybrid.iso").is_file())
            self.assertTrue((out / "debian-gentle-runtime.tar.gz").is_file())
            self.assertTrue((out / "SHA256SUMS").is_file())
            self.assertIn("v24.23.0", (out / "docker-smoke.txt").read_text())
            meta = json.loads((out / "build-metadata.json").read_text())
            self.assertEqual(meta["docker_image_id"], "sha256:abc")
            self.assertGreater(meta["docker_archive_size_bytes"], 0)
            sbom = json.loads((out / "SBOM.json").read_text())
            self.assertEqual(sbom["debian_packages"]["count"], 2)
            self.assertTrue(any(c["name"] == "gentle-shell-gpui" for c in sbom["components"]))


if __name__ == "__main__":
    unittest.main()
