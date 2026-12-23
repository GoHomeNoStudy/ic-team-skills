# 决策台账 — `<team-id>`

记录所有 gate 结论、人工决策、TL 授权内决定、变更请求（CR）、终止与返工。没有登记的决定不得作为下游执行依据。

## 1. Gate 与人工签字

| Gate | 日期/轮次 | 决策人 | 依据（产物/版本/REV verdict） | 决定（approved / conditional / rejected / deferred） | 条件/残余风险 | 快照 SHA | Tag | 记录位置 |
|---|---|---|---|---|---|---|---|---|
| H0 需求基线 | `G-H0` R? | Human | `REQ-vX.Y` | ... | ... | `...` | `ic/<team-id>-h0` | 本文件 |
| G1 架构冻结 | Phase 1 R3 | TL + REV | `ARCH-vX.Y` + `REV-01` | ... | ... | `...` | `ic/<team-id>-g1` | ... |
| G2 交付就绪 | Phase 2 R3 | TL + REV | DE/DV/REV（及启用的预留角色）交付 + 试合并兼容检查（`main_sha`） | ... | ... | `C=...` | `ic/<team-id>-g2` | ... |
| H1 最终验收 | `G-H1` R? | Human | `acceptance-package` + candidate `C` | ... | ... | H1 record `D=...` | `ic/<team-id>-h1` | ... |
| H1 合并 | H1 后 | TL（人已接受 `C`） | merge lock + `main` SHA 未漂移 | merged | ... | merge commit `merge_sha=...` | 无（记 SHA） | ... |

> 只有 TL 可以登记人工决定；必须来自人的明确消息，不得推定或代签。H1 人接受的是候选 `C` 的交付内容；`D` 仅追加验收/决策记录，不得改代码/测试/架构/证据。

## 2. 人工决策与变更请求（CR）

| 编号 | 关联线程 | 触发/背景 | 影响的需求/架构/任务 | 选项与 TL 建议 | 人的决定 | 新基线版本 | 旧 cycle 状态 | 新 team-id / 分支 | 状态 |
|---|---|---|---|---|---|---|---|---|---|
| `G-CR-01` / `CR-01` | ... | ... | ... | ... | ... | `REQ-vX.Y` / `ARCH-vX.Y` | `superseded` | `T-...-c2` / `ic/T-...-c2` | open/closed |

## 3. TL 授权内决定

| 编号 | 日期/轮次 | 事项 | 依据（基线条款） | 决定 | 影响范围 | 是否需追认 |
|---|---|---|---|---|---|---|
| `D-01` | ... | ... | ... | ... | ... | 否/是（说明） |

## 4. 终止、Superseded 与登记

| 类型 | 触发原因 | 当前阶段/Gate | 决定人/批准 | 处置 | 快照 SHA/Tag 或清理 | 终止/返工记录位置 |
|---|---|---|---|---|---|---|
| 终止（archive/discard） | ... | ... | Human / TL+人确认 / H0 前 TL | ... | `...` / `ic/<team-id>-terminated` | `logs/termination-record.md` |
| superseded | H1 拒绝/CR/冲突 | ... | Human / TL | 旧 cycle 保留、开新 cycle | 旧 HEAD `...`；新 `team-id` | 本文件 + `run-manifest.md` |

## 5. Gate / 线程结论摘要

- H0：`...`
- G1：`...`
- G2：`...`（兼容检查 `main_sha=...`，`candidate_sha=...`）
- H1：`...`（人接受 `C=...`；`h1_record_sha=D=...`；`merged_main_sha=...`）
- 带条件接受项汇总：`...`（负责人、期限、证据）
- 本地私有依赖变更/豁免：`...`
