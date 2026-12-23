from support import Case


class PreflightTests(Case):
    def test_t08_source_before_init(self):
        args = ("check-root", "--root", self.r, "--init", "--version-dir", self.v)
        self.reject(*args, "--source", self.ws, match="包含")
        self.reject(*args, "--source", self.ws / "missing", match="不存在")
        self.reject(*args, "--source", self.v / "input", match="资料仓")
        self.reject("check-root", "--root", self.r, "--init", "--version-dir", self.r / ".git",
                    match="版本")
        self.assertFalse(self.r.exists())

    def test_t12_committed_rewrite_and_deleted_id(self):
        self.repo(self.r)
        self.v.mkdir()
        (self.v / "步骤总览.md").write_bytes(b"init")
        src = self.ws / "original"
        src.write_bytes(b"example")
        args = ("archive", "--root", self.r, "--version-dir", self.v, "--source", src)
        plan = self.r / self.cli(*args)["dir"]
        self.commit(self.r)
        manifest = plan / "归档清单.json"
        manifest.write_bytes(manifest.read_bytes() + b" ")
        self.commit(self.r)
        self.reject("verify", "--root", self.r, "--plan-dir", plan, code=4, match="历史|入库")
        self.git(self.r, "rm", "-rq", "--", plan)
        self.commit(self.r)
        self.reject(*args, code=4, match="历史|缺失")

    def test_t01_relative_dot_from_root(self):
        self.repo(self.r)
        self.ws = self.r
        self.assertEqual(self.cli("check-root", "--root", ".")["state"], "ok")

    def test_t07_other_repo_symlink_and_metadata(self):
        repo = self.repo(self.ws / "code")
        self.reject("check-root", "--root", repo / ".git" / self.r.name,
                    "--init", match="AI dev docs")
        self.repo(self.r)
        (self.r / ".gitattributes").symlink_to(repo / "unrelated")
        self.v.mkdir()
        source = self.ws / "input"
        source.write_bytes(b"keep")
        self.reject("archive", "--source", source, "--root", self.r, "--version-dir", self.v,
                    code=4, match="链接")
