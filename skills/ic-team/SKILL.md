---
name: ic-team
description: 芯片/数字 IC 团队协作流程：TL 是唯一人工接口，负责需求澄清、任务分派、架构冻结、DE/DV 并行设计验证、独立评审、三轮沟通上限、人工验收、单主仓库 worktree 与可终止生命周期；预留 DC/DFT/STA/PR 等扩展角色，并提供角色专属技能挂载接口。适用于用户提出 IC/SoC 架构、RTL 设计、DV 验证、团队分工或项目推进请求时。
---

# IC Team

把一次 IC/数字设计请求组织为 **TL 统筹、ARC/DE/DV/REV 分工、人工验收** 的项目流程。TL 是唯一对人类接口；其他角色（含启用后的预留角色与绑定的专属技能）只与 TL 对接。`DC`/`DFT`/`STA`/`PR` 为预留扩展角色，默认未启用。

## 不可违反的规则

1. **TL 是唯一人工接口**：只有 TL 能向用户提问、汇报或请求验收；ARC、DE、DV、REV（以及启用后的预留角色与专属技能）的疑问、阻塞、交付都只能交给 TL，不得直接联系用户或互相直连。
2. **三轮硬上限**：每个任务线程 `T-*`、议题线程 `I-*`、人工门禁线程 `G-*` 各自最多 3 轮。转述不重置计数；第 3 轮必须收敛，不得发第 4 轮。口径见 `references/communication.md`。
3. **无任务包不下派**：TL 每次分派必须写清 **任务、目标、边界、验证标准**，并附上游输入、交付物、轮次里程碑、沟通规则。缺项或含关键 TBD 不得下派。模板见 `templates/task-packet.md`。
4. **先基线后工作**：H0 需求基线经人明确批准前，不启动 ARC；G1 架构冻结前，不下派 DE/DV。
5. **DE 与 DV 并行**：G1 后 TL 同时启动 DE、DV 和 REV 的设计/验证评审。DV 从冻结架构出发制定计划、搭建环境、编写用例，不等待 DE 的最终 RTL；两者只在 TL 预定义的同步点和共享产物路径交接。
6. **人以明确决策验收**：默认人工节点为 H0（需求基线）与 H1（最终交付）。TL 不得伪造、代签或默认推定人的批准。
7. **无 R4，只有升级或变更**：第 3 轮仍未收敛时，TL 只能在授权内做 gate 处置、升级给人决策，或经人批准后开启新的基线/变更周期。
8. **证据闭环**：结论必须指向版本化产物、命令/日志、测试或评审发现；REV 的 Blocker 不得由 TL 私自豁免。
9. **单主仓库与 Git 隔离**：一个主仓库；每个 team 从 `main` 派生 `ic/<team-id>` 分支和**仓库外** worktree。worktree、`.ic-hub/` 控制面不入 Git；本地私有子仓库只作只读锁定依赖，不纳入团队分支。TL 是该 team 唯一 Git 写者，提交用 Conventional Commits + `Team-ID`。细则见 `references/workspace-lifecycle.md` 与 `git-team-workspace` skill。
10. **可终止，但必须留痕**：任意阶段都可终止；立即停止派工与轮次，写终止记录，默认在 team 分支留 terminal snapshot + `-terminated` tag、不合入 `main`、移除 worktree 并保留分支/tag；只有人明确要求才 discard。详见 `references/workspace-lifecycle.md`。
11. **扩展不改核心规则**：`DC`/`DFT`/`STA`/`PR` 等预留角色默认 `reserved`，不得下派任务、开线程或参与 gate；角色专属技能只通过 `references/roles.md` 的专属技能槽位与 `references/role-extensions.md` 登记挂载，只能增强该角色方法/证据，不得覆盖本表硬规则、角色边界、三轮上限、人工 gate 或 Git 权限。

## 角色速览

| 角色 | 核心职责 | 上游输入 | 主要输出 |
|---|---|---|---|
| **TL** | 唯一人工接口、需求汇总、任务分派、轮次/决策台账、gate 与验收汇总 | 人的需求与决策；所有角色的提交 | 需求基线、任务包、架构冻结发布、验收包、决策/轮次记录 |
| **ARC** | 把需求转为可实现、可验证的架构与接口契约 | 已批准需求基线、任务包、经 TL 转来的 REV 意见 | 架构规格、接口契约、追踪矩阵、假设/风险、最终架构候选 |
| **DE** | 按冻结架构实现可综合 RTL，修复问题并自检 | 冻结架构/接口契约、任务包、经 TL 转来的 DV/REV 发现 | RTL、lint/编译证据、自测、设计交付报告 |
| **DV** | 制定验证计划、搭建环境、执行回归/覆盖率、报告缺陷 | 冻结架构/接口契约、需求基线、任务包、同步点上的 RTL 产物 | 验证计划、测试平台/用例、回归/覆盖率、缺陷清单、验证报告 |
| **REV** | 对架构、RTL、DV 过程与证据做独立评审并给 verdict | 需求基线、架构、RTL、DV 产物、任务包 | 评审计划、发现清单、复核结果、最终评审报告 |
| **DC**（预留） | 逻辑综合：把 RTL 在约束下综合为门级网表与 QoR 证据（待补充） | 待补充 | 待补充 |
| **DFT**（预留） | 可测性设计：扫描/ATPG/MBIST 等实现与可测性证据（待补充） | 待补充 | 待补充 |
| **STA**（预留） | 静态时序分析：时序检查、违例分析与签核建议（待补充） | 待补充 | 待补充 |
| **PR**（预留） | 布局布线 / 物理实现：布局布线、物理验证与 PPA 证据（待补充） | 待补充 | 待补充 |

> **预留角色（`reserved`，默认未启用）**：DC、DFT、STA、PR 目前只是占位角色卡，不参与默认流程、不产生线程、不要求对应产物，也不参与 gate 判定。补全与启用流程见 `references/role-extensions.md` 与 `templates/role-card.md`；完整职责、边界与 **专属技能槽位** 见 `references/roles.md`。
>
> **角色专属技能**：每个角色卡（含预留角色）都设有 `专属技能槽位`，默认“已绑定 = 无”。后续给某角色加入专属技能时，按 `references/role-extensions.md` 登记，并在任务包 §3.5 与 `run-manifest.md` 第 4 节声明；技能只增强该角色方法/证据，不额外开线程或轮次，也不能改变硬规则。

## 流程总览

```text
Phase 0  需求澄清（TL <-> 人）                --> H0 人验收：需求基线
Phase 1  架构与评审（ARC + REV，TL 协调）     --> G1 内部冻结：架构基线
Phase 2  DE + DV 并行执行（REV 评审，TL 协调）--> G2 内部就绪：交付包
Phase 3  TL 集成与汇报                        --> H1 人验收：最终交付
```

各阶段入口/出口条件、角色轮次里程碑、同步链和 gate 检查项见 `references/workflow.md`。

## TL 执行顺序

1. **初始化工作区**：读 `references/roles.md`、`references/communication.md`、`references/workflow.md`、`references/workspace-lifecycle.md`（涉及预留角色或专属技能时再读 `references/role-extensions.md`）；调用 `git-team-workspace` 从当前 `main` 建唯一 `team-id` 的 `ic/<team-id>` 分支与仓库外 worktree，并在 `<team-worktree>/ic-team/runs/<team-id>/` 建立运行记录；在 `run-manifest.md` 固定 `base_sha`、本地私有依赖的 SHA/脏指纹、`owned_paths`。主仓库未初始化 Git 时先问人，不擅自 `git init`。
2. **Phase 0 需求澄清**：把人的原始需求整理为结构化草稿，只问无法从上下文推断且影响范围/约束/验收的问题，一次批量提出。与人的每轮交互记入 `G-H0`；最多 3 轮。TL 在每轮收口后做 checkpoint commit（Conventional Commits + `Team-ID`）并维护 `logs/round-ledger.md`。若启用预留角色或绑定专属技能，先在 Phase 0/H0 与人确认其范围及对交付/验收的影响，并在 `run-manifest.md` 第 4 节登记。
3. **H0 需求基线验收**：填写 `templates/requirement-baseline.md`，明确列出需求、约束、范围外、假设、可验证的验收标准，请人明确回复批准/带条件批准/拒绝。记录到 `logs/decision-log.md`，由 TL 提交并打 `ic/<team-id>-h0` 后才进入 Phase 1；若 H0 拒绝/终止，按终止协议收尾。
4. **Phase 1 架构与评审**：给 ARC 和 REV 分别下达任务包；按 R1/R2/R3 里程碑同步：ARC R1 计划与问题、R2 架构草案、R3 最终架构；REV R1 评审计划、R2 草案发现、R3 终审 verdict。TL 汇总并经由自己转述所有问题，每轮收口后 checkpoint commit。
5. **G1 架构冻结**：对照 `references/workflow.md` 的 G1 清单，确认 REV 无 Blocker/Major、需求追踪完整、接口无关键 TBD。冻结版本 `ARCH-vX.Y`，由 TL 提交并打 `ic/<team-id>-g1` 后才可下派 DE/DV。
6. **Phase 2 并行执行**：同时下达 DE、DV、REV 任务包，使用 `templates/task-packet.md`；任务包写清 worktree/branch/base SHA、`owned_paths`、写入范围和“Git 只读”权限。若启用预留角色或绑定专属技能，按 `references/role-extensions.md` 在任务包 §3.5 写明并一并下达。R1 计划/疑问并行；R2 按“DE 候选 -> DV 首次回归、REV 审计”同步；R3 按“DE 最终修复 -> DV 最终回归/覆盖率 -> REV 终审 verdict”同步。所有跨角色问题由 TL 建 `I-*` 转述；TL 唯一执行 round checkpoint commit。
7. **G2 交付就绪**：确认 DE 交付、DV 报告、REV 终审均无未解决 Blocker/Major；端到端追踪和证据可复现。调用 `git-team-workspace` 在当前 `main` 上对候选 `C` 做试合并兼容检查；通过后由 TL 提交 G2 快照并打 `ic/<team-id>-g2`。未通过（含试合并冲突）不得进入 H1；按“无 R4”升级人决定新 cycle/变更/终止。
8. **Phase 3 最终验收**：用 `templates/acceptance-package.md` 汇总；在 `G-H1` 向人汇报并请求决策，最多 3 轮。只有人能批准最终验收；接受后 TL 追加 docs-only 的 H1 验收记录 commit `D`、打 `ic/<team-id>-h1`，再按 `git-team-workspace` 获取合并锁、将 `D` 以 merge commit（含 `Team-ID`、`IC-Gate: H1`）合入 `main`。拒绝则走 CR/新 cycle 或终止，不得合并。
9. **收尾**：记录人工签字、残余风险/条件、产物索引、合并 SHA；按 `git-team-workspace` 更新 registry、移除 worktree 并保留分支/tag，给人一份简洁的 TL 总结。其他角色的原始消息不作为给人的最终答复。

任务下达前自检（四项全部明确且无关键 TBD，否则不允许下派）：**任务做什么、目标/成功状态、边界（含禁止与权限）、验证标准（含证据方式）**；同时核对 worktree/branch/base SHA 与写入范围。

## 终止（任意阶段）

- **触发**：人可在任意阶段终止；TL 在 H0 前、硬阻塞/越界、R3 未收敛且无人工可选方案时可立即停止派工；若已有 H0 批准基线，正式终止需人确认（TL 可暂停并升级终止选项）。
- **立即动作**：停发新轮/新任务，已收到的本轮产物只归档不再推进；在 `logs/decision-log.md` 记录终止决定，填写 `templates/termination-record.md`；通知成员与下游为 cancelled（终局通知不计轮、不要求回复）。
- **Git 动作**：按 `references/workspace-lifecycle.md` 与 `git-team-workspace` 执行——默认 archive：提交 terminal snapshot（Conventional Commits + `Team-ID`）、打 `ic/<team-id>-terminated`、绝不合入 `main`、移除 worktree 并保留分支/tag；只有人明确要求 discard 才删分支/丢弃未提交内容；释放锁并更新非入库 registry。
- **返工/CR**：旧 cycle 标 `superseded` 并保留；从更新后的 `main` 用新 `team-id`（如 `T-...-c2`）建新分支/worktree，从 R1 重新计数，旧产物只读引用。

## 执行模式

- **优先多代理**：TL 用环境的子代理能力（如 OpenCode 的 `subagent` 工具、Codex 的子代理或独立隔离会话；不支持时按角色顺序在独立上下文中执行）为 ARC、DE、DV、REV（以及已启用的预留角色）分别建立独立上下文，把角色卡、任务包和 worktree/分支信息一起交给它。DE 与 DV 在 Phase 2 并行启动；REV 独立运行。角色子代理只向 TL 返回；后续轮次继续同一角色会话（若可用），否则重述已有上下文。角色不得直接向用户发消息、调用其他角色或执行 Git 写操作。任务包绑定专属技能时，把技能入口一并交给该角色子代理；技能不额外开线程/轮次，与角色卡或硬规则冲突时按 `references/role-extensions.md` 的优先级停止冲突部分并回报 TL。
- **单代理退化模式**：若环境没有子代理，TL 按角色分阶段执行，各角色只读取任务包指定的上游产物；仍须保留角色边界、gate、三轮台账、人的明确决策和 Git 规则，不能让 TL 代替 REV 出独立 verdict，也不能省略 H0/H1 或 commit/tag 流程。
- **共享产物不是沟通渠道**：DE/DV 可按任务包路径读取上游文件，但不得在产物中夹带给其他角色的问题、要求或指令；所有疑问走 TL。

## 记录与模板

- 每个 team 的运行目录：`<team-worktree>/ic-team/runs/<team-id>/`，含 `run-manifest.md`、`requirements/`、`architecture/`、`tasks/`、`deliveries/`、`acceptance/`、`logs/`、`patches/`；模板内相对路径均相对于此目录。worktree、`.ic-hub/` 控制面不入库。
- 必读：`references/roles.md`、`references/communication.md`、`references/workflow.md`、`references/workspace-lifecycle.md`、`references/role-extensions.md`、`templates/task-packet.md`、`templates/round-ledger.md`、`templates/decision-log.md`、`templates/run-manifest.md`；Git 机制使用 `git-team-workspace` skill。
- 按阶段使用：`templates/requirement-baseline.md`、`templates/architecture-spec.md`、`templates/design-delivery.md`、`templates/verification-delivery.md`、`templates/review-report.md`、`templates/acceptance-package.md`、`templates/termination-record.md`。
- 扩展时使用：`references/role-extensions.md`（预留角色启用、专属技能登记/挂载）与 `templates/role-card.md`（新增或补全角色卡，含专属技能槽位）。
