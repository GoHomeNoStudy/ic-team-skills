# 集成、合并、状态机与终止规则

## 1. Registry 状态机

```text
created -> active <-> waiting_human -> ready_for_integration
        -> accepted -> merged -> closed
任意非终态 -> terminated
任意非终态 -> superseded（返工/CR 后由新 cycle 接替）
```

- `waiting_human`：H0/H1 或 `G-CR-*` 等待人的决定；不合并、不继续派工、不擅自降级。
- `ready_for_integration`：G2 已通过且试合并无冲突。
- `accepted`：人已在 H1 接受精确 `candidate_sha`；`merged`：已进入 `main`；`closed`：worktree 已清理。
- 每次状态/标签/SHA 变化由 TL 更新 `.ic-hub/registry.json`（原子落盘，不提交）。

## 2. G2 兼容检查（试合并）

前提：团队候选快照已提交（候选 SHA 为 `C`；G2 通过后打 `-g2`），`main` 当前 SHA 为 `M`。

1. 确认 `_integration` worktree 无残留状态；以 detached HEAD `M` 建立/复用集成检查 worktree（不得与主 checkout 抢同一分支）。
2. 在 `M` 上做**不提交的试合并**：`git merge --no-ff --no-commit C`（或等价的 merge-tree 只读检查）。不得修改候选分支。
3. 若成功且无冲突：记录 `compatible=true`、`main_sha=M`、`candidate_sha=C`、检查时间；运行 `git merge --abort`（或等价清理），删除临时状态。
4. 若有冲突：记录冲突文件清单并 `abort`；**不手工解决后继续**。G2 不通过，TL 按 `ic-team` 的“无 R4”升级人：新 cycle / 调范围 / 终止。不得在 `_integration` 中提交修复。
5. 若 `main` 已变化：重新以最新 `main SHA` 检查；旧结果作废。

> G2 试合并只证明 Git 可合并；语义/功能影响仍由 DV/REV 在团队 cycle 内验证。

## 3. H1 合并到 main

记号：G2 就绪时团队分支 HEAD 为验收候选 `C`（`candidate_sha`，已打 `-g2`，已含待签的验收包）；人 H1 接受的是 `C` 的交付内容（代码/测试/证据）。人给出明确决定后，TL 在 team 分支追加一个**仅修改 `ic-team/runs/<team-id>/` 验收/决策记录的 docs-only commit `D`**（`docs(ic-team): record H1 final acceptance`，带 `Team-ID`、`IC-Gate: H1`），在 `D` 上打 `-h1` tag。`D` 不得改动 `C` 的任何交付内容（代码、测试、架构、证据）；若需要改动，就不是 H1 通过，而是拒绝/新 cycle。

1. 记录人明确 H1 决定：接受/带条件接受/拒绝，对应候选 `C` 的 SHA。拒绝或需改交付内容 -> 不创建 `D`、不合并。
2. TL 创建 `D` 并打 `ic/<team-id>-h1` annotated tag；registry 记 `candidate_sha=C`、`accepted_code_sha=C`、`h1_record_sha=D`。
3. 获取 `main-merge` 锁（`mkdir .ic-hub/locks/main-merge` 原子创建，写 `owner.json`）；若锁已存在则等待/升级，不抢锁、不删锁。
4. 重新读取 `main` SHA：必须等于 G2 检查时的 `M`，且试合并 `C` 为无冲突。若 `main` 已变化：重新做 G2 试合并（对 `main` 新 SHA 检查 `C`/`D`）；无冲突则更新兼容记录，有冲突或需改交付内容 -> 释放锁并走升级/新 cycle，不能用原验收合并。
5. 在受控集成上下文将 `ic/<team-id>`（HEAD=`D`）以 `--no-ff` 合入当前 `main`，使用 merge commit 消息（必须含 `Team-ID` 与 `IC-Gate: H1`，正文写 `accepted_code_sha=C`、`h1_record_sha=D`、`main_sha=M`）。不改写候选分支历史。若仓库采用 PR/受保护分支平台，等价执行：PR 标题/描述符合规范并带 Team-ID，合入方式选择 merge commit，不使用 squash/rebase。
6. 合并后记录 `merged_main_sha` 到验收记录/registry；不移动/覆盖 `-h1` tag。
7. 更新 registry 为 `merged` → `closed`；释放 `main-merge` 锁；归档 registry 条目；移除 team worktree（保留 `ic/<team-id>` 分支与 tag），`git worktree prune`。清理前确认 worktree 干净。
8. 若 main 受远端保护：只按仓库流程 push 已接受合并；永不 force-push `main` 或团队已打 tag 的分支。

## 4. 冲突处理原则

- **不静默解决冲突**：G2 试合并冲突 / H1 时 main 漂移冲突，都意味着原候选已不再可直接验收。
- **不靠 rebase 改写证据**：候选分支的 gate 标签/SHA 固定；合并必须保留候选提交与 merge commit。
- 解决冲突需要改代码/接口 -> 必须走 CR 或新 cycle（新 `team-id`，从更新后的 `main` 开始），重新取得三轮内的 DV/REV 证据与 H1 人验收。
- 除 Git 文本冲突外，路径归属重叠造成的语义冲突同样按失败升级处理，不自行合并两个团队对同一模块的修改。

## 5. 终止（archive / discard）

终止可由人在任意阶段发起；TL 在 H0 前或硬阻塞时立即停止派工，但 H0 后正式终止需人确认（详见 `ic-team` 生命周期）。

### Archive（默认）

1. 冻结成员：不再发下一轮、不建新任务；将当前轮已有改动收拢归档。
2. 写终止记录（`ic-team/templates/termination-record.md`）与决策台账；写清阶段、原因、最后基线、未决项、人决定。
3. 在 team 分支提交 terminal snapshot：
   - 类型/消息遵循提交规范，如 `chore(ic-team): archive terminated team <team-id> at <phase>`；
   - footer 含 `Team-ID`、`IC-Gate`（当前阶段）；正文写终止原因与未决项。
4. 在 terminal snapshot 上打 `ic/<team-id>-terminated` annotated tag（若工作区无改动可对当前 HEAD 打，并在记录写 SHA）。
5. 不合并 `main`；不修改 `main`。
6. 确认 worktree 干净后移除 worktree（`git worktree remove`，不用 `--force`），保留 branch/tag；释放路径/合并锁，归档 registry 记录，关闭角色会话。
7. 若存在未提交/未跟踪的授权产物：先提交/归档；确实无法提交的生成物放 `.ic-hub/artifacts/<team-id>/` 并记哈希；移除时仍不得强制。

### Discard（仅人明确要求）

1. 人书面确认丢弃；记录 approval 到终止记录/决策台账。
2. 不需要保留 branch/tag 时可删除 team 分支；若 worktree 有脏改动，须在人明确授权并记录后才可强制移除。
3. 释放锁、移除 worktree、清理 registry；仍须在 `.ic-hub/archive/` 与 `ic-team` 决策记录中保留终止原因与最后 `base_sha`/HEAD SHA，不能“无痕消失”。
4. 不得 discard 已被 H1 接受并合并的 `main` 历史；如需撤回另走 revert/CR。

## 6. Superseded（返工/新 cycle）

- H1 拒绝、重大 CR 或冲突返工：旧 cycle 状态 `superseded`，记录 `superseded_by=<new-team-id>`，保留旧 branch/tag/记录，**不删除、不改写**。
- 从更新后的 `main` SHA 建新 `team-id`（如 `T-...-c2`）、新分支 `ic/<team-id>` 和新 worktree；旧工作区移除或由人决定是否保留只读；新 cycle 从 R1 重新计数，旧产物可作为只读输入引用。
- 旧 cycle 的未关闭线程全部标 `superseded`，不再回复；不把旧任务包/轮次挂到新 team-id 上。
