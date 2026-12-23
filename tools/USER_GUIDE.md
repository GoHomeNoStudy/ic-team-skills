# IC Team Viewer 用户指南（UG）

IC Team Viewer 是一个**只读**的桌面查看器，用于把 IC 团队的协作状态摊开在一屏里：工作流阶段、轮次台账、关键事项、交付物、Git 快照与原始运行记录。它会直接读取真实的 Hub 目录（`.ic-hub/`、worktrees、`main-repo/`、`local-repos/`），不会修改任何团队分支、工作区或记录文件。

## 1. 环境要求

- Python 3.10 或更高版本。
- Tkinter / ttk：
  - Windows：Python 官方安装包默认包含，无需额外安装。
  - macOS：Python 官方安装包默认包含。
  - Linux：需要安装系统包，例如 Debian/Ubuntu `sudo apt install python3-tk`。
- 第三方依赖：**无**。`tools/requirements.txt` 仅用于说明与可选的文档工具，安装后不会额外拉取运行依赖。
- 读取 Git 归档记录（worktree 已清理的团队）需要本机可用的 `git` 命令。

安装（可选，便于确认依赖为空）：

```bash
python -m pip install -r tools/requirements.txt
```

## 2. 启动方式

以下命令均在仓库根目录执行：

```bash
# 首次使用：生成本地演示 Hub（真实 Git 仓库 + worktree + 运行记录）
python tools/build_demo.py

# 方式一：以模块方式打开指定 Hub
python -m tools.ic_team_viewer demo/hub

# 方式二：使用便捷启动器
python tools/run_ic_team_viewer.py demo/hub

# 方式三：不指定目录，自动探测当前目录 / 项目根目录 / IC_HUB_ROOT
python -m tools.ic_team_viewer

# 方式四：一步生成系统临时目录下的演示 Hub 并打开
python tools/run_ic_team_viewer.py --demo
```

命令行参数：

| 参数 | 说明 |
|---|---|
| `HUB`（位置参数） | Hub 根目录（包含 `.ic-hub/`、`worktrees/`、`main-repo/` 的那一层） |
| `-H DIR` / `--hub DIR` | 与位置参数等价，显式指定 Hub 根目录；若同时提供，优先生效 |
| `--demo` | 先生成演示 Hub（真实 Git 仓库 + worktree + 运行记录）再打开 |
| `--demo-dir DIR` | 配合 `--demo` 指定演示 Hub 输出目录；默认是系统临时目录下的 `ic_team_viewer_demo_hub` |
| `--version` | 显示版本号 |

自动探测顺序：`IC_HUB_ROOT` 环境变量 → 当前目录的父目录为 `worktrees` 时反推 Hub → 当前目录 / 项目根目录是否像 Hub（含 `.ic-hub`、`worktrees`、`main-repo`、`ic-team/runs`、`.git` 标记）。

### 演示数据说明

- 演示 Hub 不纳入版本控制：`demo/hub/` 已在 `.gitignore` 中忽略（内含嵌套 Git 仓库与本机绝对路径）。克隆仓库后执行 `python tools/build_demo.py` 即可重建到 `demo/hub/`，详见 `demo/README.md`。
- `build_demo.py` 可用参数指定输出目录，且目标目录已存在时会先删除重建。
- `--demo` 未指定 `--demo-dir`，或界面点击“生成演示 Hub”时，会使用系统临时目录下的默认目录，并且**每次生成前先删除重建**；如需保留请用 `--demo-dir` 指定专用目录。
- 界面上的“生成演示 Hub”只影响该演示输出目录，不会改动真实 Hub 或其他演示目录。

## 3. Hub 目录与数据来源

Viewer 以只读方式组合以下信息：

- `.ic-hub/registry.json`：团队登记、状态、分支、worktree、锁与本地依赖锁定信息（以及同目录下可选的 `config.json`）。
- `.ic-hub/locks/`、`.ic-hub/archive/`（如存在）：锁数量与归档记录。
- 各团队运行记录目录 `<team-worktree>/ic-team/runs/<team-id>/` 下的 Markdown 文件（`run-manifest.md`、`round-ledger.md`、`decision-log.md`、`acceptance-package.md`、`review-report.md` 等）。
- 当 worktree 已清理或记录已合入时，按以下优先级寻找运行记录：
  1. 当前团队自己的 worktree；
  2. `main` 仓库（已合并的团队）；
  3. 该团队分支 / gate tag 的 Git 引用（`git show` 只读读取）；
  4. 其他 worktree 中的历史副本。
- `local-repos/<name>/` 与 `run-manifest.md` 中登记的本地私有依赖锁定信息。

典型 Hub 结构：

```text
<hub-root>/
├─ .ic-hub/
│  ├─ registry.json
│  ├─ locks/
│  └─ archive/
├─ worktrees/<team-id>/ic-team/runs/<team-id>/...
├─ main-repo/
└─ local-repos/<name>/
```

## 4. 界面说明

### 左侧栏

- **统计卡片**：全部团队、活跃中、需处理（高风险事项）、已完成（merged / closed）。
- **搜索框**：按 Team ID、标题、需求 ID / 标题、分支、阶段、状态等过滤；输入有约 130 ms 防抖。
- **状态筛选**：按 registry 状态（等待人工、待集成、进行中、已终止、已被取代等）筛选。
- **团队卡片**：显示状态徽标、标题、Team ID、需求、轮次 `n/3`、当前阶段、关键事项数量、更新时间/终止/合入摘要。点击卡片切换当前团队。

### 右侧团队视图

顶部为团队标题、状态/需求/归档等标签、分支与阶段摘要、运行记录来源，以及“复制 Team ID”“打开运行目录”“打开 worktree”等操作。下方 7 个页签：

| 页签 | 内容 |
|---|---|
| **总览** | 当前进展、当前步骤、需求与轮次/阶段、候选 `C` / H1 记录 `D` / 合并 main SHA、REV 评审结论、TL 建议、未关闭条件、关键事项（前 4 项）、Gate 决策、版本标签 |
| **工作流** | Phase 0–3 与 H0 / G1 / G2 / H1 阶段时间线；Gate 决策与人工签字表；Manifest 基线与快照表 |
| **轮次台账** | 线程状态总表（活动/关闭/升级/R3 上限）；点击线程查看每轮明细；到期与升级记录 |
| **关键事项** | 自动推导的高/中/低/信息级事项，含类别、标题、详情 |
| **交付物** | 运行记录文件树（按类别、路径、大小）；选中后在右侧预览 Markdown / 文本 |
| **Git 与依赖** | 分支、HEAD、main SHA、Base、候选 `C`、已接受 `C`、H1 记录 `D`、合并 commit、G2 兼容性、标签、近期提交、相对 Base 的变更文件、未提交改动、本地私有依赖锁定 |
| **原始记录** | 通过下拉框快速切换运行清单、验收包、需求基线、架构规格、轮次台账、决策台账、设计/验证交付、终止记录、评审报告等关键文档 |

所有预览均为只读：可以在界面中复制相对路径、使用系统文件管理器打开磁盘上的文件；来自 Git 引用的文件只能预览，不能直接打开磁盘副本。

## 5. 交互与快捷键

| 操作 | 效果 |
|---|---|
| 点击左侧团队卡片 | 切换团队；访问过的团队会保留面板与已打开页签 |
| 点击右侧页签 | 切换页签；首次打开某页签时才构建其内容 |
| 点击关键事项/验收包/Gate 等处的“查看… ›”链接 | 跳转到对应页签或查看全部关键事项 |
| 点击文件行 / 线程行 | 预览相应文档或该线程每轮明细 |
| 点击“显示全部轮次” | 在轮次台账中展示所有线程的轮次 |
| 鼠标滚轮 | 滚动左侧团队列表或右侧可滚动区域（文本/树表格自行处理） |
| `F5` 或 `Ctrl+R` | 重新加载当前 Hub |
| `Ctrl+F` | 聚焦并全选搜索框 |
| `Esc`（搜索框内） | 清空搜索 |
| 点击“选择 Hub…” | 选择新的 Hub 根目录（加载中时不可用） |
| 点击“刷新” | 重新读取当前 Hub（后台线程加载，不阻塞界面） |

## 6. 性能设计

为避免切换团队或页签时卡顿，Viewer 做了以下优化：

- **Hub 数据后台加载**：通过后台线程读取并解析 registry / 运行记录，界面保持响应。
- **页签懒构建**：切换团队时只为当前页签创建控件；其余页签在首次点击时才构建，之后复用。
- **已访问团队面板缓存（LRU，最近 8 个）**：切回访问过的团队时直接显示缓存面板，保留上次停留的页签和滚动位置，不重新创建控件、不重新解析 Markdown。
- **只映射当前页签**：隐藏页签从布局中移除（`grid_remove`），切换已构建页签几乎即时。
- **选中样式增量更新**：切换团队时只重绘旧/新两张侧栏卡片的配色，不重建整个团队列表。
- **Markdown 渲染优化**：预编译常用正则，复用应用字体，避免重复枚举系统字体与重复渲染首次预览。

> 说明：首次打开体量很大的团队记录或长文档时，仍然需要一次性的解析与布局时间；再次访问会命中缓存。

## 7. 常见问题

**界面提示“没有可展示的团队”或找不到记录？**
确认选择的是 Hub 根目录（包含 `.ic-hub/`、`worktrees/`、`main-repo/`）。如果本地还没有演示数据，先执行 `python tools/build_demo.py` 生成 `demo/hub/`，再打开它；也可以直接在界面点击“生成演示 Hub”体验。

**状态栏显示“解析警告 N”？**
表示个别团队记录格式异常或文件缺失，其他团队仍可正常查看。详情可查看该团队各页签的提示文本或运行记录源文件。

**Linux 下报 `No module named tkinter`？**
安装系统包 `python3-tk` 后重试；本工具不使用 pip 安装 Tkinter。

**点击“打开文件”提示无法打开？**
worktree 已清理、文件来自 Git 引用，或路径不存在；此时可在右侧预览内容，或到对应分支 / tag 中查看。来自磁盘的文件通过系统默认方式打开。

**如何生成/重建演示 Hub？**
在仓库根目录执行 `python tools/build_demo.py`（默认输出 `demo/hub/`，已忽略不入库）；也可使用 `python tools/build_demo.py <DIR>` 指定目录，或使用 `python -m tools.ic_team_viewer --demo --demo-dir <DIR>` 生成后直接打开查看器。生成需要本机可用的 `git`。

## 8. 工具文件结构

```text
tools/
├─ run_ic_team_viewer.py       # 便捷启动器
├─ build_demo.py               # 演示 Hub 生成命令行入口
├─ requirements.txt            # 运行时依赖说明（无第三方依赖）
├─ USER_GUIDE.md               # 本用户指南
└─ ic_team_viewer/
   ├─ __main__.py              # 命令行参数与启动入口
   ├─ app.py                   # 主窗口、团队缓存、页签调度、侧栏
   ├─ model.py                 # Hub 读取、registry/run 记录解析、Git 快照
   ├─ tabs_plan.py             # 总览 / 工作流 / 轮次台账 / 关键事项
   ├─ tabs_data.py             # 交付物 / Git 与依赖 / 原始记录
   ├─ markdown_view.py         # 轻量 Markdown 只读预览控件
   ├─ ui.py                    # 主题、颜色、通用卡片/滚动/格式化组件
   └─ demo.py                  # 演示 Hub 生成（真实 Git 仓库 + worktree）
```

## 9. 只读与安全边界

- 工具不会创建分支、提交、打标签、合并、修改 registry、删除 worktree 或写入运行记录。
- 打开文件 / 打开目录只是调用系统文件管理器，是否修改文件由用户在外部编辑器中决定。
- Viewer 展示内容来自当前磁盘上的 Hub 与 Git 引用；刷新（`F5`）后才会读取最新状态。
