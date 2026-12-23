# AGENTS.md

本文件是 AI coding agent（Codex 及其他读取 `AGENTS.md` 的 Agent）在本仓库工作时的入口说明。

仓库：`ic-team-skills`（SSH：`git@github.com:GoHomeNoStudy/ic-team-skills.git`）

## 1. 仓库定位

本仓库包含三部分，修改前先确认影响范围：

- `skills/`：可移植 Agent Skills（Markdown 规范、参考文档、模板），是仓库的核心交付物。
- `tools/`：只读桌面工具 **IC Team Viewer**（Python 3.10+ 标准库 + Tkinter，无第三方运行时依赖）及其用户指南。
- `demo/`、`docs/`：演示 Hub 生成说明（`demo/hub/` 本地生成、不入库）与界面截图。

## 2. 必须先读的 Skills

处理相关任务前，先完整阅读对应入口，再读任务需要的 `references/` 与 `templates/`：

1. **`skills/ic-team/SKILL.md`**：IC 团队协作流程。
   - 角色与边界：`references/roles.md`
   - 线程/消息/三轮规则：`references/communication.md`
   - Phase 0–3、H0/G1/G2/H1、CR 与终止：`references/workflow.md`
   - 工作区生命周期与 `git-team-workspace` 调用点：`references/workspace-lifecycle.md`
   - 预留角色启用与角色专属技能挂载：`references/role-extensions.md`、`templates/role-card.md`
2. **`skills/git-team-workspace/SKILL.md`**：单主仓库多团队 Git/worktree 管理。
   - `references/worktree-policy.md`、`references/commit-policy.md`、`references/integration-policy.md`
   - `templates/commit-message.txt`、`templates/hub-registry.json`

任务路由：

- 用户要组织 IC/SoC 架构、RTL 设计、DV 验证、评审、任务分派、gate、验收或角色扩展 → 先读 `skills/ic-team/SKILL.md`。
- 用户要创建 Hub、建 worktree、提交、试合并、H1 合并、返工或终止清理 → 先读 `skills/git-team-workspace/SKILL.md`。
- 两者同时涉及（正常 IC 团队执行）→ 先按 `ic-team` 生命周期，再按 `git-team-workspace` 执行 Git 操作。
- 修改 Viewer 或演示生成器 → 先读 `tools/USER_GUIDE.md` 与 `tools/ic_team_viewer/` 对应源码。

## 3. 不可违反的规则

这些是 skills 的核心硬规则，修改文档、模板或代码时不得绕过：

- TL 是唯一对人类接口；其他角色只与 TL 对接，不直接联系人或互相直连。
- 任务/议题/人工门禁线程各自最多 **3 轮**，无 R4；只能收敛、升级或经人批准开新周期/变更。
- 先基线后工作：H0 需求基线经人明确批准前不启动 ARC；G1 架构冻结前不下派 DE/DV。
- G1 后 DE 与 DV 并行；REV 独立评审；REV 的 Blocker 不得由 TL 私自豁免。
- 默认人工 gate 为 H0 与 H1；G1/G2 是内部 gate；不得伪造、代签或默认推定人的批准。
- 单主仓库 + `ic/<team-id>` 分支 + 仓库外 worktree；worktree、`.ic-hub/` 控制面不入库；本地私有子仓库只读锁定。
- 团队提交使用 Conventional Commits + `Team-ID: <team-id>` trailer；该团队唯一 Git 写者是 TL，其他成员角色及专属技能 Git 只读。
- 任意阶段可终止；默认 archive（保留分支/tag、移除 worktree、不合入 `main`）；只有人明确要求才 discard。
- `DC`/`DFT`/`STA`/`PR` 等预留角色默认 `reserved`、未启用；未启用时不得出现在任务包、台账或 gate 判定中。角色专属技能只能增强所属角色，不能改变核心硬规则、阶段 gate、轮次上限或 Git 权限。
- 本仓库维护自身的提交可使用普通 Conventional Commits（如 `docs:`、`feat(viewer):`、`fix(viewer):`、`chore:`）；`Team-ID` 要求适用于 skill 管理的团队分支，不强制用于本仓库维护提交。

## 4. 目录与编辑约定

- `skills/` 为唯一规范来源；**不要**把副本提交到 `.opencode/skills/`、`.claude/skills/` 等本地安装目录。
- 保持每个 skill 内部结构完整：`SKILL.md`、`references/`、`templates/`；相对引用 `references/...`、`templates/...` 必须能从对应 `SKILL.md` 所在目录解析。
- 修改 skill 规则时，同步更新受影响的 `SKILL.md`、`references/`、`templates/`、`README.md` 中的说明；新增/补充角色时按 `skills/ic-team/references/role-extensions.md` 与 `templates/role-card.md` 执行。
- `skills/` 应保持 Agent 平台中立；平台专用目录（`.opencode`、`.claude` 等）只作为 README 中的安装示例，不写死为唯一路径。
- Viewer 代码：
  - 仅使用 Python 3.10+ 标准库与 Tkinter/ttk；如确需新增依赖，必须同步更新 `tools/requirements.txt` 并说明原因。
  - 保持**只读**：不得写入 Hub、工作区、registry、运行记录，不得执行 Git 写操作。
  - 修改 CLI 参数、启动方式、界面或演示行为时，同步更新 `tools/USER_GUIDE.md`（必要时更新根 `README.md`）。
- 演示数据：
  - `demo/hub/` 为本地生成目录，已在 `.gitignore` 忽略；**禁止**提交其中嵌套的 `.git`、worktree 指针、绝对路径 registry/config 或生成物。
  - 演示内容与场景由 `tools/ic_team_viewer/demo.py` 和 `tools/build_demo.py` 生成；修改演示结构时同步更新 `demo/README.md`、`README.md`、`tools/USER_GUIDE.md`。
  - 界面截图位于 `docs/screenshots/`；大幅 UI 变更后应更新相关截图。
- 不要提交 `__pycache__/`、`*.pyc`、虚拟环境或其他本机临时文件。

## 5. 验证命令

在仓库根目录执行（Windows 下请显式列出文件，避免 shell 不展开通配符）：

```bash
# 1) Python 语法检查
python -m py_compile tools/run_ic_team_viewer.py tools/build_demo.py \
  tools/ic_team_viewer/__init__.py tools/ic_team_viewer/__main__.py \
  tools/ic_team_viewer/model.py tools/ic_team_viewer/markdown_view.py \
  tools/ic_team_viewer/demo.py tools/ic_team_viewer/ui.py \
  tools/ic_team_viewer/app.py tools/ic_team_viewer/tabs_plan.py \
  tools/ic_team_viewer/tabs_data.py

# 2) 重新生成演示 Hub（需要本机 git；会重建 demo/hub/，已被忽略）
python tools/build_demo.py

# 3) 验证 Viewer 能无错误加载演示 Hub
python -c "from pathlib import Path; from tools.ic_team_viewer.model import load_hub; d=load_hub(Path('demo/hub')); assert d.teams and not d.errors; print(len(d.teams), 'teams, no errors')"

# 4) 启动 GUI 手动冒烟（会打开窗口，需要图形桌面）
python tools/run_ic_team_viewer.py demo/hub
```

修改 skills 后，还需检查：所有 Markdown 相对引用可解析、JSON 模板合法（`templates/hub-registry.json`）、没有把平台专用路径或本机绝对路径写入入库文档。

## 6. Git 与发布

- 默认分支：`main`；远端：`origin` → `git@github.com:GoHomeNoStudy/ic-team-skills.git`。
- 提交前检查 `git status --short`，确认 `demo/hub/`、`__pycache__/` 等未入库。
- 推送前最好完成第 5 节验证；除非用户明确要求，不要 force-push 或改写远端历史。
- 仓库尚待补充的内容见 `README.md` 的“待补充（TODO）”一节；开始新功能前先确认是否与 TODO 重复或需要更新 TODO。
