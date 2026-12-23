# ruan-dev-skills

把原始需求和代码现状整理成可以交给新会话的开发资料。适合需要分步验收、中断后继续或多轮修订的长任务。资料管理只归档、规划和恢复，业务开发从下一会话开始。

## 安装

需要 Python 3.8+ 标准库与 Git。资料仓和参与开发的代码仓分别使用自己的提交历史，需要可用的 Git 提交身份。在仓库根目录运行以下命令。

```bash
python3 install/install.py --skills-dir "$HOME/.codex/skills"
python3 install/install.py --skills-dir "$HOME/.codex/skills" --check
```

也可选择工具实际扫描的其他 skills 目录。运行文件全部来自 [唯一源码](src/ruan-dev-skills/)。只需安装一份，安装后新开会话。

## 单仓使用

在项目仓内调用，给出真实需求文件和明确的版本目录。提前自查原件中的隐私、凭证及无关内容，原件会原样提交到独立的资料仓。

```text
$ruan-dev-skills 将 requirements.md 整理为 "../AI dev docs/iter-7" 的接力资料，使用当前代码仓。
```

资料就绪后，将版本内的 `开发接力提示词.md` 路径交给新会话。每轮结束后另开会话，重复使用同一份提示词，直至总览显示已结束。同一时间只让一个会话写入。

## 维护

- [设计稿](design/ruan-dev-skills-设计稿v2.1.0.md) 与 [问题说明](design/ruan-dev-skills-设计解决的问题.md) 是 v2.1.0 的依据。[旧构想](design/history/) 与本地对话只供追溯。
- [维护约定](AGENTS.md) 说明验证与交付流程。[行为评测](evals/evals.json) 与自动测试分开执行。
- 2.0 原版可从 Git 提交 `c5fbff4` 恢复。历史评测从包内迁出，原始脚本及固定资产可通过该提交逐字节核对。
