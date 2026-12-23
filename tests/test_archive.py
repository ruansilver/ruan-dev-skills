"""归档行为按命令行、真实检出和外部原件核对，独立于脚本内部实现。"""
import hashlib
import json
import re
import shutil

from support import Case


class ArchiveTests(Case):
    def setUp(self):
        super().setUp()
        self.repo(self.r)
        self.v.mkdir()
        self.source = self.ws / "需求 input.txt"
        self.source.write_bytes(b"one\ntwo\n")

    def archive(self, source, pid="P001", commit=True):
        data = self.cli("archive", "--root", self.r, "--version-dir", self.v,
                        "--source", source, "--label", "tests")
        self.assertEqual(data["pid"], pid)
        plan = self.r / data["dir"]
        self.assertEqual(plan.parent, self.v / "plans")
        self.assertRegex(plan.name, rf"^{pid}-\d{{4}}-\d{{2}}-\d{{2}}-tests$")
        self.assertEqual(data["files"], len(self.manifest(plan)["entries"]))
        if commit:
            self.commit(self.r, pid)
        return plan

    @staticmethod
    def manifest(plan):
        return json.loads((plan / "归档清单.json").read_text(encoding="utf-8"))

    def test_t11_pending_name(self):
        plan = self.archive(self.source, commit=False)
        self.reject("archive", "--root", self.r, "--version-dir", self.v,
                    "--source", self.source, code=3, match=re.escape(plan.name))
        self.assertEqual(list(plan.parent.iterdir()), [plan])

    def test_t07_invalid_version(self):
        other = self.repo(self.ws / "other")
        (self.v / "nested").mkdir()
        (self.r / "link").symlink_to(other, target_is_directory=True)
        for root, version in [(self.r, self.v / "nested"), (self.r, self.r),
                              (self.r, other), (self.r, self.r / "link"), (other, other / "v")]:
            with self.subTest(version=version):
                self.reject("archive", "--root", root, "--version-dir", version,
                            "--source", self.source, match="版本|AI dev docs")

    def test_t07_plan_depth_and_root(self):
        good = self.archive(self.source)
        other = self.repo(self.ws / "other")
        for root, v in [(self.r, self.v / "nested"), (self.r, self.r), (other, other / "v")]:
            bad = v / "plans" / good.name
            shutil.copytree(good, bad)
            self.commit(root)
            for args in [("verify", "--root", root), ("same", "--source", self.source),
                         ("same", "--root", root, "--source", self.source)]:
                with self.subTest(plan=bad, args=args):
                    self.reject(*args, "--plan-dir", bad, match="P|plans|版本|AI dev docs")

    def test_t12_same_name_changed_type(self):
        plan = self.archive(self.source)
        directory = self.ws / "alt" / self.source.name
        directory.mkdir(parents=True)
        shutil.copyfile(self.source, directory / self.source.name)
        self.check_different(plan, directory)

    def check_different(self, plan, source):
        before = self.snapshot()
        for extra in [(), ("--root", self.r)]:
            result = self.cli("same", "--source", source, "--plan-dir", plan, *extra, code=1)
            self.assertIs(result["same"], False)
            self.assertTrue(result["problems"])
            self.assertEqual(before, self.snapshot())

    def test_t09_round_trip(self):
        self.git(self.r, "config", "core.autocrlf", "true")
        attrs = self.r / ".gitattributes"
        attrs.write_bytes(b"/.gitattributes -text\n")
        binary, crlf = self.ws / "a.bin", self.ws / "b.txt"
        binary.write_bytes(bytes(range(256)))
        crlf.write_bytes(b"line1\r\nline2\r\n")
        project = self.repo(self.ws / "目录")
        (project / "层 1" / "子层").mkdir(parents=True)
        shutil.copyfile(binary, project / "层 1" / "子层" / binary.name)
        shutil.copyfile(crlf, project / crlf.name)
        sources = [self.source, binary, crlf, project]
        plans = [self.archive(s, f"P{i:03d}") for i, s in enumerate(sources, 1)]
        self.assertIn("/.gitattributes -text", attrs.read_text().splitlines())
        self.assertIn("**/plans/** -text", attrs.read_text().splitlines())

        clone = self.ws / "checkout" / self.r.name
        self.git(self.ws, "clone", "-q", "--no-local", self.r, clone)
        for source, original in zip(sources, plans):
            with self.subTest(source=source):
                plan = clone / original.relative_to(self.r)
                files = ([source] if source.is_file() else
                         [p for p in sorted(source.rglob("*"))
                          if p.is_file() and ".git" not in p.relative_to(source).parts])
                entries = []
                for file in files:
                    data = file.read_bytes()
                    rel = file.relative_to(source if source.is_dir() else source.parent)
                    self.assertEqual((plan / file.relative_to(source.parent)).read_bytes(), data)
                    entries.append({"path": rel.as_posix(), "size": len(data),
                                    "sha256": hashlib.sha256(data).hexdigest()})
                self.assertEqual(self.manifest(plan), {
                    "format": 1, "source_name": source.name,
                    "source_type": "file" if source.is_file() else "directory", "entries": entries})
                result = self.cli("verify", "--root", clone, "--plan-dir", plan)
                self.assertEqual(result["manifest_entries"], len(files))
                for extra in [(), ("--root", clone)]:
                    result = self.cli("same", "--source", source, "--plan-dir", plan, *extra)
                    self.assertIs(result["same"], True)
        (project / crlf.name).rename(project / "层 1" / crlf.name)
        self.check_different(plans[-1], project)

    def test_t10_source_contains_root(self):
        self.reject("archive", "--root", self.r, "--version-dir", self.v,
                    "--source", self.ws, match="资料仓|AI dev docs")

    def test_t10_bad_sources_preserve_previous(self):
        plan = self.archive(self.source)
        link = self.ws / "link"
        link.symlink_to(self.source)
        folder = self.ws / "dir"
        folder.mkdir()
        (folder / "ref").symlink_to(self.source)
        empty = self.ws / "empty"
        empty.mkdir()
        nested = self.ws / "nested"
        (nested / "empty").mkdir(parents=True)
        shutil.copyfile(self.source, nested / "input")
        for source, reason in [(plan / self.source.name, "资料仓|AI dev docs"),
                               (link, "链接"), (folder, "链接"),
                               (nested, "空"), (empty, "空|没有|无可")]:
            with self.subTest(source=source):
                self.reject("archive", "--root", self.r, "--version-dir", self.v,
                            "--source", source, match=reason)

    def test_t10_manifest_name_collision(self):
        conflict = self.ws / "归档清单.json"
        conflict.write_bytes(b"user data")
        self.reject("archive", "--root", self.r, "--version-dir", self.v,
                    "--source", conflict, match="清单")

    def test_t10_ignored(self):
        self.archive(self.source)
        (self.r / ".gitignore").write_text("*.txt\n")
        self.reject("archive", "--root", self.r, "--version-dir", self.v,
                    "--source", self.source, code=4, match="忽略|ignore")

    def test_t10_redirected_plans(self):
        (self.v / "plans").symlink_to(self.ws, target_is_directory=True)
        self.reject("archive", "--root", self.r, "--version-dir", self.v,
                    "--source", self.source, match="plans|链接")

    def test_t12_source_changes(self):
        plan = self.archive(self.source)
        changed = self.ws / "renamed"
        shutil.copyfile(self.source, changed)
        self.check_different(plan, changed)
        self.source.write_bytes(b"two\none\n")
        self.check_different(plan, self.source)
        self.source.unlink()
        self.reject("same", "--plan-dir", plan, "--source", self.source, match="不存在|读取|需求")
        self.cli("verify", "--root", self.r, "--plan-dir", plan)

    def test_t12_integrity(self):
        plan = self.archive(self.source)
        snapshot, manifest = plan / self.source.name, plan / "归档清单.json"
        for path, data in [(snapshot, b"corrupt"), (manifest, b"{}"), (manifest, b"invalid JSON")]:
            with self.subTest(corrupt=path, data=data):
                original = path.read_bytes()
                path.write_bytes(data)
                self.reject_damaged(plan)
                path.write_bytes(original)
        self.git(self.r, "rm", "--cached", "-q", "--", snapshot)
        self.reject_damaged(plan)

    def reject_damaged(self, plan):
        for args in [("verify", "--root", self.r), ("same", "--source", self.source)]:
            self.reject(*args, "--plan-dir", plan, code=4, match="归档|清单|跟踪|提交")
