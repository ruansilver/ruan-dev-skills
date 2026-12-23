# ruan-dev-skills v2.1.0

把原始需求和代码现状整理成可以交给新会话的开发资料。适合需要分步验收、中断后继续或多轮修订的长任务。资料管理只归档、规划和恢复，业务开发从下一会话开始。

## 安装

需要 Python 3.8+ 标准库与 Git。资料仓和参与开发的代码仓分别使用自己的提交历史，需要可用的 Git 提交身份。在仓库根目录运行以下命令。

```bash
python3 install/install.py --skills-dir "$HOME/.codex/skills"
python3 install/install.py --skills-dir "$HOME/.codex/skills" --check
```

默认安装位置为 `$CODEX_HOME/skills`，未设置时为 `~/.codex/skills`。也可选择工具实际扫描的其他 skills 目录。运行文件全部来自 [唯一源码](src/ruan-dev-skills/)。只需安装一份，安装后新开会话。

## 单仓使用

在项目仓内调用，给出真实需求文件和明确的版本目录。提前自查原件中的隐私、凭证及无关内容，原件会原样提交到独立的资料仓。

```text
$ruan-dev-skills 将 requirements.md 整理为 "../AI dev docs/iter-7" 的接力资料，使用当前代码仓。
```

资料就绪后，将版本内的 `开发接力提示词.md` 路径交给新会话。每轮只推进一步。若有阻塞，先处理所列条件，再开新会话，重复使用同一份提示词，直至总览显示已结束。同一时间只让一个会话写入。

## 多仓使用

在共同父目录启动时显式给出别名。只有需要共同交付、统一排序验收的仓才放进同一版本，独立项目可以各自维护。

```text
$ruan-dev-skills 将 requirements.md 整理为 "AI dev docs/iter-7" 的接力资料。
交付仓为 consumer=./consumer 与 producer=./producer。examples/ 仅供只读参考。
```

总览以版本目录为基准保存相对路径，表格行序决定先后。每步最多写一个代码仓 W，验证仓 T 可有多个。只读联验失败需改代码时，保留原验收步，插入单仓修复步，修完再回到原目标。代码先提交、资料后回写。若其间中断，新会话按原提示词查提交、差异并复验。

```text
请按 "AI dev docs/iter-7/开发接力提示词.md" 继续。
$ruan-dev-skills 将 revision.md 追加到 "AI dev docs/iter-7" 的开发资料。
$ruan-dev-skills 恢复 "AI dev docs/iter-7" 中断的资料调整。
```

以上分别用于接力、追加和恢复，按现场选用。初始化中或调整中先恢复资料，已提交的原件不重复摄取。新建版本首次提交即保存协议、提示词、映射及 P001，完成第二次提交才开放接力。

## 布局和兼容性

- **v2.1.0** 使用协议 2.1。建议资料仓与代码仓平级，版本必须是资料仓直接子目录。已有内嵌布局须独立建仓，且所有外层工作树都忽略资料目录，索引和 HEAD 均未跟踪其内容或 gitlink。工具不会替项目修改忽略规则。
- 完整 2.0 资料仍可追加需求、恢复和按原协议单仓接力。保留原资产与历史编号。资产缺失、来源不明或漂移时先保留现场核实。需要多仓请另指定新版本目录。
- 相同文件跳过，识别原版 2.0 后可原位升级。其他 Skill 和额外文件保留，同名本地编辑或链接会中止安装，请先移出备份。安装到另一个扫描目录可用 `--skills-dir "$HOME/.agents/skills"`。
- `scripts/devdocs.py` 保留 check-root、archive、verify、same。旧 `--code` 只传一次，多仓用多个 `--repo alias=路径`。返回码 1 表示输入不同，2 为参数或边界问题，3 为未提交快照，4 为执行或完整性问题。示例见 [Skill 入口](src/ruan-dev-skills/SKILL.md)。

## 维护

- [设计稿](design/ruan-dev-skills-设计稿v2.1.0.md) 与 [问题说明](design/ruan-dev-skills-设计解决的问题.md) 是 v2.1.0 的依据。[旧构想](design/history/) 与本地对话只供追溯。
- [维护约定](AGENTS.md) 说明验证与交付流程。[行为评测](evals/evals.json) 与自动测试分开执行。见 [v2.1.0 验收记录](reports/2.1.0.md)。
- 2.0 原版可从 Git 提交 `c5fbff4` 恢复。历史评测从包内迁出，原始脚本及固定资产可通过该提交逐字节核对。

## 本地验证

```bash
python3 -B -m unittest discover -s tests -v
python3 -B "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-creator/scripts/quick_validate.py" src/ruan-dev-skills
```

校验器另需 PyYAML。升级回归使用本仓 2.0 的 Git 历史，导出的无历史副本会跳过该项。独立新会话的准备见[评测说明](evals/README.md)。
