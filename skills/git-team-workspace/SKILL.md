---
name: git-team-workspace
description: 单主仓库多团队 Git/worktree 管理：从 main 派生 team 分支与仓库外 worktree、维护非入库 hub registry、路径归属与合并锁、Conventional Commits + Team-ID 提交规范、试合并、H1 合并、终止清理及本地私有依赖。适用于创建/管理多个并行团队工作区、提交、合并、返工或终止时使用。
---

# Git Team Workspace

在**一个主仓库**上管理多个并行团队。核心约束：每个 team 一个从 `main` 派生的分支和仓库外 worktree；worktree 与控制面不入库；TL 是该 team 唯一 Git 写者；`main` 只接收经人工 H1 验收的精确快照。

本 skill 提供通用 Git 机制；IC 项目何时创建、提交、合并和终止由 `ic-team` skill 的 `references/workspace-lifecycle.md` 调用本 skill。若两个 skill 同时可用，优先遵循 IC 生命周期，再执行本 skill 的操作规则。

## 硬规则

1. **单主仓库**：只管理一个受保护主干 `main`（或仓库既有默认分支）。不建多 repo 分支矩阵、不建 submodule、不把本地私有仓库纳入团队分支。
2. **worktree 不入库、不进主仓库目录**：worktree 是仓库外的独立检出目录，只存在于本地 `.git/worktrees` 元数据中，绝不提交；默认放 `<hub-root>/worktrees/<team-id>/`，集成检查用 `<hub-root>/worktrees/_integration/`。
3. **一 team 一分支一 worktree**：分支 `ic/<team-id>`，从创建时 `main` 的 `base_sha` 创建；不再按角色拆 worktree。TL 唯一可执行 commit/tag/merge/切换/reset 等写操作；所有成员角色（ARC/DE/DV/REV 及 `ic-team` 中启用后的预留角色，含其绑定的专属技能）仅在任务包授权路径内改文件，Git 只读。
4. **运行时控制面不入库**：`<hub-root>/.ic-hub/` 保存 `registry.json`、`locks/`、`artifacts/`、`archive/`、`config.json`，永不提交。
5. **提交规范**：Conventional Commits 1.0.0；每个团队提交（含 merge/终止快照）必须带 `Team-ID: <team-id>` trailer。完整规则见 `references/commit-policy.md`。
6. **永不改写已打 gate 标签的历史**：团队分支不 rebase、不 amend、不 force-push；验收快照用 merge 保留原 SHA。
7. **main 只收 H1 验收快照**：禁止团队直接改/推 `main`；H1 后由 TL 或授权人按短时 `main` 合并锁合入。人接受的是 G2 候选 `C`；仅追加不改交付内容的 docs-only 验收记录 `D` 并打 `-h1`，然后合并 `D`。若 `main` 漂移导致新冲突，原验收不自动覆盖新内容，必须重新兼容检查/升级。
8. **终止清干净**：任意阶段可终止；默认在 team 分支提交 terminal snapshot、打 `-terminated` tag、不合并 `main`，再移除 worktree、保留分支/tag；只有人明确要求 discard 才删分支/丢弃。永不使用 `--force` 清理脏 worktree，除非该 discard 已被明确授权并记录。

## 目录布局（单主仓库）

```text
<hub-root>/                        # 可配置；下面均为主仓库外
├─ main-repo/                      # 人的 main checkout（唯一主仓库）
│  └─ ic-team/runs/<team-id>/      # 由 TL 提交的团队流程与交付产物
├─ worktrees/<team-id>/            # 主仓库的 team worktree，分支 ic/<team-id>
├─ worktrees/_integration/         # 临时试合并/集成检查（detached 或临时分支）
├─ local-repos/<name>/             # 本地私有子仓库，只读外部依赖，不归本流程管理
└─ .ic-hub/                        # 非 git：registry、locks、artifacts、archive
   ├─ config.json
   ├─ registry.json
   ├─ locks/
   ├─ artifacts/
   └─ archive/
```

- 若当前主仓库位置本身是 `<hub-root>`，worktree 仍必须放在仓库外；`local-repos/` 与 `.ic-hub/` 也放仓库外或确认被本地 exclude/gitignore 覆盖且永不暂存。
- `local-repos/<name>/` 只读引用，记录 commit SHA 与脏工作区指纹；不得在其中做团队提交、切分支或写文件。需要修改时升级人，patch 存主仓库团队 run 目录（见 `references/worktree-policy.md`）。

## 操作流程

### 1. 初始化 Hub

- 读取/创建 `.ic-hub/config.json`：`main_repo`、`protected_branch`、`worktree_root`、`integration_dir`、`artifact_store`、`local_repos_dir`；转成绝对路径并确认 worktree 不在主仓库目录内。
- 创建 `registry.json`（模板 `templates/hub-registry.json`）；确认主仓库存在、`main` 分支干净、`git worktree list` 无冲突；未初始化 Git 时先请人确认，不擅自 `git init` 或改远端。
- 读 `references/worktree-policy.md`、`references/commit-policy.md`、`references/integration-policy.md`。

### 2. 创建 Team（由 ic-team Phase 0 调用）

1. 生成/接收唯一 `team-id`（建议 `T-<YYYYMMDD>-<NN>`）；检查 branch/worktree/registry 无重名。
2. 检查路径归属：记录该 team `owned_paths`；与活动 team 重叠则阻止，要求串行或拆清边界；把 `owned_paths` 写入 registry 与任务包。
3. 记录 `base_sha = git rev-parse main`、`base_branch`、`created_at`；创建 worktree：
   `git worktree add -b ic/<team-id> <worktree_root>/<team-id> <base_sha>`
4. 记录 registry 状态 `created` → `active`，保存 `branch`、`worktree`、`base_sha`；不向 `main` 提交任何东西。
5. 团队产物统一写 `<worktree>/ic-team/runs/<team-id>/`；worktree 路径和 `.ic-hub` 不进入任何提交。

### 3. 团队工作与提交

- 成员只写任务包授权的路径；TL 每轮收口后在 team worktree checkpoint commit；gate 时提交对应记录并打 annotated tag。提交消息规则和示例见 `references/commit-policy.md`。
- 分支名 `ic/<team-id>`；标签 `ic/<team-id>-h0` / `-g1` / `-g2` / `-h1` / `-terminated`。
- 提交前检查 `git status --porcelain`、`git diff --cached`，只暂存授权路径；禁止暂存 `.ic-hub/`、worktree 路径、原始工具产物、大文件、密钥；本地依赖只记录在 run manifest 中，不提交。

### 4. G2 试合并 / H1 合并（见 `references/integration-policy.md`）

- **G2 兼容检查**：在 `worktrees/_integration` 对当前 `main` 与 `candidate_sha` 做试合并，记录 `compatible`/冲突文件；完成后 abort 并清理临时状态，不修改 `main`。有冲突：不进入 H1，按“无 R4”升级人开新 cycle/变更/终止。
- **H1 合并**：人接受 G2 候选 `C` 的交付内容；TL 追加仅改验收/决策记录的 docs-only commit `D` 并在 `D` 上打 `-h1` tag（`D` 不得改任何交付内容）。TL 获取 `locks/main-merge`，重新核对 `main` SHA 与试合并时一致；用 `--no-ff` 将 team 分支（HEAD=`D`）合入 `main` 并写符合规范的 merge commit（含 `Team-ID`、`IC-Gate: H1`，正文写 `accepted_code_sha=C`）；释放锁；registry 更新 `merged` → `closed`，按规则移除 team worktree、保留分支/tag。若 `main` 已变化，重做兼容检查；新冲突/语义变化须重新验收，不得静默解决后合并。

### 5. 终止、返工与新 cycle

- **终止**：任意阶段可执行。按 `ic-team/templates/termination-record.md` 记录；默认 `archive`：TL 在 team 分支提交 terminal snapshot（符合提交规范、含 `Team-ID`），打 `-terminated` tag，不合并 `main`；移除 worktree、保留 branch/tag。明确 `discard` 时才删除 branch/worktree（脏改动不得强制移除）。释放锁并归档 registry 记录。
- **返工/CR**：旧 cycle 标 `superseded` 并保留分支/tag；从更新后的 `main` 创建新 `team-id`（如 `T-20261222-01-c2`）和新分支/worktree，不复用旧分支或清零旧记录。
- 清理 worktree 前确认无未保存内容：`git status --porcelain`；归档后 `git worktree remove <path>`（不用 `--force`），再 `git worktree prune`。

## 角色与权限

| 角色 | Git 权限 |
|---|---|
| TL | 读/写 Git：建 worktree、checkpoint/gate commit、打 tag、试合并、H1 合并、终止清理；维护 registry/locks |
| 所有成员角色（ARC / DE / DV / REV 及启用后的预留角色、角色专属技能） | 只读：`status`、`diff`、`log`、`show`；只改授权路径；禁止 commit/branch/switch/reset/clean/merge/push/stash 清理 |

## 模板与参考

- `references/worktree-policy.md`：目录、路径归属、锁、worktree 生命周期、本地私有依赖
- `references/commit-policy.md`：Conventional Commits + Team-ID、类型/范围/正文/页脚、merge/终止/tag 消息示例
- `references/integration-policy.md`：G2 试合并、H1 合并、冲突、registry 状态机、终止与清理
- `templates/hub-registry.json`、`templates/commit-message.txt`
