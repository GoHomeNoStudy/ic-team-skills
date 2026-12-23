# Run Manifest — `<team-id>`

> 本文件随 team 分支入库（`ic-team/runs/<team-id>/run-manifest.md`），更新时由 TL 提交并在台账记录 SHA。**不得写入机器绝对路径、`.ic-hub` 运行时路径或密钥**；worktree 绝对路径只在非入库的 `.ic-hub/registry.json` 中维护。

| 字段 | 内容 |
|---|---|
| Team ID / Cycle | `T-...`（返工：`T-...-c2`） |
| Requirement ID / 标题 | `REQ-...` / ... |
| 主仓库 / 主干分支 | `<repo-name>` / `main` |
| Team 分支 | `ic/<team-id>` |
| Base SHA | `<创建时 main 的 commit SHA>` |
| Worktree 解析 | `.ic-hub/registry.json` → `teams.<team-id>.worktree`（不入库） |
| Owned Paths | `...`（与 registry/任务包一致） |
| 状态 | `created / active / waiting_human / ready_for_integration / accepted / merged / closed / terminated / superseded` |

## 1. 本地私有依赖锁定（只读外部依赖）

| 依赖名 | Commit SHA | 工作区是否 dirty | Diff 指纹（dirty 时） | 引入轮次/变更记录 |
|---|---|---|---|---|
| `local-ip-xxx` | `...` | 否 | - | Cycle 开始锁定，本 cycle 不变 |

> 依赖变化必须经 TL 升级/人批准并在台账记录；不得把私有仓库内容提交到 team 分支；如需产出改动，放 `patches/`。

## 2. 基线、轮次与快照

| 阶段 / 门禁 | 基线版本 / 候选 | 快照 commit SHA | Tag | 批准/结论 | 记录位置 |
|---|---|---|---|---|---|
| Phase 0 / H0 | `REQ-vX.Y` | `...` | `ic/<team-id>-h0` | approved / conditional | `logs/decision-log.md` |
| Phase 1 / G1 | `ARCH-vX.Y` | `...` | `ic/<team-id>-g1` | REV verdict + TL freeze | ... |
| Phase 2 / G2 | candidate `C` | `...` | `ic/<team-id>-g2` | DE/DV/REV（及启用的预留角色）+ 试合并兼容 | ... |
| Phase 3 / H1 | accepted `C`；H1 record `D` | `D=...`（tag on D） | `ic/<team-id>-h1` | 人接受 `C` | ... |
| 合并 | main merge commit（`merge_sha`） | `...` | 无（记录 SHA） | 已合入 main | ... |
| 终止（如有） | 终止时 HEAD | `...` | `ic/<team-id>-terminated`（archive）或 discard | 见 termination record | ... |

- `C` 是 H1 验收的交付候选；`D` 是 H1 后仅改验收/决策记录的 docs-only commit；`merge_sha` 是 `main` 上含 `Team-ID` 的 merge commit；`M` 仅指 G2 兼容检查时的 `main` SHA。
- 轮次台账中每轮记录对应 checkpoint SHA；若未 commit 则必须说明原因（无变更）。

## 3. 路径归属与返工/终止状态

- `owned_paths` 变更记录：...（何时、与哪个 team 协调）
- `superseded_by`：`<new-team-id>` / 无
- 终止摘要（如有）：阶段、原因、archive/discard、人批准记录 → 详见 `logs/termination-record.md`
- Worktree 清理：已移除 / 未移除（原因、负责人）

## 4. 角色与专属技能绑定

| 角色 | 本 team 状态 | 绑定专属技能（ID@版本） | 挂载阶段 / 触发点 | 预期交付 / 证据 |
|---|---|---|---|---|
| TL | 启用（默认） | 无 | — | 按任务包 |
| ARC | 启用（默认） | 无 | — | 按任务包 |
| DE | 启用（默认） | 无 | — | 按任务包 |
| DV | 启用（默认） | 无 | — | 按任务包 |
| REV | 启用（默认） | 无 | — | 按任务包 |
| DC | 预留 / 未启用 | — | — | — |
| DFT | 预留 / 未启用 | — | — | — |
| STA | 预留 / 未启用 | — | — | — |
| PR | 预留 / 未启用 | — | — | — |

> 仅在启用预留角色或给某角色绑定专属技能时更新对应行（例如把 `预留 / 未启用` 改为 `启用`，写出技能 ID@版本、阶段/触发点与预期证据），并同步任务包 §3.5；未启用/未绑定保持上表默认。技能只增强所属角色的方法与证据，不改变基线、gate 或 Git 权限；登记规则见 `references/role-extensions.md`。
