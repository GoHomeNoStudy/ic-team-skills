# 阶段流程与 Gate

## 总览

| 阶段 | 参与角色 | 入口 | 出口 | 人的参与 |
|---|---|---|---|---|
| Phase 0 需求 | TL、人 | 人的原始需求 | H0 需求基线获批 | **H0 验收（必需）** |
| Phase 1 架构与评审 | TL、ARC、REV | H0 基线 | G1 架构冻结 | 仅 CR/超授权决策时 |
| Phase 2 设计/验证/评审 | TL、DE、DV、REV | G1 冻结架构 | G2 交付就绪 | 仅 CR/超授权决策时 |
| Phase 3 集成与验收 | TL、人 | G2 就绪 | H1 最终验收 | **H1 验收（必需）** |

默认人工 gate 是 H0 与 H1；如人要求可加开架构人工评审，但不能省略 H0/H1。所有任务包用 `templates/task-packet.md`，所有线程用 `templates/round-ledger.md` 记账，gate/变更用 `templates/decision-log.md`；团队记录位于 `<team-worktree>/ic-team/runs/<team-id>/`，`run-manifest.md` 记录基线与快照 SHA。Git/worktree 由 `git-team-workspace` 按 `references/workspace-lifecycle.md` 执行：TL 在每轮收口后做 checkpoint commit（Conventional Commits + `Team-ID`），H0/G1/G2/H1 打对应 annotated tag。

> **预留角色与专属技能（默认不启用）**：上表为默认基线角色（TL/ARC/DE/DV/REV）。`DC`/`DFT`/`STA`/`PR` 为预留角色，默认 `reserved`：不参与本流程、不占轮次、不产生产物、不阻塞任何 gate。后续补全启用后，按 `references/role-extensions.md` 挂入 G1 之后、G2 之前的约定同步点，并由人确认其对交付/验收/门禁的影响；角色专属技能只能增强所属角色的方法/证据，不改变阶段入口/出口与 gate 条件。

---

## Phase 0 — 需求澄清（TL ↔ 人）

0. **建立 team 工作区**：TL 调用 `git-team-workspace` 从当前 `main` 建唯一 `team-id` 的 `ic/<team-id>` 分支和仓库外 worktree；记录 `base_sha`、`owned_paths`、本地私有依赖的 SHA/脏指纹到 `run-manifest.md`。H0 前无主仓库/无 Git 时先问人。
1. TL 把原始需求整理成结构化草稿（写入 `runs/<team-id>/requirements/intake.md`）：目标、功能点、关键约束、初步范围外、未知项。
2. 只问“无法从上下文推断且影响范围/约束/验收”的问题；能从上下文判断的写为显式假设，留到 H0 一起确认。每轮问题按阻塞程度排序并一次问完，`G-H0` 最多 3 轮。每轮收口后 TL 做 checkpoint commit 并在台账记 SHA。
3. 在 `G-H0` 最后一轮（或提前收敛时）提交 `requirements-baseline.md` 草案，请人明确决定：批准 / 带条件批准 / 拒绝。带条件批准的条件要转化为可验证约束；拒绝则记录并按终止/关闭协议处理，不进入 Phase 1。
4. 人批准后冻结 `REQ-vX.Y`，写入决策台账与 manifest，由 TL 提交并打 `ic/<team-id>-h0`；H0 tag 之前不得向 ARC 下派任务。

**H0 检查清单**：需求有唯一 ID 且可验证；每条有可观察验收标准；PPA/性能/功耗/面积/时序/DFT/合规等约束已列；范围外明确；假设与待决项已确认或标为约束；变更控制规则已写明；`run-manifest` 与依赖锁定已记录；如启用预留角色或绑定专属技能，其范围、产物、验证标准及对交付/验收的影响已列明并经人确认（未启用则不适用）。

---

## Phase 1 — 架构与评审（ARC + REV，TL 协调）

入口：H0 批准的 `REQ-vX.Y`（`ic/<team-id>-h0` 已打）。TL 同时给 ARC（`T-ARC-01`）与 REV（`T-REV-01`）下派任务包，明确上游、边界、验证标准、team worktree/branch/base SHA、`owned_paths` 写入范围与“Git 只读”权限；两者只与 TL 对接。

### 三轮里程碑

| 角色 | R1 | R2 | R3 |
|---|---|---|---|
| ARC | 需求解读、执行计划、假设与批量问题 `Q-*` | 完整架构草案（含接口契约、时钟复位、寄存器、PPA 预算、追踪矩阵、风险） | 按 REV 发现与 TL 裁决修订后的最终架构候选 |
| REV | 评审计划、检查清单、评审依据与验收要点 | 对架构草案的评审发现（级别/证据/要求动作） | 对最终候选的复核与最终 verdict |

### TL 主持的同步链

1. R1 并行：ARC 交计划/问题，REV 交评审计划。TL 汇总答复，必要时建 `I-*` 或开 `G-CR-*` 请人裁决，然后向 ARC 发 R2 指令。
2. ARC 在 R2 提交完整架构草案到任务包路径。TL 做完整性预检并把缺口记下；ARC 的 R2 暂不关闭，TL 也**不向 ARC 发额外中间消息**。
3. TL 向 REV 发 R2 指令（附草案路径），关闭 REV 的 R1 并开启 R2；REV 评审草案并提交发现（R2）。
4. TL 把 REV R2 发现与自己的完整性缺口合并成**一条** ARC R3 指令（关闭 ARC 的 R2、开启 R3）；ARC 在 R3 提交最终候选。
5. TL 向 REV 发 R3 指令（附最终候选路径），REV 在 R3 提交复核与最终 verdict。
6. TL 做 G1 处置。全流程不得让 ARC 或 REV 超过 R3；也不得把同一问题拆成多个 `I-*` 规避上限。

> TL 在收到成员本轮回复后，为等待另一线程结果而暂缓回复，不产生额外消息或轮次；最终只发一次合并的下一轮指令。每轮收口后 TL 在 team worktree 做 checkpoint commit（Conventional Commits + `Team-ID`），台账记快照 SHA。

### G1 架构冻结检查清单

- REV verdict 为 `PASS` 或 `PASS WITH CONDITIONS`，且**无未解决 Blocker 或 Major**；Major 必须已修复。终审未修复的 Major 应按 `FAIL` 处理，不在 G1 正常冻结。
- `PASS WITH CONDITIONS` 仅可包含非阻断条件（Minor/Info 或明确不阻断验证的后续动作），并记录负责人/证据。
- 每条在范围需求映射到模块/接口/测试钩子；范围外有说明。
- 接口契约完整：方向、位宽、时钟域、时序/协议、复位、有效/握手规则；寄存器/地址映射明确。
- 时钟/复位/电源/DFT/错误处理/关键参数无影响 DE/DV 的 TBD。
- 假设、风险、条件有负责人和验证方式；如触及需求/范围/约束，已有 `G-CR-*` 人决策并更新基线。
- 冻结 `ARCH-vX.Y`，在决策台账记录；TL 提交 G1 快照并打 annotated tag `ic/<team-id>-g1`，随后才可下派 DE/DV。
- 未通过时（含 R3 后仍有 Blocker 或 Major、REV FAIL）：不发 R4；TL 升级人决定——批准新周期/变更基线、降范围或终止；不得直接进入 Phase 2。

---

## Phase 2 — DE 与 DV 并行设计、验证，REV 独立评审

入口：G1 冻结的 `ARCH-vX.Y` 与 `REQ-vX.Y`（`ic/<team-id>-g1` 已打）。TL **同时**下派 `T-DE-01`、`T-DV-01`、`T-REV-02`，三者从同一冻结基线启动；任务包必须写明 team worktree（由 registry 解析）、branch `ic/<team-id>`、base SHA、`owned_paths` 写入范围、共享同步路径和“Git 只读”权限。DE 与 DV 必须并行：DV 不等待 DE 的最终 RTL 才开始；REV 独立于 DE/DV。若启用预留角色，TL 按同一冻结基线、任务包与约定同步点下派其任务（`T-<ROLE>-NN`）；若绑定专属技能，按 `references/role-extensions.md` 在任务包 §3.5 写明并随任务包交给对应角色。

### 三轮里程碑

| 角色 | R1 | R2 | R3 |
|---|---|---|---|
| DE | 实现计划、模块拆分、接口核对表、工具/环境假设与批量问题 | RTL 候选 + lint/编译日志 + 冒烟/单元自测 + 首版 `design-delivery` | 修复 DV/REV 阻断发现后的最终 RTL + 最终 `design-delivery` |
| DV | 验证计划、需求→测试矩阵、测试平台架构、覆盖率目标、批量问题 | 测试平台/用例 + 对 DE R2 候选的首次回归、缺陷清单、覆盖率快照 | 对 DE R3 最终 RTL 的最终回归、覆盖率闭环、缺陷复核、最终 `verification-delivery` 与签核建议 |
| REV | 评审计划/检查清单（RTL 质量、接口、DV 充分性、证据标准） | 审计 RTL 候选、DV 计划/环境/用例质量，提交发现清单 | 复核 DE 最终交付与 DV 最终报告、缺陷关闭/豁免，提交终审 `review-report` 与 verdict |

### 轮内同步链（不额外计轮）

1. **R1（并行）**：TL 汇总三方计划/问题，能按基线回答的直接答；需其他角色的建 `I-*` 共享三轮计数；给出各自 R2 指令。R2 指令写明共享路径与同步点，使成员无需中途再问路径。
2. **R2 同步链**：DE 先把 RTL 候选落到约定共享路径（文件落盘不单独计消息；成员不得 commit；TL 统一 checkpoint）并提交 R2；DV 完成测试平台/用例并在约定同步点读取候选做首次回归；REV 同时审计候选与 DV 测试质量；三方各自把本轮完整结果合并成一条 R2 回复交给 TL。TL 汇总 DV 缺陷与 REV 发现，不向成员发额外的中间指令。
3. **R3 同步链**：TL 将 R2 的阻断/主要问题合并进 DE、DV 的 R3 指令——DE 修复并在约定同步点交最终 RTL 与最终交付；DV 等待 DE 最终 RTL 落盘后做最终回归、覆盖率闭环并交最终报告。DE 最终 RTL 与 DV 最终报告都可用后，TL 再向 REV 发 R3 终审指令（附路径），REV 提交一次终审 verdict。每个角色只提交一次 R3 回复；等待上游产物不是新一轮，不得借等待多发消息。R3 收口后 TL 做 checkpoint commit 并记 SHA。
4. TL 做 G2 处置。R3 后若出现新 Blocker/Major、REV 判 `FAIL`、证据缺失或 G2 试合并冲突：**无 R4**；G2 不通过，升级人决定（新周期/变更基线/降范围/带明确风险接收/终止）。

### G2 交付就绪检查清单

- DE：lint/编译通过或豁免获批；接口符合冻结契约；冒烟/单元自测与修复证据齐全；所有阻断发现已处置；最终交付物有路径与版本。
- DV：需求→测试追踪完整；回归命令/日志可复现；覆盖率达标或有明确缺口与豁免；未关闭缺陷有级别、复现和风险说明；最终报告与签核建议明确。
- REV：终审 verdict 为 `PASS` 或 `PASS WITH CONDITIONS`；无未解决 Blocker 或 Major（Major 必须修复）；PASS WITH CONDITIONS 仅含非阻断条件并记录负责人/证据。
- 扩展角色与专属技能（仅在启用/绑定时适用）：启用后的预留角色任务包验证标准全部满足、交付与证据经 TL 签收；绑定的专属技能输出/证据已并入所属角色交付与任务包核对；未启用/未绑定则不适用。
- TL：端到端追踪 `需求→架构→RTL→测试/结果→REV 结论` 闭合；交付包内的证据路径有效且版本一致；`run-manifest` 记录 `candidate_sha=C` 与本地依赖锁定。
- Git 兼容性：调用 `git-team-workspace` 在 `_integration` 对当前 `main` 试合并候选 `C`，无冲突并记录 `main_sha`/`candidate_sha`/检查结果；有冲突则 G2 失败，不手工在集成区修复后继续。
- G2 通过后：TL 提交最终交付/评审/验收包草案快照并打 `ic/<team-id>-g2`；候选 SHA 即 `C`，registry 状态 `ready_for_integration`。
- 任一项不满足（含试合并冲突）：G2 不通过；不得用“TL 自己接受”替代 REV 的 Blocker/Major 或缺失证据；进入升级/变更/终止。

---

## Phase 3 — 集成、最终验收与收尾（TL ↔ 人）

入口：G2 通过、`ic/<team-id>-g2` 已打、候选 `C` 的试合并无冲突。

1. TL 用 `templates/acceptance-package.md` 汇总：范围与基线、交付物索引、端到端追踪、DE/DV/REV 结论、试合并结果、未决风险/条件、自己的验收建议；写明候选 `C` 的 SHA。如启用了预留角色或绑定专属技能，同时汇总其结论与证据（未启用写“不适用”）。
2. 在 `G-H1` 向人提交验收请求；人提问由 TL 依据证据回答。该线程最多 3 轮，须得到明确决定：接受 / 带条件接受 / 拒绝（针对候选 `C`）。
3. 人拒绝：记录原因，走变更控制/新 cycle 或终止；不得合并 `main`，不得用后续 docs commit 夹带交付内容修改。
4. 人接受后：TL 记录签字、残余风险/条件（负责人、期限、证据），在 team 分支追加**仅修改验收/决策记录的 docs-only commit `D`** 并打 `ic/<team-id>-h1`（不得改代码/测试/架构/证据；若需改任何交付内容则属于拒绝/新 cycle）。registry 记 `accepted_code_sha=C`、`h1_record_sha=D`、状态 `accepted`。
5. TL 调用 `git-team-workspace` 获取 `main-merge` 锁并核对 `main` SHA 与试合并 `M` 一致后，用 `--no-ff` 将 `D` 合入 `main`（merge commit 遵守 Conventional Commits，含 `Team-ID`、`IC-Gate: H1`，正文写 `accepted_code_sha=C`、`h1_record_sha=D`）；记录 `merged_main_sha`。若 `main` 已漂移：重做兼容检查（`C`/`D` 对最新 main）；有新冲突或需改交付内容则原接受不覆盖新内容，暂停合并并升级人重新决策/新 cycle。
6. 合并后：registry `merged`→`closed`，释放锁；确认 worktree 干净后移除 worktree（不 `--force`）并保留 branch/tag；TL 给出简洁总结（含验收 SHA、合并 SHA、残余风险/条件、产物索引）。只有 TL 面向人输出。

## 终止（任意阶段）

- **权限**：人可在任何阶段终止；TL 在 H0 前可直接关闭无基线需求，或在 H0 后因硬阻塞/越界/R3 无解立即停派工并升级，但正式终止需人确认。H1 拒绝后选择停止也按终止处理。
- **立即动作**：不再发新轮次/新任务；已收到的本轮结果只归档；所有活动线程关闭、任务标 cancelled；终止通知对成员是终局处置，不计轮、不要求回复。
- **记录**：填写 `templates/termination-record.md`；在 `logs/decision-log.md` 记终止决定与授权；更新 `run-manifest.md`、`round-ledger.md`；写清最后基线、分支 HEAD SHA、未决项、处置（archive/discard）。
- **Git 处置**：默认 `archive`——TL 在 team 分支提交 terminal snapshot（Conventional Commits + `Team-ID` + `IC-Gate`，正文写原因/未决项），打 `ic/<team-id>-terminated`，**不合并 `main`**；确认 clean 后移除 worktree（不 `--force`），保留 branch/tag；归档 registry、释放锁、关闭会话。只有人明确要求 `discard` 才删除分支/丢弃未提交内容，并在 termination record 保留批准与痕迹。
- **返工/重启**：终止后不复活旧线程/分支；需新需求/新基线并重新建 `team-id`/branch/worktree，从 Phase 0/R1 开始。

## 变更控制（CR）

- 触发：需求/验收标准/范围变化；架构接口/PPA 超基线变更；REV/DV 在 R3 后暴露的阻断问题；G2 试合并冲突需改代码；H1 拒绝后的返工。
- 流程：TL 写 CR 说明（触发、影响的需求/接口/任务/证据、选项与建议）→ `G-CR-*` 请人明确批准/拒绝（≤3 轮）→ 批准则更新基线版本、记录决策；旧 cycle 标 `superseded` 并保留 branch/tag/记录；从更新后的 `main` 创建**新 `team-id`**（如 `T-...-c2`）、新 branch `ic/<team-id>` 和仓库外 worktree，从 R1 重新计数，旧产物只读引用。未受影响产物可不重做，但必须在新 manifest 中引用并重新核验适用性。
- 禁止静默把旧线程计数清零或重挂到新 team-id；旧活动线程全部关闭/标 superseded，不再回复。
- TL 在已批准基线内可决定实现优先级、资源分配和答疑，但不得改变需求/范围/验收标准、不得豁免 Blocker/Major、不得代替人验收；任何 Git 历史改写/强推均禁止。
