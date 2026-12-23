"""Run the public CLI with private Git settings and disposable repositories."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "src/ruan-dev-skills/scripts/devdocs.py"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name).resolve()
        self.r = self.ws / "AI dev docs"
        self.v = self.r / "iter-7"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=str(self.ws), XDG_CONFIG_HOME=str(self.ws), GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="Test", GIT_COMMITTER_NAME="Test",
                        GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_EMAIL="test@example.invalid")

    def git(self, path, *args):
        return subprocess.check_output(["git", "-C", path, *args], env=self.env,
                                       text=True).rstrip("\n")

    def repo(self, path):
        path.mkdir(parents=True, exist_ok=True)
        self.git(path, "init", "-q")
        return path

    def commit(self, path, msg="test"):
        self.git(path, "add", "-A")
        self.git(path, "commit", "-qm", msg)
        return self.git(path, "rev-parse", "HEAD")

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, "-B", SCRIPT, *args], env=self.env,
                                cwd=self.ws, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, (args, result.stderr, result.stdout))
        self.assertNotIn("Traceback", result.stderr)
        return json.loads(result.stdout) if code in (0, 1) else result.stderr

    def snapshot(self):
        # Includes empty directories, Git refs and index, without following links.
        files = {}
        for path in self.ws.rglob("*"):
            content = None
            if path.is_symlink():
                content = os.readlink(path)
            elif path.is_file():
                content = hashlib.sha256(path.read_bytes()).digest()
            files[path.relative_to(self.ws)] = (path.lstat().st_mode, content)
        return files

    def reject(self, *args, code=2, match="."):
        before = self.snapshot()
        message = self.cli(*args, code=code)
        self.assertRegex(message, match)
        after = self.snapshot()
        changed = sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))
        self.assertEqual(changed, [], args)
        return message
