#!/usr/bin/env python3
"""ruan-dev-skills 2.1 · 仓库预检与原件归档（Python 3.8+、Git）。"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_NAME = "AI dev docs"
MANIFEST = "归档清单.json"
PLAN = re.compile(r"P([0-9]{3,})-.+")
ALIAS = re.compile(r"[a-z0-9][a-z0-9_-]*")


def fail(message: str, code: int = 2) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def emit(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def git(root: Path, *args: str, ok=(0,), data=None) -> bytes:
    """Keep filenames as bytes until after splitting on NUL. Never refresh the index."""
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(root), *args], input=data,
        capture_output=True, env=dict(os.environ, LC_ALL="C"),
    )
    if result.returncode not in ok or (result.returncode and result.stderr):
        detail = os.fsdecode(result.stderr).strip() or f"exit {result.returncode}"
        fail(f"请检查 {root} 的 Git {' '.join(args)} 查询或权限：{detail}", 4)
    return result.stdout


def records(raw: bytes) -> list[str]:
    return [os.fsdecode(x) for x in raw.split(b"\0") if x]


def top(path: Path) -> Path:
    if not path.is_dir() or not any(os.path.lexists(p / ".git") for p in (path, *path.parents)):
        fail(f"找不到 Git 工作树，请提供已有仓库路径：{path}")
    return Path(os.fsdecode(git(path, "rev-parse", "--show-toplevel")[:-1])).resolve()


def require_root(path: Path) -> None:
    actual = top(path)
    if actual != path:
        fail(f"请指定独立 Git 根：{path} 实际属于 {actual}")


def head(path: Path) -> str | None:
    oid = git(path, "rev-parse", "--verify", "-q", "HEAD^{commit}", ok=(0, 1)).strip()
    if oid:
        return oid.decode("ascii")
    ref = os.fsdecode(git(path, "symbolic-ref", "HEAD")).strip()
    if not ref.startswith("refs/heads/") or git(path, "rev-parse", "--verify", "-q", ref, ok=(0, 1)):
        fail(f"{path} 的 HEAD 损坏，请核对 Git 历史", 4)
    return None


def status(path: Path, *paths: str):
    raw = git(path, "--literal-pathspecs", "status", "--porcelain=v1", "-z",
              "--untracked-files=all", "--ignore-submodules=none", "--", *paths)
    fields = iter(records(raw))
    for item in fields:
        xy, name = item[:2], item[3:]
        old = next(fields) if set(xy) & {"R", "C"} else None
        yield xy, name, old


def check_outer(root: Path) -> None:
    for outer in root.parents:
        if not os.path.lexists(outer / ".git"):
            continue
        require_root(outer)
        rel = root.relative_to(outer).as_posix()
        indexed = git(outer, "--literal-pathspecs", "ls-files", "--stage", "-z", "--", rel)
        committed = head(outer) and git(
            outer, "--literal-pathspecs", "ls-tree", "-r", "-z", "HEAD", "--", rel)
        if indexed or committed:
            fail(f"外层仓 {outer} 的索引或 HEAD 已跟踪 {rel}（含 gitlink），请另选资料仓")
        # check-ignore takes pathnames, not literal pathspec magic. Keep the directory slash.
        ignored = git(outer, "check-ignore", "-z", "--stdin", ok=(0, 1),
                      data=os.fsencode("./" + rel + "/") + b"\0")
        if not ignored:
            fail(f"外层仓 {outer} 未忽略 {rel}/，请确认隔离或选择平级资料仓")


def root_path(raw: str, *, probe=False) -> Path:
    path = Path(raw)
    root = path.resolve()
    if not raw or root.name != ROOT_NAME or path.is_symlink() or ".git" in root.parts:
        fail(f"请指定独立的 AI dev docs 目录：{path} → {root}")
    if root.exists() and not root.is_dir():
        fail(f"资料仓路径不是目录：{root}")
    if not probe or os.path.lexists(root / ".git"):
        require_root(root)
    check_outer(root)
    return root


def version_path(root: Path, raw: str, *, probe=False) -> Path:
    path = Path(raw)
    version = path.resolve()
    if (not raw or version.parent != root or path.is_symlink()
            or version.name.lower() == ".git" or (version.exists() and not version.is_dir())
            or os.path.lexists(version / ".git")):
        fail(f"版本目录必须是 {root} 直接下属的普通目录：{path} → {version}")
    if not probe and not version.is_dir():
        fail(f"请先创建版本目录：{version}")
    return version


def mappings(args):
    if len(args.code) > 1 or (args.code and args.repo):
        fail("--code 只能使用一次，且与 --repo 互斥；多仓请重复 --repo")
    paths = {}
    for item in args.repo or [f"main={path}" for path in args.code]:
        alias, _, value = item.partition("=")
        if not ALIAS.fullmatch(alias) or not value.strip() or alias in paths:
            fail(f"非法或重复 alias / 空路径：{item!r}，请使用唯一的 --repo alias=路径")
        paths[alias] = Path(value).resolve()
    return paths


def check_code(path: Path, version: Path | None) -> dict:
    require_root(path)
    rel = None
    if version:
        try:
            rel = Path(os.path.relpath(path, version)).as_posix()
        except ValueError:
            fail(f"无法从版本目录 {version} 相对定位 {path}，请调整布局")
    dirty = []
    for xy, name, old in status(path):
        dirty.append(xy + " " + (f"{old} -> " if old else "") + name)
    return dict(path=str(path), rel=rel, head=head(path), dirty=dirty)


def cmd_check_root(args):
    paths = mappings(args)
    root = root_path(args.root, probe=True)
    version = version_path(root, args.version_dir, probe=True) if args.version_dir is not None else None
    repos = {}
    for alias, path in paths.items():
        if path == root or root in path.parents:
            fail(f"代码仓 {alias}={path} 不能和 {root} 同根或位于资料仓内")
        for other in repos:
            previous = paths[other]
            if path == previous or previous in path.parents or path in previous.parents:
                fail(f"重复或嵌套代码仓：{alias}={path} 与 {other}={previous}，请分别登记独立根")
        repos[alias] = check_code(path, version)
    if args.source is not None:
        source_files(args.source, root)
    state = "ok" if os.path.lexists(root / ".git") else "no-repo"
    if args.init and state == "no-repo":
        root.mkdir(parents=True, exist_ok=True)
        git(root, "init", "-q")
        root_path(args.root)
        state = "initialized"
    result = dict(root=str(root), state=state, repos=repos)
    if args.code:
        result.update(code_head=repos["main"]["head"], code_dirty=repos["main"]["dirty"])
        if version:
            result["code_rel"] = repos["main"]["rel"]
    emit(result)


def files_in(base: Path, *, source=False) -> dict[str, Path]:
    """Only the input root's own .git directory may be omitted."""
    code = 2 if source else 4

    def visit(path):
        if path.is_symlink():
            fail(f"禁止符号链接，请核对原件：{path}", code)
        if path.is_file():
            yield (path.name if path == base else path.relative_to(base).as_posix()), path
        elif path.is_dir():
            children = []
            for child in path.iterdir():
                if child.name.lower() == ".git":
                    if source and path == base and child.is_dir() and not child.is_symlink():
                        continue
                    fail(f"无法归档嵌套 Git 元数据或链接：{child}", code)
                children.append(child)
            if not children:
                fail(f"Git 无法表达空目录，请核对或补充占位文件：{path}", code)
            for child in children:
                yield from visit(child)
        else:
            fail(f"文件不存在或不是常规文件，请核实：{path}", code)

    return dict(visit(base))


def source_files(raw: str, root: Path):
    path = Path(raw)
    if not raw or path.is_symlink():
        fail(f"请输入真实路径，禁止符号链接：{path}")
    source = path.resolve()
    if source == root or root in source.parents or any(p.name == ROOT_NAME for p in source.parents):
        fail(f"禁止从 AI dev docs 资料仓内部再次摄取：{source}")
    if source in root.parents:
        fail(f"输入目录包含资料仓 {root}，请缩小需求范围：{source}")
    if source.name in {MANIFEST, ROOT_NAME, ".git"}:
        fail(f"输入名称与保留路径冲突：{source.name}，请另选原件")
    return source, files_in(source, source=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def entries(files):
    return [dict(path=name, size=p.stat().st_size, sha256=sha256(p))
            for name, p in sorted(files.items())]


def next_pid(root, plans):
    rel = plans.relative_to(root).as_posix()
    if plans.is_symlink() or (plans.exists() and not plans.is_dir()) or os.path.lexists(plans / ".git"):
        fail(f"请核对 plans 路径，禁止链接或独立子仓：{plans}")
    names = {p.name for p in plans.iterdir() if PLAN.fullmatch(p.name)} if plans.exists() else set()
    tracked = records(git(root, "--literal-pathspecs", "ls-files", "-z", "--", rel))
    pending = names - {Path(p).relative_to(rel).parts[0] for p in tracked if p.startswith(rel + "/")}
    for _, name, old in status(root, rel):
        for item in (name, old):
            if item and item.startswith(rel + "/"):
                directory = Path(item).relative_to(rel).parts[0]
                if PLAN.fullmatch(directory):
                    pending.add(directory)
    if pending:
        fail("plans/ 下存在未提交的 P 目录，请先核实归属：\n" + "\n".join(sorted(pending)), 3)
    if head(root):
        deleted = records(git(root, "--literal-pathspecs", "log", "--no-renames", "--diff-filter=D",
                              "--format=", "--name-only", "-z", "--", rel))
        for path in deleted:
            if path.startswith(rel + "/") and PLAN.fullmatch(Path(path).relative_to(rel).parts[0]):
                fail(f"历史归档发生删除，请核实后再分配编号：{path}", 4)
    ids = [int(PLAN.fullmatch(name)[1]) for name in names]
    if len(set(ids)) != len(ids):
        fail(f"已有 P 编号重复，请核实 {plans}", 4)
    return f"P{max(ids, default=0) + 1:03d}"


def set_scoped_attributes(root):
    path = root / ".gitattributes"
    if path.is_symlink():
        fail(f"属性文件为符号链接，请核对：{path}", 4)
    content = path.read_bytes() if path.exists() else b""
    rule = b"**/plans/** -text"
    if rule not in content.splitlines():
        with path.open("ab") as stream:
            if content and not content.endswith(b"\n"):
                stream.write(b"\n")
            stream.write(rule + b"\n")


def cmd_archive(args):
    root = root_path(args.root)
    version = version_path(root, args.version_dir)
    plans = version / "plans"
    pid = next_pid(root, plans)
    source, files = source_files(args.source, root)
    label = re.sub(r"[^\w-]+", "-", args.label).strip("-")[:30] or "input"
    plan = plans / f"{pid}-{dt.date.today().isoformat()}-{label}"
    inner = plan / source.name
    manifest = dict(format=1, source_name=source.name,
                    source_type="file" if source.is_file() else "directory", entries=entries(files))
    created = not plans.exists()
    plan.mkdir(parents=True)
    try:
        for name, path in files.items():
            target = inner if source.is_file() else inner / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target, follow_symlinks=False)
        if (entries(files_in(inner)) != manifest["entries"]
                or entries(files_in(source, source=True)) != manifest["entries"]):
            fail(f"复制前后字节或路径不同，请检查来源：{source}", 4)
        with (plan / MANIFEST).open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        paths = [p.relative_to(root).as_posix() for p in files_in(plan).values()]
        ignored = records(git(root, "check-ignore", "-z", "--stdin", ok=(0, 1),
                              data=b"".join(os.fsencode("./" + p) + b"\0" for p in paths)))
        if ignored:
            fail(f"请检查 Git 忽略规则，归档文件被忽略：{ignored}", 4)
        set_scoped_attributes(root)
    except (Exception, SystemExit):
        shutil.rmtree(plan)
        if created:
            plans.rmdir()
        raise
    emit(dict(pid=pid, dir=plan.relative_to(root).as_posix(), files=len(files)))


def locate_plan(args):
    path = Path(args.plan_dir)
    plan = path.resolve()
    root = root_path(args.root if args.root is not None else str(top(plan)))
    if (not args.plan_dir or not plan.is_dir() or not PLAN.fullmatch(plan.name) or plan.parent.name != "plans"
            or path.is_symlink() or path.parent.is_symlink() or path.parent.parent.is_symlink()
            or plan.parent.parent.parent != root or top(plan) != root):
        fail(f"请指定 {root}/<版本>/plans/Pxxx-… 的实际目录：{path} → {plan}")
    version_path(root, str(plan.parent.parent))
    return root, plan


def check_manifest(plan):
    path = plan / MANIFEST
    if path.is_symlink() or not path.is_file():
        fail(f"归档清单缺失或异常，请核对历史：{path}", 4)
    try:
        data = json.loads(path.read_bytes())
        name = data["source_name"]
        if (not isinstance(name, str) or name in {"", ".", "..", ".git", MANIFEST}
                or Path(name).name != name or data["format"] != 1):
            raise ValueError("名称或格式无效")
        inner = plan / name
        if {p.name for p in plan.iterdir()} != {name, MANIFEST}:
            raise ValueError("归档副本缺失或多出文件")
        files = files_in(inner)
        kind = "directory" if inner.is_dir() else "file"
        if kind != data["source_type"] or entries(files) != data["entries"]:
            raise ValueError("清单与归档副本不一致")
    except (KeyError, TypeError, ValueError) as exc:
        fail(f"归档清单错误，请核对原提交：{path}，{exc}", 4)
    return data, [path, *files.values()]


def verified_plan(args):
    root, plan = locate_plan(args)
    data, files = check_manifest(plan)
    rel = plan.relative_to(root).as_posix()
    if not head(root) or list(status(root, rel)):
        fail(f"归档未提交、未跟踪或有变化，请核对 Git：{plan}", 4)
    changes = git(root, "--literal-pathspecs", "log", "--format=%H", "--", rel).splitlines()
    # Compare actual trees, not commit counts (merges can preserve identical content).
    if len(changes) > 1:
        original = git(root, "rev-parse", "--verify", f"HEAD:{rel}")
        for revision in changes:
            if git(root, "rev-parse", "--verify", f"{revision.decode()}:{rel}") != original:
                fail(f"归档入库后的历史内容发生变更，请核对：{plan}", 4)
    indexed = records(git(root, "--literal-pathspecs", "ls-files", "--stage", "-z", "--", rel))
    tree = records(git(root, "--literal-pathspecs", "ls-tree", "-r", "-z", "HEAD", "--", rel))
    # Compare raw bytes as well as Git status (filters and index flags can hide changes).
    disk = {p.relative_to(root).as_posix(): git(root, "hash-object", "--no-filters", "--", str(p)).decode().strip()
            for p in files}
    for listing, field in [(indexed, 1), (tree, 2)]:
        objects = {}
        for item in listing:
            info, name = item.split("\t", 1)
            objects[name] = info.split()[field]
        if objects != disk:
            fail(f"归档与 Git 索引或 HEAD 字节不一致，请核实跟踪状态：{plan}", 4)
    return root, data


def cmd_verify(args):
    _, data = verified_plan(args)
    count = len(data["entries"])
    emit(dict(verified=count + 1, manifest_entries=count))


def cmd_same(args):
    root, data = verified_plan(args)
    source, files = source_files(args.source, root)
    problems = []
    if source.name != data["source_name"]:
        problems.append(f"名称不同：{source.name} / {data['source_name']}")
    if source.is_dir() != (data["source_type"] == "directory"):
        problems.append("输入与归档的文件类型不同")
    expected = {e["path"]: e for e in data["entries"]}
    actual = {e["path"]: e for e in entries(files)}
    problems.extend(f"路径或内容不同：{name}" for name in sorted(expected.keys() | actual.keys())
                    if expected.get(name) != actual.get(name))
    emit(dict(same=not problems, problems=problems))
    raise SystemExit(int(bool(problems)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for name, func in [("check-root", cmd_check_root), ("archive", cmd_archive),
                       ("verify", cmd_verify), ("same", cmd_same)]:
        sub = subs.add_parser(name, allow_abbrev=False)
        sub.add_argument("--root", required=name != "same")
        if name in ("check-root", "archive"):
            sub.add_argument("--version-dir", required=name == "archive")
        else:
            sub.add_argument("--plan-dir", required=True)
        if name != "verify":
            sub.add_argument("--source", required=name != "check-root")
        if name == "check-root":
            sub.add_argument("--init", action="store_true")
            sub.add_argument("--code", action="append", default=[])
            sub.add_argument("--repo", action="append", default=[], metavar="ALIAS=PATH")
        if name == "archive":
            sub.add_argument("--label", default="input")
        sub.set_defaults(function=func)
    args = parser.parse_args()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        if key in os.environ:
            fail(f"环境变量 {key} 会覆盖仓库定位，请在独立 Git 环境重试")
    try:
        args.function(args)
    except (OSError, RuntimeError, ValueError, shutil.Error) as exc:
        fail(f"{args.command} 失败，请检查路径、访问权限和 Git 现场：{exc}", 4)


if __name__ == "__main__":
    main()
