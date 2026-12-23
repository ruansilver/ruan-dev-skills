import json
import subprocess
import sys

from support import Case, ROOT

NAME = "ruan-dev-skills"
SRC = ROOT / "src" / NAME
RUNTIME = {"SKILL.md", "agents/openai.yaml", "assets/dev-protocol.md",
           "assets/relay-prompt.md", "scripts/devdocs.py"}


class InstallTests(Case):
    def setUp(self):
        super().setUp()
        self.skills = self.ws / "本地 skills"
        self.target = self.skills / NAME

    def install(self, *args, error=None):
        before = self.snapshot()
        result = subprocess.run([sys.executable, "-B", ROOT / "install/install.py",
                                 "--skills-dir", self.skills, *args], cwd=self.ws,
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1 if error else 0, result.stderr)
        if error:
            self.assertIn(error, result.stderr)
        if error or "--check" in args:
            self.assertEqual(before, self.snapshot())

    def test_t14_install_repeat_check_and_use(self):
        self.install("--check", error="缺失")
        self.install()
        paths = {p.relative_to(self.target).as_posix() for p in self.target.rglob("*") if p.is_file()}
        self.assertEqual(paths, RUNTIME)
        before = self.snapshot()
        self.install()
        self.install("--check")
        self.assertEqual(before, self.snapshot())
        for name in RUNTIME:
            self.assertEqual((self.target / name).read_bytes(), (SRC / name).read_bytes())
        result = subprocess.check_output([sys.executable, self.target / "scripts/devdocs.py",
                                          "check-root", "--root", self.r], cwd=self.ws, env=self.env)
        self.assertEqual(json.loads(result)["state"], "no-repo")

    def test_t14_upgrade_initial_release(self):
        self.upgrade("2783db7d341f4f4211852dd42e2eb859b6b3782b")

    def test_t14_upgrade_legacy(self):
        self.upgrade("c5fbff487831856bd4bce198d6d3fb06772b4d7f")

    def upgrade(self, ref):
        # Live Git fixtures are optional for an exported source tree without history.
        if subprocess.run(["git", "-C", ROOT, "cat-file", "-e", ref],
                          env=self.env, capture_output=True).returncode:
            self.skipTest("需要仓库 2.0 历史")
        for name in RUNTIME:
            old = subprocess.check_output(["git", "-C", ROOT, "show", f"{ref}:src/{NAME}/{name}"],
                                          env=self.env)
            p = self.target / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(old)
        other = self.skills / "other" / "SKILL.md"
        other.parent.mkdir()
        user = self.target / "local.txt"
        for p in (other, user):
            p.write_bytes(b"keep")
        prompt = self.target / "assets/relay-prompt.md"
        self.assertEqual(prompt.read_bytes(), (SRC / "assets/relay-prompt.md").read_bytes())
        self.install("--check", error="更新")
        self.install()
        self.install("--check")
        for p in (other, user):
            self.assertEqual(p.read_bytes(), b"keep")
        for name in RUNTIME:
            self.assertEqual((self.target / name).read_bytes(), (SRC / name).read_bytes())

    def test_t14_conflict_or_symlink(self):
        self.target.mkdir(parents=True)
        local = self.target / "SKILL.md"
        local.write_bytes(b"private")
        self.install(error="本地修改")
        local.unlink()
        (self.target / "assets").symlink_to(self.ws, target_is_directory=True)
        self.install(error="链接")
