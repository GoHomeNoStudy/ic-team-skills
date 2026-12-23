# 终止记录 — `<team-id>`

> 任意阶段终止都必须填写本文件（`ic-team/runs/<team-id>/logs/termination-record.md`），并同步 `logs/decision-log.md`、`logs/round-ledger.md` 和 `run-manifest.md`。

## 1. 元数据

| 字段 | 内容 |
|---|---|
| Team ID / Cycle | `T-...` |
| Requirement / 当前阶段 / Gate | `REQ-...` / Phase `?` / `H0/G1/G2/H1/Phase?` |
| 终止时轮次 | 各活动线程已用轮次（如 `T-DE-01 R2/3`） |
| 终止时间 | `...` |
| 终止类别 | `human_cancel` / `h0_rejected` / `gate_failed` / `blocked_no_path` / `h1_rejected_stop` / `cr_superseded` / `other` |
| 授权/批准 | 人直接决定（消息/轮次）或 TL 停派 + 人确认（记录 `G-*` 轮次或消息）；H0 前 TL 可直接关闭（注明） |

## 2. 原因与最后状态

- 终止触发与原因（人要求 / 越界 / 上游冲突 / R3 无解 / 试合并冲突 / 驳回 / 超期 / 其他）：...
- 最后有效基线：`REQ-vX.Y`、`ARCH-vX.Y`（如有）。
- 终止时 team 分支 HEAD SHA：`...`；最近 gate tag/快照：...
- 本地私有依赖锁定：名称 + commit SHA/指纹（与 `run-manifest` 一致）。
- 未关闭线程/任务/问题：列 ID、状态、为何未解决。
- 尚未完成的验证/评审/证据：...
- 若重启，需要人决定的事项：...

## 3. 处置方式

| 项目 | 选择/结果 |
|---|---|
| 处置 | `archive`（默认） / `discard`（仅人明确要求） |
| Terminal snapshot commit | `...`（含 `Team-ID`、`IC-Gate`） |
| 终止 tag | `ic/<team-id>-terminated`（archive）或 无（discard） |
| Branch | 保留（archive） / 删除（discard，人批准记录） |
| Worktree | 已移除（`git worktree remove` 无 `--force`） / 其他：... |
| Artifacts | 原始产物归档位置/哈希：... |
| 锁/会话 | `main-merge`/路径锁已释放；角色会话已关闭；下游任务已标 cancelled |
| Registry | 状态 `terminated`；归档位置/记录编号 |
| `superseded_by` | 新 `team-id`（若因 CR/返工，另填 CR 编号） |

## 4. 人批准/知悉记录

| 轮次/消息 | 人给出的终止/归档/丢弃指示 | 条件 | 记录位置 |
|---|---|---|---|
| ... | ... | ... | `logs/decision-log.md` |

## 5. 收尾核对

- [ ] 不再有活动轮次/待发任务；终止通知不要求成员回复。
- [ ] `decision-log`、`round-ledger`（所有活动线程 closed/terminated）、`run-manifest` 已更新并由 TL 提交（archive 时）。
- [ ] 未合并 `main`、未改写历史、未 force push。
- [ ] worktree 已安全移除；archive 保留分支/tag；discard 有明确批准与留痕。
- [ ] 锁释放、registry 归档、原始产物索引/哈希已记录。
