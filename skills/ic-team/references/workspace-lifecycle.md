# 工作区与 Git 生命周期（ic-team ↔ git-team-workspace）

本文件定义 `ic-team` 何时调用 `git-team-workspace`；具体 Git/worktree/提交消息/合并/清理机制以 `git-team-workspace` skill 为准。两者冲突时，流程决策（何时可提交/合并/终止）以本文件与 `workflow.md` 为准，操作细节以 `git-team-workspace` 为准。

## 1. 单主仓库模型

- 只有一个受保护的**主仓库**（主干 `main`）；每个需求/cycle 一个 `team-id`，从创建时的 `main` SHA（`base_sha`）建分支 `ic/<team-id>` 和**仓库外** worktree。
- 一 team 一 worktree；所有成员角色（当前 ARC/DE/DV/REV，以及启用后的预留角色）都在同一 worktree 的授权路径下工作，不按角色拆 worktree。
- 主 checkout、worktree、`.ic-hub/` 控制面互不混淆：worktree 与 `.ic-hub/` **不入库**；worktree 不在主仓库目录内。
- 本地私有子仓库/依赖放主仓库外（如 `<hub-root>/local-repos/<name>/`），作为**只读、固定 SHA/脏指纹**的外部依赖；不建团队分支/worktree、不用 submodule、不入库。需要修改时升级人，改动仅以 patch 存 `runs/<team-id>/patches/`。
- 团队记录、代码、测试与文档在 team worktree 的 `ic-team/runs/<team-id>/` 与正常项目路径中；由 TL 提交到 team 分支。

## 2. 权限与证据边界

- **TL 唯一 Git 写者**：创建 worktree、checkpoint commit、gate commit/tag、试合并、H1 合并、终止清理、registry/locks。
- 所有成员角色（ARC/DE/DV/REV 及启用后的预留角色，含其绑定的专属技能）：Git 只读（status/diff/log/show），仅修改任务包授权路径；禁止 commit/branch/switch/reset/clean/merge/rebase/stash 清理/push。
- Git 产物中不得出现：`.ic-hub/`、worktree 路径、原始仿真/综合/覆盖率数据库、波形、构建目录、大文件、密钥。原始产物放 `.ic-hub/artifacts/<team-id>/` 或 CI artifact，由报告记录路径/哈希。
- 提交消息采用 **Conventional Commits 1.0.0 + `Team-ID: <team-id>`**（可加 `IC-Thread`/`IC-Round`/`IC-Gate`/`Refs`），完整规则与示例见 `git-team-workspace/references/commit-policy.md`。
- `main` 只接收 H1 人验收后的快照；禁止团队直推、force-push 或改写已打 gate 标签的历史。

## 3. 阶段 ↔ Git 动作

| 节点 | `ic-team` 动作 | 调用 `git-team-workspace` / Git 结果 |
|---|---|---|
| Phase 0 开始 | 分配 `team-id`，建 `runs/<team-id>/`、`run-manifest.md`，登记 `owned_paths` | 从当前 `main` 建 `ic/<team-id>` + 仓库外 worktree；`base_sha`、依赖 SHA 入 manifest/registry；状态 `active` |
| 每轮收口 | TL 更新台账/产物 | TL 在 team worktree 做 checkpoint commit（`chore(ic-team): checkpoint ...`，带 `Team-ID`、适用 `IC-Thread/Round`），台账记 commit SHA |
| H0 通过 | 需求基线 + H0 决策记录 + manifest 更新 | 提交并打 annotated tag `ic/<team-id>-h0`；否则不得下派 ARC |
| G1 通过 | 架构规格 + 评审 + G1 决策 + 冻结 `ARCH-vX.Y` | 提交并打 `ic/<team-id>-g1`；后续 DE/DV/REV（及启用后的预留角色）任务包写明 worktree、branch、base SHA、写入范围、Git 只读 |
| Phase 2 各轮 | R1/R2/R3 任务包和同步链 | 仅 TL 做 checkpoint；R2/R3 产物落盘通过共享 worktree 路径；成员 Git 只读 |
| G2 就绪 | DE/DV/REV（及启用后的预留角色）无 Blocker/Major，验收包草案完成，记 `candidate_sha=C` | 在 `_integration` 对当前 `main` 试合并 `C`；无冲突后 TL 提交 G2 快照并打 `-g2`；有冲突/失败按无 R4 升级，不进入 H1 |
| H1 决策 + 合并 | 人接受 `C` 的交付内容；TL 记录 H1 决定、条件、候选 SHA | TL 追加 docs-only commit `D`（只改 `runs/<team-id>/` 验收/决策记录，不改交付内容），打 `-h1`；获取 `main-merge` 锁，核对 `main` 未漂移，`--no-ff` 合并 `D` 到 `main`（merge commit 含 `Team-ID`、`IC-Gate: H1`、`accepted_code_sha=C`），记录 `merged_main_sha` |
| 收尾 | 验收签字、残余风险/产物索引、TL 总结 | registry `merged`→`closed`；释放锁；确认 worktree 干净后 `git worktree remove`（不 `--force`）+ `git worktree prune`，保留 branch/tag |
| CR / H1 拒绝返工 | 写 `G-CR-*`/新基线；旧 cycle 标 `superseded` | 旧 branch/tag 保留；从更新后 `main` 建新 `team-id`（如 `-c2`）和新 branch/worktree；新 cycle 从 R1 重新计数；旧产物只读引用 |
| 任意阶段终止 | 停止派工/轮次，写 `termination-record.md` 与决策台账 | 默认 archive：terminal snapshot commit（含 `Team-ID`）+ `-terminated` tag，绝不合并 `main`，移除 worktree 并保留 branch/tag；仅人明确 discard 才删分支/丢弃；释放锁并归档 registry |

> G2 试合并只检查 Git 可合并性；DV/REV 负责交付内容语义验证。H1 后的 `D` 仅记录验收事实；若需修改任何交付内容，必须拒绝并走新 cycle，不能用 `D` 夹带修改。

## 4. 多团队并发规则

- 每个需求/cycle 独立 `team-id`、branch、worktree；不同 team 不共享分支/worktree。
- `owned_paths` 必须登记；与其它活动 team 重叠的写入路径必须先串行或拆分清楚，重叠未解决不得创建/继续。
- 每 team 的 TL 只写自己的 worktree；集成检查 `_integration` 不用于团队开发；`main` 合并需 `main-merge` 短时锁且仅人验收后执行。
- 若 `main` 在 G2 检查/H1 合并之间移动：重做兼容检查；有新冲突或需改内容则原验收失效，升级人开新 cycle/重新验收，不静默 rebase/解决冲突。

## 5. 终止协议（任意阶段）

**权限**：人可随时终止；TL 可在 H0 前立即终止/关闭无基线需求；H0 后 TL 可因硬阻塞/越界/R3 无解立即停派工并升级，但正式终止需人确认（人明确终止、或人在升级选项中选择终止）。

1. **冻结**：不再发新的成员轮次/任务包；已收到的本轮结果只归档，不进入下一轮；`G-*` 未决线程终止；成员停止工作。终止对成员是终局通知，不计轮、不要求回复。
2. **登记**：填写 `templates/termination-record.md`；在 `logs/decision-log.md` 写终止决定（阶段、原因、决定人、最后基线、未决项、人批准记录）；同步 `round-ledger` 关闭所有活动线程、`task` 状态标 cancelled；更新 run manifest 状态。
3. **Git 落盘**：
   - 默认 **archive**：TL 在 team 分支提交 terminal snapshot（经 `git-team-workspace`，如 `chore(ic-team): archive terminated team <team-id> at <phase>`，含 `Team-ID`、`IC-Gate`，正文写原因/未决项），打 `ic/<team-id>-terminated` tag；**不合并 `main`**。若清理时发现未提交/未跟踪授权产物，先归档/放 artifact store 并记录哈希。
   - **discard**：仅人明确要求；按 `git-team-workspace` 删除分支/worktree，但仍须保留 termination record 与 hub archive。
4. **清理**：释放 `main-merge`/路径锁；关闭角色会话；移除 worktree（不加 `--force`）并 `git worktree prune`；registry 标记 `terminated`/归档；下游任务标 cancelled。
5. **后续**：如需重启同一需求，不能复活旧线程/旧分支；由人批准新基线后创建新 `team-id`/branch/worktree；旧 artifact 可作只读输入。
