from support import Case


class RootTests(Case):
    def setUp(self):
        super().setUp()
        self.a = self.repo(self.ws / "代码 仓=x")
        self.b = self.repo(self.ws / "b")
        self.check = ("check-root", "--root", self.r, "--init")

    def test_t01_single_and_probe(self):
        args = ("check-root", "--root", self.r.name)
        self.assertEqual(self.cli(*args)["state"], "no-repo")
        (self.a / "说明.txt").write_text("keep")
        for version in ((), ("--version-dir", self.v)):
            data = self.cli(*args, "--code", self.a.name, *version)
            self.assertEqual(data["root"], str(self.r))
            repo = data["repos"]["main"]
            self.assertEqual(repo["path"], str(self.a))
            self.assertIsNone(repo["head"])
            self.assertEqual(repo["head"], data["code_head"])
            self.assertEqual(repo["dirty"], data["code_dirty"])
            self.assertEqual(len(repo["dirty"]), 1)
            self.assertIn("说明.txt", repo["dirty"][0])
            self.assertEqual(repo["rel"], "../../代码 仓=x" if version else None)
            self.assertEqual("code_rel" in data, bool(version))
            self.assertEqual(data.get("code_rel"), repo["rel"])
        self.assertFalse(self.r.exists())

    def test_t02_repeated_code_and_bad_aliases(self):
        (self.a / "note").write_text("keep")
        self.reject(*self.check, "--code", self.a, "--code", self.b, match="--code")
        self.reject(*self.check, "--code", self.a, "--repo", "b=b", match="--code|--repo")
        self.reject(*self.check, "--repo", f"b={self.a}", "--repo", "b=b", match="重复|重名")
        for value in ("=b", "Bad=b", "_abc=b", "a.b=b", "中文=b", "a=", "abc"):
            with self.subTest(value=value):
                self.reject(*self.check, "--repo", value, match="alias|--repo|别名|路径")

    def test_t03_multi_by_alias(self):
        (self.b / "prior").write_text("one")
        head = self.commit(self.b)
        (self.b / "prior").write_text("two")
        a, b = f"0_1-x={self.a.name}", "second=b"
        for first, second in ((a, b), (b, a)):
            data = self.cli(*self.check, "--version-dir", self.v,
                            "--repo", first, "--repo", second)
            self.assertEqual(data["state"], "initialized" if first == a else "ok")
            self.assertFalse({"code_rel", "code_head", "code_dirty"}.intersection(data))
            repos = data["repos"]
            self.assertEqual(set(repos), {"0_1-x", "second"})
            for alias, path, commit in (("0_1-x", self.a, None), ("second", self.b, head)):
                self.assertEqual(repos[alias]["path"], str(path))
                self.assertEqual(repos[alias]["rel"], "../../" + path.name)
                self.assertEqual(repos[alias]["head"], commit)
            self.assertEqual(repos["0_1-x"]["dirty"], [])
            self.assertEqual(repos["second"]["dirty"], [" M prior"])
            self.assertFalse(self.v.exists())

    def test_t04_conflicting_roots(self):
        self.repo(self.r)
        self.reject(*self.check, "--code", self.r, match="AI dev docs|同根")
        sub = self.repo(self.r / "inner")
        self.reject(*self.check, "--code", sub, match="inner|AI dev docs")
        (self.b / "child").mkdir()
        self.reject(*self.check, "--code", self.b / "child", match="child")
        (self.ws / "alias").symlink_to(self.b, target_is_directory=True)
        pair = (*self.check, "--repo", "b=b", "--repo")
        self.reject(*pair, "other=alias", match="重复|相同|同一|other")
        self.repo(self.b / "child")
        self.reject(*pair, "other=b/child", match="嵌套|child|other")
        (self.a / "file").write_text("module")
        self.commit(self.a)
        self.git(self.b, "-c", "protocol.file.allow=always", "submodule", "add", "-q",
                 self.a, "module")
        self.reject(*pair, "other=b/module", match="嵌套|module|other")

    def test_t05_existing_nested(self):
        root = self.repo(self.a / "docs" / self.r.name)
        args = ("check-root", "--root", root, "--code", self.a)
        self.reject(*args, match="忽略|ignore")
        (self.a / ".gitignore").write_text("/docs/AI dev docs/\n")
        self.commit(self.a)
        before = self.snapshot()
        self.assertEqual(self.cli(*args)["state"], "ok")
        self.assertEqual(before, self.snapshot())

    def test_t06_new_directory_rule(self):
        (self.a / ".gitignore").write_text("/docs/AI dev docs/\n")
        self.commit(self.a)
        root = self.a / "docs" / self.r.name
        self.assertEqual(self.cli("check-root", "--init", "--root", root)["state"], "initialized")
        self.assertEqual(self.git(self.a, "status", "--porcelain"), "")

    def test_t06_init_all_ancestors(self):
        middle = self.repo(self.a / "middle")
        root = middle / "docs" / self.r.name
        root.parent.mkdir()
        args = ("check-root", "--init", "--root", root, "--code", self.b)
        # Neither enclosing worktree is in the delivery list.
        self.reject(*args, match="忽略|ignore")
        (middle / ".git/info/exclude").write_text("/docs/AI dev docs/\n")
        self.reject(*args, match="忽略|ignore")
        (self.a / ".git/info/exclude").write_text("/middle/docs/AI dev docs/\n")
        before = self.snapshot()
        self.assertEqual(self.cli(*args)["state"], "initialized")
        self.assertEqual(self.git(root, "rev-parse", "--show-toplevel"), str(root))
        self.assertEqual(before, {p: v for p, v in self.snapshot().items()
                                  if root != self.ws / p and root not in (self.ws / p).parents})

    def test_t06_index_or_head_tracks_files_and_gitlinks(self):
        for mode in ("100644", "160000"):
            with self.subTest(mode=mode):
                outer = self.repo(self.ws / mode)
                (outer / ".gitignore").write_text("/docs/AI dev docs/\n")
                head = self.commit(outer)
                rel = "docs/AI dev docs"
                args = ("check-root", "--init", "--root", outer / rel)
                is_link = mode == "160000"
                oid = head if is_link else self.git(outer, "rev-parse", "HEAD:.gitignore")
                name = rel if is_link else rel + "/old"
                self.git(outer, "update-index", "--add", "--cacheinfo", mode, oid, name)
                self.reject(*args, match="跟踪|索引|gitlink|忽略")
                self.git(outer, "commit", "-qm", "outer tracks docs")
                self.git(outer, "update-index", "--force-remove", "--", name)
                self.reject(*args, match="跟踪|HEAD|gitlink")

    def test_t07_invalid_version(self):
        for path in (self.ws / "elsewhere", self.r, self.r / "2026/iter-7", self.r / "../out",
                     self.r / ".git"):
            with self.subTest(version=path):
                self.reject(*self.check, "--version-dir", path, match="版本|version")
        self.reject("check-root", "--root", self.ws / "wrong", "--init", match="AI dev docs")
        self.repo(self.r)
        self.v.symlink_to(self.b, target_is_directory=True)
        self.reject(*self.check, "--version-dir", self.v, match="版本|version|链接")

    def test_t08_invalid_repo_before_init(self):
        self.reject(*self.check, "--code", "missing", match="missing")
        (self.a / "keep").write_text("preserve")
        self.reject(*self.check, "--version-dir", self.v, "--repo", f"a={self.a}",
                    "--repo", "b=absent", match="absent")
        self.assertFalse(self.r.exists())

    def test_t13_rename_delete_staged_and_query_failure(self):
        for name in ("same", "old file", "delete"):
            (self.b / name).write_text(name)
        self.commit(self.b)
        (self.a / "same").write_text("untracked")
        (self.b / "same").write_text("staged")
        self.git(self.b, "add", "same")
        self.git(self.b, "mv", "old file", "新 名字")
        (self.b / "delete").unlink()
        args = ("check-root", "--root", self.r, "--repo", f"a={self.a}", "--repo", "b=b")
        before = self.snapshot()
        repos = self.cli(*args)["repos"]
        self.assertEqual(repos["a"]["dirty"], ["?? same"])
        dirty = repos["b"]["dirty"]
        self.assertIn("M  same", dirty)
        self.assertIn(" D delete", dirty)
        self.assertTrue(any(s.startswith("R") and "old file" in s and "新 名字" in s for s in dirty))
        self.assertEqual(before, self.snapshot())
        (self.b / ".git/index").write_bytes(b"broken")
        self.reject(*args, "--init", code=4, match="index|status|查询")

    def test_t13_broken_head_is_not_an_empty_repository(self):
        ref = self.b / ".git" / self.git(self.b, "symbolic-ref", "HEAD")
        ref.write_text("broken\n")
        self.reject(*self.check, "--code", self.b, code=4, match="HEAD|ref|查询")
