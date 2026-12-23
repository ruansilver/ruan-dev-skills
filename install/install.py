#!/usr/bin/env python3
"""从唯一源码安装或核对 ruan-dev-skills，保留目标中的其他文件。"""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import tempfile

NAME = "ruan-dev-skills"
SOURCE = Path(__file__).resolve().parents[1] / "src" / NAME

# 2.0 运行文件。2783db7 与 c5fbff4 仅脚本不同。仅覆盖与已知发行内容逐字节匹配的旧文件。
PREVIOUS = {
    "SKILL.md": {"c6f0f345ec87d5812aff4525c3c9a51158c654c2ffcf7a7f73a7c2595404444b"},
    "agents/openai.yaml": {"1fe19ad3ec02d4f3098fde8b0f5607f5087aecdca1aa6c7d27081ff4817b983f"},
    "scripts/devdocs.py": {
        "8d12894730d2f3be1bf6b03a0bef49ac21425101c3e3f45172d2433dd0301b85",
        "3d3f3e8f28180691fdec03720681be2fec4dd8699cbb83d4f3a7d6d3cded4425",
    },
    "assets/dev-protocol.md": {"38e45f03a998f81e9e711f7521658034b63ace7305ed8ee331e9df72f144eadd"},
    "assets/relay-prompt.md": {"27469c4d9a6abb6e7973bc7542f9fda3f238b0e3c2c35d68e043405b01f88910"},
}


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"需要常规文件，拒绝缺失、链接或其他类型 {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_dir(path):
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError(f"拒绝符号链接或非目录 {path}")


def install(parent, check):
    target = parent / NAME
    for directory in (SOURCE, parent, target):
        check_dir(directory)
    resolved = target.resolve()
    if SOURCE == resolved or SOURCE in resolved.parents or resolved in SOURCE.parents:
        raise ValueError(f"安装目录与源码重叠 {target}")

    changes = {}
    for name, previous in PREVIOUS.items():
        src, dst = SOURCE / name, target / name
        check_dir(src.parent)
        check_dir(dst.parent)
        expected = digest(src)
        if dst.is_symlink() or dst.exists():
            actual = digest(dst)
            if actual == expected:
                continue
            if actual not in previous:
                raise ValueError(f"发现本地修改或未知版本，请先移出备份 {dst}")
        changes[name] = expected
    if not changes:
        return "已核验", target
    if check:
        raise ValueError(f"{target} 缺失或需更新的文件 {', '.join(changes)}")

    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix=f".{NAME}-") as tmp:
        staged = Path(tmp) / NAME
        for name, expected in changes.items():
            path = staged / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE / name, path)
            if digest(path) != expected:
                raise ValueError(f"暂存副本与源码不一致 {name}")
        if not target.exists():
            staged.rename(target)
            return "已安装", target
        for name in changes:
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            (staged / name).replace(target / name)
    return "已更新", target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    parser.add_argument("--skills-dir", type=Path, default=home / "skills", help="目标父目录")
    parser.add_argument("--check", action="store_true", help="只核对已安装文件与源码")
    args = parser.parse_args()
    try:
        action, target = install(args.skills_dir.expanduser(), args.check)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"安装检查失败，{exc}\n")
    print(f"{action} {target}")


if __name__ == "__main__":
    main()
