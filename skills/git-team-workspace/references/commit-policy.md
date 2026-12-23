# 提交消息规范（Conventional Commits + Team-ID）

采用 **Conventional Commits 1.0.0**，并叠加团队追溯 trailer。适用于 team 分支上的所有提交、合并到 `main` 的 merge commit、annotated tag 消息及终止/返工快照。若仓库已有更严格的规范，保留其要求并额外满足本规则。

## 1. 基本格式

```text
<type>(<scope>): <description>

[optional body]

[optional footer(s)]
```

- `type`、`scope` 用英文小写；`scope` 可选但团队提交**必须写**（除非仓库明确无合适 scope）。
- `description` 紧跟冒号后的空格，祈使语气，说明“做了什么”；英文优先，一行 ≤72 字符；中文则 ≤50 汉字。**结尾不加句号**，不写“update/fix bug/changes/misc”这类无信息描述。
- 正文与 footer 之间空一行；正文解释“为什么/影响/与旧行为对比”，每行建议 ≤72 字符；可中英，英文优先。
- Footer token 使用 `Token: value`；token 中空格用 `-` 代替；破坏性变更统一写 `BREAKING CHANGE: <说明>`。
- 破坏性变更：type/scope 后加 `!`（如 `feat(api)!: ...`），并在 footer 写 `BREAKING CHANGE: <说明>`。
- 不得把多个无关逻辑塞进一个提交；可按 type/scope 拆分就用多个提交；确实需要混合快照时按第 3 节 checkpoint 规则。

## 2. 必填 Team-ID 与追溯 trailer

每个**团队产生的提交**（含 checkpoint、gate、fix、revert、merge、terminal snapshot）必须在 footer 带：

```text
Team-ID: <team-id>
```

推荐同时带（适用时）：

| Trailer | 含义 |
|---|---|
| `IC-Thread: <thread-id>` | 对应任务/议题/人工线程，如 `T-DE-01`、`I-003` |
| `IC-Round: <R1|R2|R3>` | 对应轮次（仅任务线程） |
| `IC-Gate: <H0|G1|G2|H1>` | gate 快照/合并时使用；终止快照写终止时所在阶段 |
| `Refs: <ID>` | 关联需求/缺陷/评审发现/CR，如 `FR-01`、`BUG-003`、`R-02` |
| `Signed-off-by: Name <email>` | 仓库采用 DCO 时必填 |
| `Co-authored-by: Name <email>` | 协作作者，按规范写 |

- `Team-ID` 值必须是当前 `ic/<team-id>` 的 team-id（同一 cycle 固定；返工新 cycle 用新 ID）。
- 不允许用 `Team-ID` 代替 `IC-Thread`/`IC-Round`；它们是不同追踪维度。
- 提交前用 `git log -1 --format=%B` 或 `git interpret-trailers --parse` 检查 trailer 可被规范解析。

## 3. Type 与团队场景映射

| Type | 使用场景 |
|---|---|
| `feat` | 新增需求功能、架构模块、RTL 功能、可验证能力 |
| `fix` | 修复 RTL/测试/脚本缺陷、评审或 DV 发现的阻断问题 |
| `docs` | 需求基线、架构规格、接口/寄存器文档、评审/验收/流程记录等纯文档变更 |
| `test` | 新增/修正测试平台、用例、断言、覆盖率模型 |
| `refactor` | 不改外部行为与功能的结构整理 |
| `perf` | 性能/PPA/时序优化且不改变功能 |
| `build` | 构建、依赖、脚本、filelist、工具配置 |
| `ci` | CI/自动化配置 |
| `chore` | 维护性事务：round checkpoint、merge commit、repo/工具维护、非功能性配置 |
| `revert` | 回退；正文写 `This reverts commit <sha>.`，并按需 `Refs` |
| `style` | 仅格式调整（不改变逻辑） |

- 对 IC 交付提交，优先用 `feat`/`fix`/`test`/`docs`/`refactor`/`perf`；`chore` 不作为功能实现的默认 type。
- **Checkpoint 提交**（每轮收口）：`chore(ic-team): checkpoint <phase>/<round> for <team-id>`；正文列本轮范围/证据；带 `Team-ID`、`IC-Thread`、`IC-Round`。若同一 checkpoint 涉及多线程，在 body 列出各线程，trailer 取代表性线程或重复多行 `IC-Thread`/`IC-Round`。
- **Gate 快照**：
  - H0：`docs(ic-team): approve H0 requirements baseline`
  - G1：`docs(ic-team): freeze G1 architecture baseline`
  - G2：`docs(ic-team): record G2 delivery readiness`（若终版修复/回归证据本身有代码变更，先按内容 type 提交，再把最后文档快照打 `-g2`；此快照 SHA 即验收候选 `C`）
  - H1：人接受 `C` 后，仅在 `ic-team/runs/<team-id>/` 追加验收/决策记录：`docs(ic-team): record H1 final acceptance`（docs-only commit `D`，不得改代码/测试/架构/证据）；打 `-h1` tag 于 `D`。
- **Merge commit**（H1 合入 `main`）：
  ```text
  chore(merge): integrate accepted team <team-id> into main

  Merge ic/<team-id> at H1 record <h1_record_sha>.
  Accepted code candidate: <candidate_sha_C>
  Compatibility check passed against main <main_sha_M>.

  Team-ID: <team-id>
  IC-Gate: H1
  ```
  用 merge（禁止 squash/rebase）保留已验收 SHA 与逐提交追溯；merge commit 必须带 `Team-ID`。
- **终止快照**：`chore(ic-team): archive terminated team <team-id> at <phase>`，带 `Team-ID` 与 `IC-Gate: <当前阶段>`；正文写终止原因与未决项。
- **Revert**：`revert(<scope>): <what>` + `This reverts commit <sha>.` + `Team-ID` + `Refs`。

## 4. Scope 约定

- 用模块/领域，不用人名或“agent”：如 `rtl/uart`、`rtl/dma`、`dv/uart`、`arch`、`req`、`docs`、`ic-team`。
- scope 小写、简短、无空格；可用 `/` 表示子模块；同一项目保持一致，不随意造同义 scope（如同时用 `uart` 与 `uart-rtl`）。

## 5. 示例

```text
feat(dma): add descriptor prefetch state machine

Implement prefetch for up to four descriptors and abort it on
bus error. This removes the single-beat bottleneck for burst mode.

Team-ID: T-20261222-01
IC-Thread: T-DE-01
IC-Round: R2
Refs: FR-DMA-003
```

```text
fix(rtl/uart): clear rx fifo on frame error

DV found stale bytes after a frame error (BUG-004). Flush the RX FIFO
and assert the documented error status bit on the next cycle.

Team-ID: T-20261222-01
IC-Thread: T-DE-01
IC-Round: R3
Refs: BUG-004
```

```text
chore(ic-team): checkpoint phase-2/R2 for T-20261222-01

Add RTL candidate, first DV regression snapshot, and REV R2 findings.
No blocking issue is waived.

Team-ID: T-20261222-01
IC-Thread: T-DE-01
IC-Round: R2
```

```text
chore(ic-team): archive terminated team T-20261222-01-c2 at phase-2/R3

Human stopped the cycle after the compatibility conflict could not be
resolved without a new baseline. No merge to main.

Team-ID: T-20261222-01-c2
IC-Gate: G2
```

## 6. 标签（Annotated Tag）规范

- tag 名：`ic/<team-id>-h0`、`-g1`、`-g2`、`-h1`、`-terminated`；验收 tag 使用 annotated tag。
- tag 消息符合提交格式精神，至少含：标题（如 `IC <team-id> <gate> accepted`）、被验收 SHA、摘要、`Team-ID: <team-id>`、`IC-Gate: <gate>`。例：
  ```text
  IC T-20261222-01 H1 accepted

  Snapshot: 9f2c1ab
  Summary: UART DMA design and verification accepted after REV pass.

  Team-ID: T-20261222-01
  IC-Gate: H1
  ```
- 不移动/覆盖已发布的 tag；如需修正重新走变更周期并新建标签/版本。

## 7. 提交前检查清单（TL）

- [ ] 类型、scope、description 符合规范；description 有信息量且 ≤72 字符（英文）。
- [ ] body 说明了动机/影响；破坏性变更有 `!` 与 `BREAKING CHANGE`。
- [ ] footer 含 `Team-ID: <team-id>`（与分支 `ic/<team-id>` 一致）；适用的 `IC-Thread`/`IC-Round`/`IC-Gate`/`Refs` 已写。
- [ ] 只暂存任务包授权路径；无 `.ic-hub/`、worktree 路径、raw 产物、大文件、密钥。
- [ ] 已打 gate tag 的分支未做 rebase/amend/force-push；merge commit 保留原提交历史。
