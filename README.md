# IC Team Skills

面向芯片 / 数字 IC 团队的**可移植 Agent Skills**、**只读桌面查看器**与**可重建演示环境**。

本仓库把 `ic-team` 协作流程与 `git-team-workspace` Git/worktree 管理规则整理为与具体 Agent 无关的 Markdown 规范与模板，并提供一个读取真实团队 Hub 的 Python/Tkinter 查看器，帮助 TL 和团队成员查看工作流、轮次台账、关键事项、交付物、Git 快照与原始记录。

> 当前远端仓库：`git@github.com:GoHomeNoStudy/ic-team-skills.git`（SSH）

## 仓库结构

```text
ic-team-skills/
├─ README.md                     # 项目介绍、用法与待补充内容
├─ AGENTS.md                     # Codex / 其他 AI Agent 的仓库入口说明
├─ LICENSE                       # MIT
├─ skills/                       # 可移植 Agent Skills（规范、参考文档、模板）
│  ├─ ic-team/
│  │  ├─ SKILL.md                # IC 团队协作流程入口
│  │  ├─ references/             # 角色契约、沟通、工作流、生命周期、角色扩展
│  │  └─ templates/              # 任务包、台账、manifest、验收包、角色卡等模板
│  └─ git-team-workspace/
│     ├─ SKILL.md                # 单主仓库 + 多 worktree Git 管理入口
│     ├─ references/             # worktree、提交、集成策略
│     └─ templates/              # commit message、hub registry 模板
├─ tools/                        # IC Team Viewer 桌面工具
│  ├─ run_ic_team_viewer.py      # 便捷启动器
│  ├─ build_demo.py              # 生成演示 Hub
│  ├─ requirements.txt           # 运行时依赖说明（无第三方依赖）
│  ├─ USER_GUIDE.md              # 工具完整使用指南（UG）
│  └─ ic_team_viewer/            # 查看器源码（Python 标准库 + Tkinter）
├─ demo/
│  └─ README.md                  # 演示 Hub 说明（demo/hub 本地生成、不入库）
└─ docs/
   └─ screenshots/               # 查看器界面截图（9 张）
```

## 能力简介

### 1. `ic-team`（团队协作流程）

- **TL 是唯一人工接口**：其他角色只与 TL 对接，不直接联系人或互连。
- **阶段与人工门禁**：`Phase 0` 需求澄清 → **H0** → `Phase 1` 架构与评审 → **G1** → `Phase 2` DE/DV 并行设计验证 + REV 独立评审 → **G2** → `Phase 3` 集成汇报 → **H1**。
- **三轮硬上限**：任务线程 `T-*`、议题线程 `I-*`、人工门禁线程 `G-*` 各自最多 3 轮，无 R4；只能收敛、升级或经人批准开启新周期/变更。
- **扩展角色**：预留 `DC`（逻辑综合）、`DFT`（可测性设计）、`STA`（静态时序分析）、`PR`（布局布线/物理实现）；默认 `reserved`，未启用时不占轮次、不产生产物、不阻塞 gate。
- **专属技能挂载接口**：每个角色卡统一提供“专属技能槽位”，后续可按 `references/role-extensions.md` 给特定角色挂载技能；技能只增强该角色方法与证据，不得越过核心硬规则。
- **可终止、可返工**：任意阶段可终止；默认 archive（保留分支/tag、移除 worktree、不合入 main）；返工从最新 main 建新 team-id 与新周期。

### 2. `git-team-workspace`（Git/worktree 机制）

- 单主仓库 + 每团队分支 `ic/<team-id>` + **仓库外** worktree；worktree 与 `.ic-hub/` 控制面不入库。
- Conventional Commits + `Team-ID: <team-id>` trailer；TL 是该团队唯一 Git 写者，其他成员角色 Git 只读。
- G2 试合并、H1 验收后 `docs-only` 记录提交 `D` 与 `--no-ff` 合入、终止清理、本地私有依赖只读锁定与指纹。
- 与 `ic-team` 配合：IC 生命周期由 `ic-team/references/workspace-lifecycle.md` 调用本 skill。

### 3. IC Team Viewer（只读查看器）

Python 3.10+ 标准库 + Tkinter/ttk 实现的桌面查看器，**无第三方运行时依赖**：

- 后台线程加载 Hub，读取 `.ic-hub/registry.json`、worktree / main 运行记录及 Git 引用回退。
- 团队侧栏：统计、搜索、状态筛选、卡片；右侧 7 个页签：总览、工作流、轮次台账、关键事项、交付物、Git 与依赖、原始记录。
- 支持只读 Markdown 预览、Gate/轮次台账、标签、差异与本地私有依赖锁定查看。
- 性能优化：页签懒构建、已访问团队面板 LRU 缓存、仅映射当前页签、侧栏增量重绘。

## 快速开始

### 1. 克隆仓库

```bash
git clone git@github.com:GoHomeNoStudy/ic-team-skills.git
cd ic-team-skills
```

也可使用 HTTPS：`https://github.com/GoHomeNoStudy/ic-team-skills.git`。

### 2. 生成演示并启动查看器

环境：Python 3.10+、Tkinter（Windows/macOS 官方 Python 自带；Linux 安装 `python3-tk`）、本机可用的 `git`。

```bash
# 生成演示 Hub 到 demo/hub/（真实 Git 仓库 + worktree + 运行记录；本地生成、不入库）
python tools/build_demo.py

# 打开查看器
python tools/run_ic_team_viewer.py demo/hub
# 或
python -m tools.ic_team_viewer demo/hub
```

不想手动生成时也可以一步完成（默认生成到系统临时目录下的 `ic_team_viewer_demo_hub`）：

```bash
python tools/run_ic_team_viewer.py --demo
```

运行时依赖为空，可选执行 `python -m pip install -r tools/requirements.txt` 进行确认。完整参数、界面说明、快捷键与常见问题见 [`tools/USER_GUIDE.md`](tools/USER_GUIDE.md)；演示数据说明见 [`demo/README.md`](demo/README.md)。

> `tools/build_demo.py` 要求本机 `git` 可用，并且会先删除重建目标目录。`demo/hub/` 已被 `.gitignore` 忽略，因为其中包含嵌套 Git 仓库与机器相关的绝对路径。

### 3. 在 Agent 中使用 Skills

**Codex / 支持 `AGENTS.md` 的 Agent**：直接在本仓库根目录打开任务即可，Agent 会读取根目录 [`AGENTS.md`](AGENTS.md)，其中已指向两个 skill 的入口与关键约束。

**OpenCode 等有固定 skill 目录的 Agent**：将两个 skill 目录整体复制或链接到对应 skills 目录，保留内部 `references/`、`templates/` 结构。例如 OpenCode：

```bash
mkdir -p .opencode/skills
cp -r skills/ic-team skills/git-team-workspace .opencode/skills/
```

**Claude Code / 其他 Agent Skills 加载器**：按目标平台要求放到 `.claude/skills/` 或对应 skills 目录；若平台使用规则文件（如 `CLAUDE.md`、`.cursor/rules`、`GEMINI.md`），把 `AGENTS.md` 的入口说明加入规则文件即可。

**在多代理环境中使用**：
- TL 使用平台的子代理/隔离会话能力为 ARC、DE、DV、REV（以及启用后的预留角色）建立独立上下文。
- 若平台不支持并行子代理，可将各角色输出落盘到独立任务文件，由 TL 按角色顺序在独立上下文中执行；规则本身（三轮上限、人工门禁、TL 唯一接口、Git 只读边界）不变。
- 两个 skill 需一起保留：`ic-team` 会在生命周期节点调用 `git-team-workspace`；内部相对引用依赖完整目录结构。

## 演示截图

截图来自 `demo/hub/` 演示数据，全部 9 张位于 [`docs/screenshots/`](docs/screenshots/)。

### 总览

![总览](docs/screenshots/01_overview.png)

### 工作流

![工作流](docs/screenshots/02_workflow.png)

### 轮次台账

![轮次台账](docs/screenshots/03_threads.png)

### Git 与依赖

![Git 与依赖](docs/screenshots/05_git.png)

其他截图：`03b_threads_de.png`（DE 线程明细）、`04_files.png`（交付物）、`06_records.png`（原始记录）、`07_attention.png`（关键事项）、`08_terminated_overview.png`（已终止团队）。

## 开发与验证

```bash
# 显式列文件，避免 Windows 下 shell 不展开通配符
python -m py_compile tools/run_ic_team_viewer.py tools/build_demo.py ^
  tools/ic_team_viewer/__init__.py tools/ic_team_viewer/__main__.py ^
  tools/ic_team_viewer/model.py tools/ic_team_viewer/markdown_view.py ^
  tools/ic_team_viewer/demo.py tools/ic_team_viewer/ui.py ^
  tools/ic_team_viewer/app.py tools/ic_team_viewer/tabs_plan.py ^
  tools/ic_team_viewer/tabs_data.py

python tools/build_demo.py

python -c "from pathlib import Path; from tools.ic_team_viewer.model import load_hub; d=load_hub(Path('demo/hub')); assert d.teams and not d.errors; print(len(d.teams), 'teams, no errors')"
```

更多仓库编辑约定见 [`AGENTS.md`](AGENTS.md)。

## 待补充（TODO）

- [ ] **补全预留角色卡**：`DC` / `DFT` / `STA` / `PR` 的完整职责、上游输入、输出、边界、验证标准、轮次里程碑、参与阶段、gate 检查项与交付模板（在 `templates/role-card.md` 基础上补充）。
- [ ] **角色专属技能包**：新增具体技能（如 CDC 检查、综合/QoR 审计、DFT 覆盖检查、STA 违例分析等）并登记到 `skills/ic-team/references/role-extensions.md` 与角色卡槽位，验证挂载、产出与降级流程。
- [ ] **多 Agent 适配**：在 OpenCode / Codex / Claude Code / Cursor 等平台实测 skill 的安装、自动发现与触发，补充各平台安装脚本或配置示例。
- [ ] **自动化校验与 CI**：增加 skill 相对引用/模板/JSON 校验、Viewer 核心解析与页签渲染冒烟测试、Markdown 链接检查。
- [ ] **Viewer 后续增强**：按实际使用反馈补充筛选/导出/对比能力、跨平台字号与显示验证、可访问性与主题优化（待定）。
- [ ] **演示与文档**：按界面变更更新截图；评估提供静态在线演示预览或离线快照；按需补充英文 README。
- [ ] **真实项目试点**：用真实 IC Hub 跑通 H0 → G1 → G2 → H1、返工与终止 archive 流程，并回流问题到 skill 规则与模板。

## 许可证

MIT，详见 [`LICENSE`](LICENSE)。
