# Worktree 与多团队工作区规则

## 1. 布局与不可入库项

| 项目 | 位置 | 是否入 Git |
|---|---|---|
| 主仓库 main checkout | `<hub-root>/main-repo/`（可配置） | 是（唯一纳管仓库） |
| Team worktree | `<worktree_root>/<team-id>/`，必须在主仓库目录外 | **否**；只存在于本地 `.git/worktrees` 元数据 |
| 集成检查 worktree | `<worktree_root>/_integration/` | **否** |
| Hub 控制面 | `<hub-root>/.ic-hub/` | **否** |
| 本地私有依赖 | `<hub-root>/local-repos/<name>/` | **否**；不纳入团队分支 |
| 团队产物 | `<team-worktree>/ic-team/runs/<team-id>/` | 是（随 team 分支；H1 后合入 main） |
| 原始工具产物 | `.ic-hub/artifacts/<team-id>/...` 或 CI artifact | **否**；报告引用路径/版本/哈希 |

- worktree 绝不放进主仓库目录内部；若检测到位于仓库内，先停止并请人调整布局，不得继续创建或提交。
- 不使用 Git submodule；不在主仓库内嵌套/初始化第二个团队可写的 Git 仓库。

## 2. 分支、worktree 与 ID

- `team-id` 唯一，建议 `T-<YYYYMMDD>-<NN>`；返工 cycle 用 `T-...-c2` 等新 ID。
- 分支：`ic/<team-id>`；创建时记录 `base_sha = git rev-parse <protected_branch>`。
- worktree：`git worktree add -b ic/<team-id> <worktree_root>/<team-id> <base_sha>`；失败/已存在即停，不覆盖。
- 一 team 一 worktree：DE/DV 在同一 worktree 的不同授权路径并行；不为任何成员角色（ARC/DE/DV/REV 及启用后的预留角色）再建 worktree。
- 团队分支一旦存在 gate 标签，不 rebase、不删除重命名、不 force-push。
- `git worktree list --porcelain` 必须能解释每个条目；失效条目用 `git worktree prune` 清理，不手删 `.git/worktrees`。

## 3. 路径归属与锁

- Registry 中每个 active team 登记 `owned_paths`（模块/目录/文件）。新 team 想写与活动 team 重叠的路径：阻止创建或要求人/TL 明确串行/拆分并记录；仅读共享不冲突。
- 锁以原子方式创建：`mkdir .ic-hub/locks/<lock-name>` 成功即获得；目录已存在即被占用，不自动删除（需确认 stale 才由 TL/人清理）。
- 锁类型：
  - `main-merge`：H1 合并/更新 main 的短时锁，合并与记录完成后立即释放。
  - `path:<path-key>`：可选，长任务占用重叠路径时使用；与 registry `owned_paths` 一致。
- 每个锁写 `owner.json`：team-id、thread/session、时间、原因。死锁/陈旧锁只允许人工确认后清理，并在 decision log 记录。

## 4. 角色 Git 权限

- TL：唯一 Git 写者。`worktree add`、commit、tag、试合并、H1 merge、终止清理、registry 维护。
- 所有成员角色（ARC/DE/DV/REV 及启用后的预留角色，含其绑定的专属技能）：只读（status/diff/log/show）；禁止 commit、branch、checkout/switch、reset、restore、clean、rebase、merge、stash 清理、push。只写任务包授权路径。
- 共享产物通过 worktree 路径读取；文件落盘不算消息/轮次；不得在文件/commit 信息里夹带给其他角色的问题或指令。
- TL 提交前必须核对 `git status --porcelain` 与 staged diff，只 `git add` 授权路径；产物中不得包含 `.ic-hub`、worktree 路径、raw 工具输出、大文件、密钥或个人环境文件。

## 5. 本地私有子仓库 / 依赖

- 作为**只读外部依赖**放在 `local-repos/<name>/`，不在其中创建团队分支/worktree、不提交、不切分支。
- 每个 team 在 run manifest 中固定依赖集合：每个依赖的路径/名称、`commit_sha`；如有未提交改动，记录 `dirty=true` 与 diff 指纹（如 `git diff | sha256`）。同一 cycle 依赖快照不得变化；若必须变化 -> 升级 TL/人并重新验证。
- 构建通过环境变量/配置引用依赖路径；不要在已提交代码中写死本机路径；必要的 worktree 内链接必须被本地 exclude 且不暂存。
- 如团队必须修改依赖：先升级人。仅将改动以 patch 形式保存在 team worktree 的 `ic-team/runs/<team-id>/patches/`（随 team 分支提交）；是否应用/如何版本化由人决定，不把私有仓库并入团队分支。若该“子仓库”本质是项目交付物，应先并入主仓库普通目录。

## 6. Worktree 清理

- 归档/合并完成后：确认 `git status --porcelain` 为空，所有需要的提交/标签已在主仓库对象库。
- `git worktree remove <path>`（不加 `--force`）；再 `git worktree prune`；移除后 `git branch --list ic/<team-id>` 应仍在（archive 保留）。
- 仅当人明确 `discard`：可丢弃未提交内容并移除 branch/worktree；仍须在 `.ic-hub/archive/` 和 termination record 留痕；禁止对仍有未归档提交的分支做强制删除。
- 终止/关闭后从 registry 释放 `owned_paths` 与锁；不删除团队已打的 git 标签，除非用户明确要求清库。
