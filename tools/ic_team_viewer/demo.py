"""生成演示用 Hub（真实 Git 仓库 + worktree + 运行记录），便于体验 IC Team Viewer。"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional


def _git(repo: Path, *args: str, input_text: Optional[str] = None, check: bool = True) -> str:
    p = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed in {repo}: {p.stderr.strip()}")
    return p.stdout.strip()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _commit_all(wt: Path, message: str) -> str:
    _git(wt, "add", "-A")
    _git(wt, "commit", "-m", message)
    return _git(wt, "rev-parse", "HEAD")


def _tag(wt: Path, name: str, message: str, sha: Optional[str] = None) -> None:
    args = ["tag", "-a", name, "-m", message]
    if sha:
        args.append(sha)
    _git(wt, *args)


def _add_worktree(main_repo: Path, worktree_root: Path, team_id: str, base_sha: str) -> Path:
    wt = worktree_root / team_id
    _git(main_repo, "worktree", "add", "-b", f"ic/{team_id}", str(wt), base_sha)
    return wt


def _remove_worktree(main_repo: Path, wt: Path) -> None:
    _git(main_repo, "worktree", "remove", str(wt))


# ---------------------------------------------------------------------------
# Markdown 内容生成
# ---------------------------------------------------------------------------

def _manifest(team_id: str, req_id: str, title: str, base_sha: str, dep_sha: str,
              status: str, owned: str, snapshots: list[tuple]) -> str:
    snap_rows = "\n".join(
        f"| {a} | {b} | {c} | {d} | {e} | {f} |" for a, b, c, d, e, f in snapshots
    )
    return f"""# Run Manifest — {team_id}

| 字段 | 内容 |
|---|---|
| Team ID / Cycle | `{team_id}` |
| Requirement ID / 标题 | `{req_id}` / {title} |
| 主仓库 / 主干分支 | `main-repo` / `main` |
| Team 分支 | `ic/{team_id}` |
| Base SHA | `{base_sha}` |
| Worktree 解析 | `.ic-hub/registry.json` → `teams.{team_id}.worktree`（不入库） |
| Owned Paths | {owned} |
| 状态 | `{status}` |

## 1. 本地私有依赖锁定（只读外部依赖）

| 依赖名 | Commit SHA | 工作区是否 dirty | Diff 指纹（dirty 时） | 引入轮次/变更记录 |
|---|---|---|---|---|
| `local-ip-fifo` | `{dep_sha}` | 否 | - | Cycle 开始锁定，本 cycle 不变 |

## 2. 基线、轮次与快照

| 阶段 / 门禁 | 基线版本 / 候选 | 快照 commit SHA | Tag | 批准/结论 | 记录位置 |
|---|---|---|---|---|---|
{snap_rows}

- `C` 是 H1 验收的交付候选；`D` 是 H1 后仅改验收/决策记录的 docs-only commit；`merge_sha` 是 `main` 上含 `Team-ID` 的 merge commit；`M` 仅指 G2 兼容检查时的 `main` SHA。
- 轮次台账中每轮记录对应 checkpoint SHA；若未 commit 则必须说明原因（无变更）。

## 3. 路径归属与返工/终止状态

- `owned_paths` 变更记录：无
- `superseded_by`：无
- 终止摘要（如有）：无
- Worktree 清理：见 registry
"""


def _round_ledger(team_id: str, threads: list[tuple], details: list[tuple],
                  escalations: Optional[list[tuple]] = None) -> str:
    thread_rows = "\n".join(
        f"| `{a}` | {b} | {c} | {d} | {e} | {f} |" for a, b, c, d, e, f in threads
    )
    detail_rows = "\n".join(
        f"| {a} | `{b}` | {c} | {d} | {e} | {f} | {g} | {h} | {i} | {j} | {k} |"
        for a, b, c, d, e, f, g, h, i, j, k in details
    )
    if escalations:
        esc_rows = "\n".join(
            f"| `{a}` | {b} | {c} | {d} | {e} | {f} |" for a, b, c, d, e, f in escalations
        )
    else:
        esc_rows = "| — | — | — | — | — | — |"
    return f"""# 轮次台账 — `{team_id}`

> TL 每轮实时登记，禁止事后合并或补记。每个线程最多 3 轮；转述不重置；R3 后不得开启 R4，只能 gate 处置、升级、终止或经人批准的变更开新任务周期。每轮收口后 TL 做 checkpoint commit（Conventional Commits + `Team-ID`），在下表记快照 SHA。

## 线程状态总表

| Thread ID | 类型（任务/议题/人工门禁） | 对象或议题 | 已用轮次 / 上限 | 状态（active/waiting/closed/escalated/terminated/superseded） | 下一步 / 负责人 |
|---|---|---|---|---|---|
{thread_rows}

> `waiting` 指已收到本轮回复、TL 暂缓合并回复以等待其他线程；不新增轮次。终止/返工时所有活动线程标 `terminated`/`superseded`。

## 每轮明细

| # | Thread ID | 轮次 | 发起方 | 回复方 | 类型（计划/提问/提交/修订/阻塞/转述/人工决策/终局处置/终止） | 摘要（结果/问题/决定） | 产物/证据路径@版本 | 本轮处置/下一轮指令 | 快照 SHA / Tag | 是否计轮 |
|---|---|---|---|---|---|---|---|---|---|---|
{detail_rows}

> “终局处置/终止”行只在 R3 后或终止时登记，`是否计轮=否`，内容不得包含新的工作要求。

## 到期与升级记录

| Thread ID | 轮次 | 到期原因（第3轮未收敛/阻塞/越界/基线冲突） | TL 处置（授权内/升级人/CR） | 关联 `G-CR-*` 或决策编号 | 结果 |
|---|---|---|---|---|---|
{esc_rows}

## 统计（便于 TL 自查）

- 当前阶段：`{team_id}`
- 活动线程数：见上表
- 已达到 R3 的线程：见上表
- 待人工决策的 `G-*` 线程：见上表
- 任何轮次 >3、R3 后再发任务指令、或未登记的实质沟通均为流程违规，TL 必须停止并纠正。
"""


def _decision_log(team_id: str, gates: list[tuple], crs: Optional[list[tuple]] = None,
                  tl_rows: Optional[list[tuple]] = None,
                  term_rows: Optional[list[tuple]] = None) -> str:
    gate_rows = "\n".join(
        f"| {a} | {b} | {c} | {d} | {e} | {f} | {g} | {h} | {i} |" for a, b, c, d, e, f, g, h, i in gates
    )
    if crs:
        cr_rows = "\n".join(
            f"| {a} | {b} | {c} | {d} | {e} | {f} | {g} | {h} | {i} | {j} |" for a, b, c, d, e, f, g, h, i, j in crs
        )
    else:
        cr_rows = "| — | — | — | — | — | — | — | — | — | — |"
    if tl_rows:
        tl_table = "\n".join(
            f"| {a} | {b} | {c} | {d} | {e} | {f} | {g} |" for a, b, c, d, e, f, g in tl_rows
        )
    else:
        tl_table = "| — | — | — | — | — | — | — |"
    if term_rows:
        term_table = "\n".join(
            f"| {a} | {b} | {c} | {d} | {e} | {f} | {g} |" for a, b, c, d, e, f, g in term_rows
        )
    else:
        term_table = "| — | — | — | — | — | — | — |"
    return f"""# 决策台账 — `{team_id}`

记录所有 gate 结论、人工决策、TL 授权内决定、变更请求（CR）、终止与返工。没有登记的决定不得作为下游执行依据。

## 1. Gate 与人工签字

| Gate | 日期/轮次 | 决策人 | 依据（产物/版本/REV verdict） | 决定（approved / conditional / rejected / deferred） | 条件/残余风险 | 快照 SHA | Tag | 记录位置 |
|---|---|---|---|---|---|---|---|---|
{gate_rows}

> 只有 TL 可以登记人工决定；必须来自人的明确消息，不得推定或代签。H1 人接受的是候选 `C` 的交付内容；`D` 仅追加验收/决策记录，不得改代码/测试/架构/证据。

## 2. 人工决策与变更请求（CR）

| 编号 | 关联线程 | 触发/背景 | 影响的需求/架构/任务 | 选项与 TL 建议 | 人的决定 | 新基线版本 | 旧 cycle 状态 | 新 team-id / 分支 | 状态 |
|---|---|---|---|---|---|---|---|---|---|
{cr_rows}

## 3. TL 授权内决定

| 编号 | 日期/轮次 | 事项 | 依据（基线条款） | 决定 | 影响范围 | 是否需追认 |
|---|---|---|---|---|---|---|
{tl_table}

## 4. 终止、Superseded 与登记

| 类型 | 触发原因 | 当前阶段/Gate | 决定人/批准 | 处置 | 快照 SHA/Tag 或清理 | 终止/返工记录位置 |
|---|---|---|---|---|---|---|
{term_table}

## 5. Gate / 线程结论摘要

- H0：见上表
- G1：见上表
- G2：见上表
- H1：见上表
- 带条件接受项汇总：见验收包
- 本地私有依赖变更/豁免：无
"""


def _acceptance(team_id: str, candidate: str, conditions: list[tuple], questions: list[str],
                h1_rows: list[tuple], suggestion: str) -> str:
    cond_rows = "\n".join(
        f"| {a} | {b} | {c} | {d} | {e} | {f} |" for a, b, c, d, e, f in conditions
    ) or "| — | — | — | — | — | — |"
    q_lines = "\n".join(f"{i + 1}. {q}" for i, q in enumerate(questions)) or "1. 无"
    h1_table = "\n".join(
        f"| {a} | {b} | {c} | {d} |" for a, b, c, d in h1_rows
    ) or "| — | — | — | — |"
    return f"""# 最终验收包 — `{team_id}` / `G-H1`

| 字段 | 内容 |
|---|---|
| 提交人 / 日期 | TL / 2026-12-22 |
| Team ID / 分支 | `{team_id}` / `ic/{team_id}` |
| 主仓库 / Base SHA | `main-repo` / 见 run-manifest |
| 需求基线 | `REQ-v1.0`（含 CR 变更记录） |
| 架构基线 | `ARCH-v1.0` |
| 交付就绪 Gate | G2 通过（TL + REV）；候选 `C = {candidate}`；tag `ic/{team_id}-g2` |
| G2 试合并兼容检查 | `compatible=true`；检查时 `main_sha = M`；检查记录位置 `logs/decision-log.md` |
| 本地私有依赖锁定 | `local-ip-fifo` + commit SHA/脏指纹（与 `run-manifest.md` 一致） |
| 关联人工线程 | `G-H1`（已用 1/3 轮） |

## 1. TL 摘要与验收建议

- 项目交付了什么：按冻结架构完成 RTL、验证环境与回归证据，REV 终审通过。
- TL 建议：**{suggestion}**。
- 本次请人对**候选 `C` 的交付内容**作决定；需要人明确的事项逐条列出，不夹带未经确认的结论。
- 预估 H1 后仅追加 docs-only 验收记录 `D`，不改动 `C` 的任何交付内容；`D` 将打 `-h1` 并合入 `main`。

## 2. 基线、范围、变更与工作区

- 本次覆盖的需求范围（FR/NFR ID）；范围外：见需求基线。
- 已批准的 CR/变更：见 `logs/decision-log.md`。
- 与初始需求相比的偏差：无。
- 路径归属 `owned_paths` 重叠处理/记录：无重叠。
- 本地私有依赖是否在本 cycle 内变化：无。

## 3. 交付物索引

| 类别 | 产物 | 路径@版本（相对 team worktree） | 负责人 | 说明 |
|---|---|---|---|---|
| 需求/架构 | 需求基线、架构规格 | `requirements/requirement-baseline.md`、`architecture/architecture-spec.md` | TL/ARC | 已冻结 |
| RTL | RTL 源文件 | `rtl/` | DE | 见 design-delivery |
| 验证 | 测试平台与回归 | `dv/` | DV | 见 verification-delivery |
| 评审 | 评审报告 | `deliveries/review-report.md` | REV | PASS |

## 4. 端到端需求追踪矩阵

| 需求 ID | 验收标准 | 架构模块/接口 | RTL 实现位置 | 验证测试/结果 | REV 结论 | 状态（满足/豁免/未关闭） |
|---|---|---|---|---|---|---|
| FR-01 | 功能正确 | M-01 / IF-01 | `rtl/` | 回归通过 | PASS | 满足 |

## 5. 验证、评审、兼容性与证据结论

- DV 最终报告：回归通过，覆盖率达标，无未关闭 Blocker/Major。
- REV 终审 verdict：`PASS`；Blocker/Major 关闭情况：全部关闭。
- 证据可复现性检查：关键命令/日志/版本已核对；原始大产物不在 Git，索引/哈希可查。
- G2 试合并：在当前 `main`（`M`）上对 `C` 无冲突。
- 已知残余风险：见第 6 节。

## 6. 未关闭问题、条件与风险

| 编号 | 描述 | 级别/影响 | 为何不阻断或为何未关闭 | 负责人 / 期限 / 所需证据 | 需人决定的事项 |
|---|---|---|---|---|---|
{cond_rows}

## 7. 供人确认的问题

{q_lines}

## 8. H1 人工验收与合并记录

| 轮次 | 人决定（针对 `C`） | 条件（若有） | 后续 Git/验收记录 |
|---|---|---|---|
{h1_table}

- 人接受后：H1 记录 commit `D = <h1_record_sha>`（docs-only；只改 `ic-team/runs/{team_id}/` 验收/决策记录）；tag `ic/{team_id}-h1`；`accepted_code_sha = C`。
- 合并记录：`merged_main_sha = <merge_sha>`；merge commit 含 `Team-ID`、`IC-Gate: H1`，以 `--no-ff` 将 `D` 合入 `main`；若 `main` 漂移/出现新冲突，记录重新检查或升级结果。
- 拒绝：不创建 `D`、不合并；记录原因并按 CR/新 cycle 或终止处理。

**只有在 `G-H1` 获得人对候选 `C` 的明确验收决定并由 TL 登记后，才能创建 `D` 并合并；`D` 只记录验收，不得夹带任何交付内容修改。**
"""


def _requirement(team_id: str, req_id: str, title: str, version: str = "REQ-v1.0",
                 status: str = "approved") -> str:
    return f"""# 需求基线 — {title}

| 字段 | 内容 |
|---|---|
| 版本 / 状态 | `{version}` / {status} |
| 原始需求来源 | 人的消息 / REQ-001 |
| 关联线程 | `G-H0`（已用 2/3 轮） |
| 批准日期 / 记录 | 见 `logs/decision-log.md` H0 行；H0 快照 commit / tag：见 tag `ic/{team_id}-h0` |
| Team ID / 分支 | `{team_id}` / `ic/{team_id}`（worktree 由 `.ic-hub/registry.json` 解析） |
| 变更规则 | 批准后任何更改走 `G-CR-*` 与 CR，不得直接改写本基线 |

## 1. 背景与问题

实现 {title}，满足系统数据搬运/控制需求。

## 2. 目标与成功度量

- O-01：功能正确、可综合、可验证；度量方式：回归与 lint。

## 3. 功能需求

| ID | 需求描述（可验证） | 优先级（必须/应当/可选） | 验收标准（可观察、可测） | 验证方式（测试/检查/评审） |
|---|---|---|---|---|
| FR-01 | 系统必须实现 {title} 的核心功能 | 必须 | 当输入满足协议时，输出行为符合规格 | 回归测试 |
| FR-02 | 异常与复位行为可预测 | 必须 | 复位后状态确定，错误可观测 | 定向测试 |

## 4. 非功能需求与约束

| ID | 类别（性能/时序/PPA/功耗/面积/DFT/安全/合规等） | 要求与量化目标 | 检查/测量方式 |
|---|---|---|---|
| NFR-01 | 时序 | 满足目标频率 | 综合/时序报告 |

## 5. 接口、环境与依赖

- 外部接口/协议/数据格式：见架构规格。
- 工具链、工艺/器件、EDA/验证环境假设：仿真器 + 开源 lint。
- 外部依赖及责任方：`local-ip-fifo`（只读锁定）。

## 6. 范围外（Out of scope）

- 明确不做：模拟前端、板级驱动。

## 7. 假设、开放项与确认结果

| ID | 类型（假设/待决） | 内容 | 若假设不成立的影响 | H0 确认结果（接受为假设/转为约束/待决） |
|---|---|---|---|---|
| A-01 | 假设 | 时钟频率按目标值 | 需重新评估时序 | 接受为假设 |

## 8. 验收与证据总则

- 最终交付必须逐条证明 FR/NFR 满足，或列出经人明确接受的豁免/条件。
- 证据形式：可复现的测试/回归日志、覆盖率报告、评审报告、追踪矩阵等。
- 带条件验收的条件需列出负责人、验证证据与期限。

## 9. H0 人工决策记录

| 轮次 | 人给出的决定 | 条件（若有） | 转化为基线约束/需求 ID | 记录位置 |
|---|---|---|---|---|
| R2 | approved | 无 | — | `logs/decision-log.md` |

**只有人在 `G-H0` 明确给出 approved/conditional 且 TL 已登记后，本基线才可冻结为 `approved` 并进入 Phase 1。**
"""


def _architecture(team_id: str, version: str = "ARCH-v1.0", status: str = "frozen") -> str:
    return f"""# 架构规格 — {team_id}

| 字段 | 内容 |
|---|---|
| 版本 / 状态 | `{version}` / {status} |
| 上游需求基线 | `REQ-v1.0` |
| 任务/评审线程 | `T-ARC-01`、`T-REV-01` |
| 冻结记录 | 见 `logs/decision-log.md` G1 行；冻结 commit / tag：见 tag `ic/{team_id}-g1` |
| 变更规则 | 冻结后任何接口/结构/PPA 变更须 CR 与新版本 |

## 1. 架构概述与边界

- 模块边界、数据/控制流与外部接口。

## 2. 模块划分与职责

| 模块 ID | 名称 | 职责（做什么/不做什么） | 上游 | 下游 | 对应需求 ID |
|---|---|---|---|---|---|
| M-01 | core | 核心数据通路与控制 | 总线 | 输出接口 | FR-01, FR-02 |

## 3. 接口契约

| 接口/信号 | 源→目的 | 方向 | 位宽 | 时钟域 | 协议/时序（有效、握手、延迟） | 复位值/行为 | 说明 |
|---|---|---|---|---|---|---|---|
| IF-01 | core→bus | out | 32 | clk | valid/ready | 0 | 主接口 |

## 4. 寄存器 / 地址映射（如适用）

| 偏移/地址 | 名称 | 字段 | 位宽 | 访问（RW/RO/W1C…） | 复位值 | 功能/约束 |
|---|---|---|---|---|---|---|
| 0x00 | CTRL | EN | 1 | RW | 0 | 使能 |

## 5. 时钟、复位、电源与 DFT

- 单时钟域 `clk`，异步低有效复位；DFT 扫描接口预留。

## 6. 关键流程、参数与算法

- 状态机、数据通路与错误处理见正文。

## 7. PPA / 性能预算分配

| 指标 | 需求目标 | 架构分配/预算 | 测量/检查方式 | 风险 |
|---|---|---|---|---|
| 时序/频率 | 目标频率 | 满足 | 综合报告 | 低 |
| 面积/资源 | 预算内 | 满足 | 综合报告 | 低 |
| 功耗 | 预算内 | 满足 | 评估 | 低 |
| 延迟/吞吐 | 目标值 | 满足 | 仿真 | 低 |

## 8. 验证钩子与可验证性

- 可观测点、断言/覆盖率目标与关键场景列表。

## 9. 需求追踪矩阵

| 需求 ID | 承载模块/接口 | 设计要点 | 验证钩子/测试方向 | 覆盖状态 |
|---|---|---|---|---|
| FR-01 | M-01 / IF-01 | 核心通路 | 回归 | 已覆盖 |
| FR-02 | M-01 | 复位/错误 | 定向测试 | 已覆盖 |

## 10. 假设、风险、未决项与处置

| ID | 类型（假设/风险/TBD） | 内容 | 影响模块/需求 | 负责人 | 处置/验证方式 | 状态 |
|---|---|---|---|---|---|---|
| A-01 | 假设 | 时钟频率按目标值 | M-01 | ARC | 综合确认 | 关闭 |

## 11. 评审响应与冻结记录

| REV 发现 ID | 级别 | 处置（接受修改/反驳理由/需人决定） | 修改位置@版本 | 复核状态 |
|---|---|---|---|---|
| R-01 | Minor | 接受修改 | §3 | verified |

- REV verdict：`PASS`；条件与残余风险：无。
- G1 冻结：`{version}`，TL 登记编号/日期；此后只读，除非 CR。
"""


def _design_delivery(team_id: str, base_sha: str, title: str) -> str:
    return f"""# DE 设计交付报告 — T-DE-01 / R3/3

| 字段 | 内容 |
|---|---|
| 角色 / 线程 / 轮次 | DE / `T-DE-01` / `R3/3` |
| Team ID / 主仓库分支 / Base SHA | `{team_id}` / `ic/{team_id}` / `{base_sha}` |
| 上游冻结架构 | `ARCH-v1.0`、接口契约版本 |
| 报告版本 / 状态 | v1.0 / final（R3） |
| 交付日期 / 关联需求 | 2026-12-22 / `REQ-v1.0` |

## 1. 交付物清单

| 交付物 | 路径 | 版本/校验 | 说明 |
|---|---|---|---|
| RTL 源文件/目录 | `rtl/` | v1.0 | {title} |
| filelist / 生成/构建脚本 | `rtl/filelist.f` | v1.0 | 文件列表 |
| 日志与证据 | `.ic-hub/artifacts/{team_id}/sim.log` | 哈希见索引 | 仿真日志 |
| 实现说明 | 本报告 | v1.0 | — |

## 2. 接口与架构符合性

| 接口/模块 | 架构条款/接口契约引用 | 实现位置（文件/模块/端口） | 符合性（符合/偏差） | 证据 |
|---|---|---|---|---|
| IF-01 | §3 | `rtl/` | 符合 | lint/仿真 |

## 3. 编译 / Lint 证据

- 工具与版本：Verilator 5.x
- 可复现命令：`verilator --lint-only -f rtl/filelist.f`
- 结果：通过；日志路径：`.ic-hub/artifacts/{team_id}/lint.log`
- 未关闭警告/错误：无

## 4. 冒烟 / 单元自测证据

| 测试项 | 覆盖目标 | 命令 | 结果（pass/fail） | 日志路径@版本 |
|---|---|---|---|---|
| smoke | 基本读写 | `make sim` | pass | `.ic-hub/artifacts/{team_id}/sim.log` |

## 5. 需求→模块实现追踪

| 需求 ID | 承载模块 | 实现说明/位置 | 自检结论 | 对应 DV 测试方向 |
|---|---|---|---|---|
| FR-01 | M-01 | `rtl/` | 满足 | 回归 |
| FR-02 | M-01 | `rtl/` | 满足 | 定向测试 |

## 6. DV / REV 问题处置

| 发现 ID（DV/REV） | 级别 | 问题摘要 | 处置（修复/不接受理由/待决） | 修改位置@版本 | 回归/复核证据 | 状态 |
|---|---|---|---|---|---|---|
| BUG-001 | Major | 边界条件错误 | 修复 | `rtl/` | 回归通过 | closed |

## 7. 已知限制、偏差与残余风险

- 无。

## 8. 对任务包验证标准的逐条自检

| 验证标准 ID | 标准摘要 | 自检结果（满足/不满足/待验证） | 证据位置 |
|---|---|---|---|
| AC-01 | 功能正确 | 满足 | 回归日志 |

## 9. 本轮交付声明与请求

- 本轮（R2/R3）交付状态：最终交付。
- 请 TL 裁决的事项（若有）：无。
- 声明：未修改冻结架构/接口/需求、未修改 DV 测试平台/用例、未直接联系其他角色或人、未执行任何 Git 写操作（commit/branch/switch/reset/merge/push 等）。
"""


def _verification_delivery(team_id: str, base_sha: str, title: str) -> str:
    return f"""# DV 验证交付报告 — T-DV-01 / R3/3

| 字段 | 内容 |
|---|---|
| 角色 / 线程 / 轮次 | DV / `T-DV-01` / `R3/3` |
| Team ID / 主仓库分支 / Base SHA | `{team_id}` / `ic/{team_id}` / `{base_sha}` |
| 上游基线 | `REQ-v1.0`、`ARCH-v1.0`、被验证 RTL 版本 v1.0 |
| 报告版本 / 状态 | v1.0 / final（R3） |
| 日期 | 2026-12-22 |

## 1. 验证范围、策略与签核口径

- 验证目标、层级、方法、环境边界与不在范围项。

## 2. 需求→测试追踪矩阵

| 需求 ID | 验收标准 | 测试/属性 ID | 测试类型（正常/边界/异常/复位/并发等） | 结果 | 证据路径@版本 |
|---|---|---|---|---|---|
| FR-01 | 功能正确 | TC-01 | 正常/边界 | pass | `.ic-hub/artifacts/{team_id}/sim.log` |
| FR-02 | 复位/错误 | TC-02 | 复位/异常 | pass | `.ic-hub/artifacts/{team_id}/sim.log` |

## 3. 测试平台与验证组件

| 组件 | 路径 | 作用 | 版本/状态 |
|---|---|---|---|
| 测试平台 top / 环境 | `dv/` | 顶层环境 | v1.0 |
| 激励 / 驱动 | `dv/` | 激励 | v1.0 |
| 参考模型 / scoreboard | `dv/` | 检查 | v1.0 |
| 断言 / 覆盖率模型 | `dv/` | 断言/覆盖 | v1.0 |

## 4. 回归执行结果

- 被验证 RTL 版本：v1.0
- 工具/版本：仿真器 2026.1
- 可复现命令：`make regress`
- 结果汇总：总测试数 42、pass 42、fail 0、skip 0；日志路径@版本：`.ic-hub/artifacts/{team_id}/sim.log`
- 失败用例：无

## 5. 覆盖率

| 覆盖率类别 | 目标 | 实测 | 缺口说明 | 豁免/补充计划（需批准） |
|---|---|---|---|---|
| 功能/需求覆盖 | 100% | 100% | 无 | — |
| 代码/行/分支/翻转（如适用） | ≥95% | 97% | 无 | — |
| 断言/接口/状态机覆盖（如适用） | 100% | 100% | 无 | — |

## 6. 缺陷清单

| 缺陷 ID | 级别（Blocker/Major/Minor） | 摘要 | 关联需求/接口 | 复现步骤/测试 | 首次发现轮次 | 归属 | 当前状态（open/fixed/verified/waived） | 回归证据 |
|---|---|---|---|---|---|---|---|---|
| BUG-001 | Major | 边界条件错误 | FR-01 | TC-01 | R2 | RTL | verified | 回归通过 |

## 7. 未关闭问题、风险与规格歧义

- 无。

## 8. 签核建议

- 建议：`READY FOR ACCEPTANCE`。
- 理由：追踪完整、回归通过、覆盖率达标、无未关闭缺陷。
- 条件（若有）：无。

## 9. 证据索引与自检声明

- 日志/报告/覆盖率/测试源码路径@版本汇总：见上。
- 声明：未修改 RTL、需求或架构；所有结果来自实际运行；未直接联系 DE/REV/人，未在产物中夹带跨角色指令，未执行任何 Git 写操作（commit/branch/switch/reset/merge/push 等）。
"""


def _review_report(team_id: str, task_id: str, verdict: str, round_label: str = "R3/3") -> str:
    return f"""# 评审报告 — {task_id} / {round_label}

| 字段 | 内容 |
|---|---|
| 角色 / 线程 / 轮次 | REV / `{task_id}` / `{round_label}` |
| Team ID / 主仓库分支 / 评审候选 SHA | `{team_id}` / `ic/{team_id}` / 见候选 C |
| 评审对象与版本 | 文档/源码/测试/报告 `路径@版本` |
| 评审依据 | `REQ-v1.0`、`ARCH-v1.0`、任务包、检查清单 |
| 评审阶段 | 设计-验证评审（R3 终审） |
| 最终 verdict | `{verdict}` |

## 1. 评审范围与方法

- 覆盖的文档/模块/接口/测试/证据；抽样/全量方式；未覆盖项及原因。
- 独立声明：评审基于提供的版本化产物与证据，未替其他角色实现产物。

## 2. 检查清单覆盖

| 检查项 ID | 检查内容 | 结论（pass/fail/N/A） | 依据/证据位置 | 关联发现 ID |
|---|---|---|---|---|
| C-01 | 需求追踪完整、无遗漏 | pass | 追踪矩阵 | — |
| C-02 | 接口契约完整且一致 | pass | 架构 §3 | — |
| C-03 | 架构可实现、可验证 | pass | 架构 §8 | — |
| C-04 | RTL 符合编码规范、接口/复位/CDC 风险受控 | pass | lint/仿真 | — |
| C-05 | DV 计划/用例/参考模型/断言充分 | pass | 验证报告 | — |
| C-06 | 回归结果真实可复现、缺陷关闭有证据 | pass | 回归日志 | — |
| C-07 | 覆盖率达标或缺口经批准 | pass | 覆盖率报告 | — |

## 3. 发现清单

| 发现 ID | 级别（Blocker/Major/Minor/Info） | 类别（功能/接口/时序/CDC/DFT/验证/证据/文档） | 位置/版本 | 事实与证据 | 引用（需求/接口/清单） | 要求动作 | 状态（open/fixed/verified/waived/rejected） | 复核记录 |
|---|---|---|---|---|---|---|---|---|
| R-01 | Minor | 文档 | 验证报告 §5 | 覆盖率表述可更清晰 | C-07 | 补充说明 | verified | R3 复核通过 |

## 4. 追踪性与证据抽查

- 需求→架构→实现→测试→结果 追踪抽查/全量结果：通过。
- 抽查的命令/日志/版本是否一致、是否可复现：一致。
- 发现的不一致：无。

## 5. 条件、残余风险与结论

- 结论理由（为何 PASS / PASS WITH CONDITIONS / FAIL）：交付完整、证据可复现、无 Blocker/Major。
- 带条件通过的条件清单（仅限非阻断项）：无。
- 残余风险与人需知悉的事项：无。

## 6. 本轮提交声明

- 本轮是首轮评审发现 / 复核结论 / 最终 verdict。
- 所有阻断/主要发现均已列出并带证据；无未记录的口头保留。
- 不向 DE/DV 直接下指令，不直接联系人或代替 TL 做 gate 决定；要求动作由 TL 转述；未执行任何 Git 写操作（commit/tag/merge/push 等）。
"""


def _termination_record(team_id: str, phase: str, reason: str, head_sha: str) -> str:
    return f"""# 终止记录 — `{team_id}`

> 任意阶段终止都必须填写本文件（`ic-team/runs/{team_id}/logs/termination-record.md`），并同步 `logs/decision-log.md`、`logs/round-ledger.md` 和 `run-manifest.md`。

## 1. 元数据

| 字段 | 内容 |
|---|---|
| Team ID / Cycle | `{team_id}` |
| Requirement / 当前阶段 / Gate | `REQ-I2C-SLAVE` / {phase} / G1 |
| 终止时轮次 | `T-ARC-01 R2/3`、`T-REV-01 R2/3` |
| 终止时间 | 2026-12-12 |
| 终止类别 | `human_cancel` |
| 授权/批准 | 人直接决定（G-H0 R2 消息） |

## 2. 原因与最后状态

- 终止触发与原因：{reason}
- 最后有效基线：`REQ-v1.0`；`ARCH-v0.2`（草案）。
- 终止时 team 分支 HEAD SHA：`{head_sha}`；最近 gate tag/快照：`ic/{team_id}-h0`。
- 本地私有依赖锁定：`local-ip-fifo`（见 run-manifest）。
- 未关闭线程/任务/问题：`T-ARC-01`、`T-REV-01` 已关闭。
- 尚未完成的验证/评审/证据：架构评审未完成。
- 若重启，需要人决定的事项：是否重新立项。

## 3. 处置方式

| 项目 | 选择/结果 |
|---|---|
| 处置 | `archive`（默认） |
| Terminal snapshot commit | `{head_sha}`（含 `Team-ID`、`IC-Gate`） |
| 终止 tag | `ic/{team_id}-terminated` |
| Branch | 保留（archive） |
| Worktree | 已移除（`git worktree remove` 无 `--force`） |
| Artifacts | 原始产物归档位置/哈希：`.ic-hub/artifacts/{team_id}/` |
| 锁/会话 | 已释放；角色会话已关闭；下游任务已标 cancelled |
| Registry | 状态 `terminated`；归档位置/记录编号：`.ic-hub/archive/` |
| `superseded_by` | 无 |

## 4. 人批准/知悉记录

| 轮次/消息 | 人给出的终止/归档/丢弃指示 | 条件 | 记录位置 |
|---|---|---|---|
| G-H0 R2 | 终止项目并按 archive 归档 | 无 | `logs/decision-log.md` |

## 5. 收尾核对

- [x] 不再有活动轮次/待发任务；终止通知不要求成员回复。
- [x] `decision-log`、`round-ledger`（所有活动线程 closed/terminated）、`run-manifest` 已更新并由 TL 提交（archive 时）。
- [x] 未合并 `main`、未改写历史、未 force push。
- [x] worktree 已安全移除；archive 保留分支/tag；discard 有明确批准与留痕。
- [x] 锁释放、registry 归档、原始产物索引/哈希已记录。
"""


# ---------------------------------------------------------------------------
# 生成 Hub
# ---------------------------------------------------------------------------

def default_demo_hub() -> Path:
    return Path(tempfile.gettempdir()) / "ic_team_viewer_demo_hub"


def ensure_demo_hub(base_dir: Optional[Path] = None) -> Path:
    hub = Path(base_dir) if base_dir else default_demo_hub()
    if hub.exists():
        shutil.rmtree(hub, ignore_errors=True)
    hub.mkdir(parents=True, exist_ok=True)
    main_repo = hub / "main-repo"
    worktree_root = hub / "worktrees"
    local_repos = hub / "local-repos"
    ic_hub = hub / ".ic-hub"
    for d in (main_repo, worktree_root, local_repos, ic_hub / "locks", ic_hub / "artifacts", ic_hub / "archive"):
        d.mkdir(parents=True, exist_ok=True)

    # 1. 初始化主仓库
    _git(main_repo, "init")
    _git(main_repo, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(main_repo, "config", "user.name", "IC Team Demo")
    _git(main_repo, "config", "user.email", "demo@example.com")
    _write(main_repo / "README.md", "# IC Team Demo Hub\n\n由 IC Team Viewer 生成的演示仓库。\n")
    _write(main_repo / "rtl" / "README.md", "# RTL\n")
    _write(main_repo / "dv" / "README.md", "# DV\n")
    _git(main_repo, "add", "-A")
    _git(main_repo, "commit", "-m", "chore: initialize main repository")
    initial_sha = _git(main_repo, "rev-parse", "HEAD")

    # 2. 本地私有依赖（只读）
    local_dep = local_repos / "local-ip-fifo"
    local_dep.mkdir(parents=True, exist_ok=True)
    _git(local_dep, "init")
    _git(local_dep, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(local_dep, "config", "user.name", "IC Team Demo")
    _git(local_dep, "config", "user.email", "demo@example.com")
    _write(local_dep / "fifo.sv", "module fifo #(parameter W = 32) (input logic clk, input logic rst_n);\nendmodule\n")
    _git(local_dep, "add", "-A")
    _git(local_dep, "commit", "-m", "chore: initial fifo ip")
    dep_sha = _git(local_dep, "rev-parse", "HEAD")

    teams: dict[str, dict] = {}

    def base_entry(team_id: str, req_id: str, title: str, status: str, phase: str, gate: str,
                   base_sha: str, owned: list[str], worktree: Path, created: str, updated: str) -> dict:
        return {
            "requirement_id": req_id,
            "requirement_title": title,
            "status": status,
            "phase": phase,
            "gate": gate,
            "branch": f"ic/{team_id}",
            "worktree": str(worktree),
            "base_sha": base_sha,
            "owned_paths": owned,
            "current_round": 0,
            "candidate_sha": None,
            "accepted_code_sha": None,
            "h1_record_sha": None,
            "merged_main_sha": None,
            "compatibility": {"main_sha": None, "candidate_sha": None, "compatible": None, "checked_at": None},
            "tags": [],
            "local_deps": [{"name": "local-ip-fifo", "path": str(local_dep), "commit": dep_sha, "dirty": False, "diff_fingerprint": None}],
            "threads": [],
            "superseded_by": None,
            "termination": None,
            "created_at": created,
            "updated_at": updated,
            "closed_at": None,
        }

    # ------------------------------------------------------------------
    # Team D: T-20261205-04 — GPIO Controller（已合入 main）
    # ------------------------------------------------------------------
    tid = "T-20261205-04"
    wt = _add_worktree(main_repo, worktree_root, tid, initial_sha)
    owned = "`rtl/gpio/`, `dv/gpio/`, `ic-team/runs/T-20261205-04/`"
    run = wt / "ic-team" / "runs" / tid
    _write(run / "requirements" / "requirement-baseline.md", _requirement(tid, "REQ-GPIO", "GPIO 控制器"))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "3/3", "closed", "已签收"),
        ("T-REV-01", "任务", "REV 架构评审", "3/3", "closed", "PASS"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
    ], [
        (1, "T-ARC-01", "R1", "TL", "ARC", "计划/提问", "提交架构计划", "tasks/T-ARC-01.md", "TL 答复并开 R2", "—", "是"),
        (2, "G-H0", "R2", "TL", "Human", "人工决策", "批准 REQ-v1.0", "requirements/requirement-baseline.md", "冻结基线", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", "见 tag", "`ic/T-20261205-04-h0`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-GPIO", "GPIO 控制器", initial_sha, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", "见 tag", "`ic/T-20261205-04-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", "—", "`ic/T-20261205-04-g1`", "pending", "—"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261205-04-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261205-04-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    h0_sha = _commit_all(wt, f"docs(ic-team): approve H0 requirements baseline\n\nRecord the approved GPIO requirements baseline REQ-v1.0.\n\nTeam-ID: {tid}\nIC-Gate: H0")
    _tag(wt, f"ic/{tid}-h0", f"IC {tid} H0 approved\n\nSnapshot: {h0_sha[:7]}\nSummary: GPIO requirements baseline approved.\n\nTeam-ID: {tid}\nIC-Gate: H0", h0_sha)

    _write(run / "architecture" / "architecture-spec.md", _architecture(tid))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "3/3", "closed", "已签收"),
        ("T-REV-01", "任务", "REV 架构评审", "3/3", "closed", "PASS"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
    ], [
        (1, "T-ARC-01", "R1", "TL", "ARC", "计划/提问", "提交架构计划", "tasks/T-ARC-01.md", "TL 答复并开 R2", "—", "是"),
        (2, "G-H0", "R2", "TL", "Human", "人工决策", "批准 REQ-v1.0", "requirements/requirement-baseline.md", "冻结基线", "—", "是"),
        (3, "T-ARC-01", "R3", "TL", "ARC", "提交", "提交最终架构候选", "architecture/architecture-spec.md", "G1 冻结", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", "见 tag", "`ic/T-20261205-04-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", "见 tag", "`ic/T-20261205-04-g1`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-GPIO", "GPIO 控制器", initial_sha, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261205-04-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", "见 tag", "`ic/T-20261205-04-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261205-04-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261205-04-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    g1_sha = _commit_all(wt, f"docs(ic-team): freeze G1 architecture baseline\n\nFreeze ARCH-v1.0 after REV pass.\n\nTeam-ID: {tid}\nIC-Gate: G1")
    _tag(wt, f"ic/{tid}-g1", f"IC {tid} G1 frozen\n\nSnapshot: {g1_sha[:7]}\nSummary: GPIO architecture frozen.\n\nTeam-ID: {tid}\nIC-Gate: G1", g1_sha)

    _write(wt / "rtl" / "gpio" / "gpio_ctrl.sv", "module gpio_ctrl(input logic clk, input logic rst_n);\n  // GPIO controller demo\nendmodule\n")
    _write(wt / "dv" / "gpio" / "tb_gpio_ctrl.sv", "module tb_gpio_ctrl;\n  // GPIO testbench demo\nendmodule\n")
    _write(run / "deliveries" / "design-delivery.md", _design_delivery(tid, initial_sha, "GPIO 控制器"))
    _write(run / "deliveries" / "verification-delivery.md", _verification_delivery(tid, initial_sha, "GPIO 控制器"))
    _write(run / "deliveries" / "review-report.md", _review_report(tid, "T-REV-02", "PASS"))
    _write(run / "acceptance" / "acceptance-package.md", _acceptance(tid, "见 tag", [], [], [], "接受"))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "3/3", "closed", "已签收"),
        ("T-REV-01", "任务", "REV 架构评审", "3/3", "closed", "PASS"),
        ("T-DE-01", "任务", "DE RTL 实现", "3/3", "closed", "已交付"),
        ("T-DV-01", "任务", "DV 验证", "3/3", "closed", "已交付"),
        ("T-REV-02", "任务", "REV 设计/验证评审", "3/3", "closed", "PASS"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
        ("G-H1", "人工门禁", "最终验收", "1/3", "closed", "accepted"),
    ], [
        (1, "T-DE-01", "R3", "TL", "DE", "提交", "提交最终 RTL", "deliveries/design-delivery.md", "G2 处置", "—", "是"),
        (2, "T-DV-01", "R3", "TL", "DV", "提交", "最终回归通过", "deliveries/verification-delivery.md", "G2 处置", "—", "是"),
        (3, "T-REV-02", "R3", "TL", "REV", "提交", "终审 PASS", "deliveries/review-report.md", "G2 通过", "—", "是"),
        (4, "G-H1", "R1", "TL", "Human", "人工决策", "接受候选 C", "acceptance/acceptance-package.md", "记录 H1 并合并", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261205-04-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", g1_sha[:10], "`ic/T-20261205-04-g1`", "本文件"),
        ("G2 交付就绪", "Phase 2 R3", "TL + REV", "DE/DV/REV 交付 + 试合并兼容检查", "ready", "无", "见 tag", "`ic/T-20261205-04-g2`", "本文件"),
        ("H1 最终验收", "G-H1 R1", "Human", "`acceptance-package` + candidate `C`", "accepted", "无", "见 tag", "`ic/T-20261205-04-h1`", "本文件"),
        ("H1 合并", "H1 后", "TL（人已接受 `C`）", "merge lock + `main` SHA 未漂移", "merged", "无", "见 merge commit", "无（记 SHA）", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-GPIO", "GPIO 控制器", initial_sha, dep_sha, "accepted", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261205-04-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", g1_sha[:10], "`ic/T-20261205-04-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", "见 tag", "`ic/T-20261205-04-g2`", "ready", "`logs/decision-log.md`"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "见 tag", "`ic/T-20261205-04-h1`", "accepted", "`logs/decision-log.md`"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    g2_sha = _commit_all(wt, f"docs(ic-team): record G2 delivery readiness\n\nRecord GPIO delivery readiness and candidate snapshot.\n\nTeam-ID: {tid}\nIC-Gate: G2")
    _tag(wt, f"ic/{tid}-g2", f"IC {tid} G2 ready\n\nSnapshot: {g2_sha[:7]}\nSummary: GPIO delivery ready for H1.\n\nTeam-ID: {tid}\nIC-Gate: G2", g2_sha)

    _write(run / "acceptance" / "acceptance-package.md", _acceptance(tid, g2_sha[:10], [], [], [("R1", "accepted", "无", "H1 记录 D 并合入 main")], "接受"))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261205-04-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", g1_sha[:10], "`ic/T-20261205-04-g1`", "本文件"),
        ("G2 交付就绪", "Phase 2 R3", "TL + REV", "DE/DV/REV 交付 + 试合并兼容检查", "ready", "无", g2_sha[:10], "`ic/T-20261205-04-g2`", "本文件"),
        ("H1 最终验收", "G-H1 R1", "Human", "`acceptance-package` + candidate `C`", "accepted", "无", "见 tag", "`ic/T-20261205-04-h1`", "本文件"),
        ("H1 合并", "H1 后", "TL（人已接受 `C`）", "merge lock + `main` SHA 未漂移", "merged", "无", "见 merge commit", "无（记 SHA）", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-GPIO", "GPIO 控制器", initial_sha, dep_sha, "accepted", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261205-04-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", g1_sha[:10], "`ic/T-20261205-04-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", g2_sha[:10], "`ic/T-20261205-04-g2`", "ready", "`logs/decision-log.md`"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "见 tag", "`ic/T-20261205-04-h1`", "accepted", "`logs/decision-log.md`"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    h1_sha = _commit_all(wt, f"docs(ic-team): record H1 final acceptance\n\nRecord human acceptance of candidate {g2_sha[:10]}.\n\nTeam-ID: {tid}\nIC-Gate: H1")
    _tag(wt, f"ic/{tid}-h1", f"IC {tid} H1 accepted\n\nSnapshot: {h1_sha[:7]}\nSummary: GPIO accepted after REV pass.\n\nTeam-ID: {tid}\nIC-Gate: H1", h1_sha)

    merge_msg = (
        f"chore(merge): integrate accepted team {tid} into main\n\n"
        f"Merge ic/{tid} at H1 record {h1_sha}.\n"
        f"Accepted code candidate: {g2_sha}\n"
        f"Compatibility check passed against main {initial_sha}.\n\n"
        f"Team-ID: {tid}\nIC-Gate: H1"
    )
    _git(main_repo, "merge", "--no-ff", f"ic/{tid}", "-m", merge_msg)
    merge_sha = _git(main_repo, "rev-parse", "HEAD")
    _remove_worktree(main_repo, wt)
    entry = base_entry(tid, "REQ-GPIO", "GPIO 控制器", "closed", "phase-3", "H1", initial_sha,
                       ["rtl/gpio/", "dv/gpio/", f"ic-team/runs/{tid}/"], wt,
                       "2026-12-05T09:00:00", "2026-12-09T16:30:00")
    entry.update({
        "current_round": 3,
        "candidate_sha": g2_sha,
        "accepted_code_sha": g2_sha,
        "h1_record_sha": h1_sha,
        "merged_main_sha": merge_sha,
        "compatibility": {"main_sha": initial_sha, "candidate_sha": g2_sha, "compatible": True, "checked_at": "2026-12-09T15:00:00"},
        "tags": [f"ic/{tid}-h0", f"ic/{tid}-g1", f"ic/{tid}-g2", f"ic/{tid}-h1"],
        "closed_at": "2026-12-09T16:30:00",
    })
    teams[tid] = entry

    base2 = _git(main_repo, "rev-parse", "HEAD")

    # ------------------------------------------------------------------
    # Team A: T-20261215-01 — UART DMA 控制器（等待 H1 人工验收）
    # ------------------------------------------------------------------
    tid = "T-20261215-01"
    wt = _add_worktree(main_repo, worktree_root, tid, base2)
    owned = "`rtl/uart_dma/`, `dv/uart_dma/`, `ic-team/runs/T-20261215-01/`"
    run = wt / "ic-team" / "runs" / tid
    _write(run / "requirements" / "requirement-baseline.md", _requirement(tid, "REQ-UART-DMA", "UART DMA 控制器"))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "3/3", "closed", "已签收"),
        ("T-REV-01", "任务", "REV 架构评审", "3/3", "closed", "PASS"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
    ], [
        (1, "T-ARC-01", "R1", "TL", "ARC", "计划/提问", "提交架构计划", "tasks/T-ARC-01.md", "TL 答复并开 R2", "—", "是"),
        (2, "G-H0", "R2", "TL", "Human", "人工决策", "批准 REQ-v1.0", "requirements/requirement-baseline.md", "冻结基线", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", "见 tag", "`ic/T-20261215-01-h0`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-UART-DMA", "UART DMA 控制器", base2, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", "见 tag", "`ic/T-20261215-01-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", "—", "`ic/T-20261215-01-g1`", "pending", "—"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261215-01-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261215-01-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    h0_sha = _commit_all(wt, f"docs(ic-team): approve H0 requirements baseline\n\nRecord the approved UART DMA requirements baseline REQ-v1.0.\n\nTeam-ID: {tid}\nIC-Gate: H0")
    _tag(wt, f"ic/{tid}-h0", f"IC {tid} H0 approved\n\nSnapshot: {h0_sha[:7]}\nSummary: UART DMA requirements baseline approved.\n\nTeam-ID: {tid}\nIC-Gate: H0", h0_sha)

    _write(run / "architecture" / "architecture-spec.md", _architecture(tid))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261215-01-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", "见 tag", "`ic/T-20261215-01-g1`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-UART-DMA", "UART DMA 控制器", base2, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261215-01-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", "见 tag", "`ic/T-20261215-01-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261215-01-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261215-01-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    g1_sha = _commit_all(wt, f"docs(ic-team): freeze G1 architecture baseline\n\nFreeze ARCH-v1.0 after REV pass.\n\nTeam-ID: {tid}\nIC-Gate: G1")
    _tag(wt, f"ic/{tid}-g1", f"IC {tid} G1 frozen\n\nSnapshot: {g1_sha[:7]}\nSummary: UART DMA architecture frozen.\n\nTeam-ID: {tid}\nIC-Gate: G1", g1_sha)

    _write(wt / "rtl" / "uart_dma" / "uart_dma.sv", "module uart_dma(input logic clk, input logic rst_n);\n  // UART DMA demo\nendmodule\n")
    _write(wt / "rtl" / "uart_dma" / "uart_dma_pkg.sv", "package uart_dma_pkg;\n  localparam int W = 32;\nendpackage\n")
    _write(wt / "dv" / "uart_dma" / "tb_uart_dma.sv", "module tb_uart_dma;\n  // UART DMA testbench demo\nendmodule\n")
    _write(run / "deliveries" / "design-delivery.md", _design_delivery(tid, base2, "UART DMA 控制器"))
    _write(run / "deliveries" / "verification-delivery.md", _verification_delivery(tid, base2, "UART DMA 控制器"))
    _write(run / "deliveries" / "review-report.md", _review_report(tid, "T-REV-02", "PASS"))
    _write(run / "acceptance" / "acceptance-package.md", _acceptance(tid, "见 tag", [], [], [], "带条件接受"))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "3/3", "closed", "已签收"),
        ("T-REV-01", "任务", "REV 架构评审", "3/3", "closed", "PASS"),
        ("T-DE-01", "任务", "DE RTL 实现", "3/3", "closed", "已交付"),
        ("T-DV-01", "任务", "DV 验证", "3/3", "closed", "已交付"),
        ("T-REV-02", "任务", "REV 设计/验证评审", "3/3", "closed", "PASS"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
        ("G-H1", "人工门禁", "最终验收", "1/3", "active", "等待人的决定"),
    ], [
        (1, "T-DE-01", "R3", "TL", "DE", "提交", "提交最终 RTL", "deliveries/design-delivery.md", "G2 处置", "—", "是"),
        (2, "T-DV-01", "R3", "TL", "DV", "提交", "最终回归通过", "deliveries/verification-delivery.md", "G2 处置", "—", "是"),
        (3, "T-REV-02", "R3", "TL", "REV", "提交", "终审 PASS", "deliveries/review-report.md", "G2 通过", "—", "是"),
        (4, "G-H1", "R1", "TL", "Human", "人工决策", "等待人对候选 C 的决定", "acceptance/acceptance-package.md", "等待回复", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261215-01-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", g1_sha[:10], "`ic/T-20261215-01-g1`", "本文件"),
        ("G2 交付就绪", "Phase 2 R3", "TL + REV", "DE/DV/REV 交付 + 试合并兼容检查", "ready", "无", "见 tag", "`ic/T-20261215-01-g2`", "本文件"),
        ("H1 最终验收", "G-H1 R1", "Human", "`acceptance-package` + candidate `C`", "deferred", "等待人确认残余风险", "—", "—", "本文件"),
        ("H1 合并", "H1 后", "TL（人已接受 `C`）", "merge lock + `main` SHA 未漂移", "pending", "—", "—", "—", "本文件"),
    ]))
    _write(run / "acceptance" / "acceptance-package.md", _acceptance(tid, "见 tag", [
        ("C-01", "覆盖率报告中分支覆盖 97%，未达 98% 内部目标", "Minor", "已由 REV 确认非阻断，DV 补充说明", "DV / 2026-12-30 / 补充覆盖率报告", "是否接受该残余风险"),
        ("C-02", "UART 错误注入用例仅覆盖 3 种错误类型", "Minor", "关键错误类型已覆盖，其余列入后续版本", "DE / 下一版本 / 错误注入回归", "是否接受后续版本补充"),
    ], [
        "是否接受候选 C 的上述范围与基线偏差？",
        "是否接受列出的残余风险/带条件项？",
    ], [], "带条件接受"))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-UART-DMA", "UART DMA 控制器", base2, dep_sha, "waiting_human", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261215-01-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", g1_sha[:10], "`ic/T-20261215-01-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", "见 tag", "`ic/T-20261215-01-g2`", "ready", "`logs/decision-log.md`"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261215-01-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    g2_sha = _commit_all(wt, f"docs(ic-team): record G2 delivery readiness\n\nRecord UART DMA delivery readiness and candidate snapshot.\n\nTeam-ID: {tid}\nIC-Gate: G2")
    _tag(wt, f"ic/{tid}-g2", f"IC {tid} G2 ready\n\nSnapshot: {g2_sha[:7]}\nSummary: UART DMA delivery ready for H1.\n\nTeam-ID: {tid}\nIC-Gate: G2", g2_sha)
    _write(run / "acceptance" / "acceptance-package.md", _acceptance(tid, g2_sha[:10], [
        ("C-01", "覆盖率报告中分支覆盖 97%，未达 98% 内部目标", "Minor", "已由 REV 确认非阻断，DV 补充说明", "DV / 2026-12-30 / 补充覆盖率报告", "是否接受该残余风险"),
        ("C-02", "UART 错误注入用例仅覆盖 3 种错误类型", "Minor", "关键错误类型已覆盖，其余列入后续版本", "DE / 下一版本 / 错误注入回归", "是否接受后续版本补充"),
    ], [
        "是否接受候选 C 的上述范围与基线偏差？",
        "是否接受列出的残余风险/带条件项？",
    ], [], "带条件接受"))
    # 把验收包更新并入 G2 快照之后的 docs 提交会改变 HEAD；为保持 candidate=C，这里用 amend 仅用于演示数据
    _git(wt, "add", "-A")
    _git(wt, "commit", "--amend", "--no-edit")
    g2_sha = _git(wt, "rev-parse", "HEAD")
    _git(wt, "tag", "-f", "-a", f"ic/{tid}-g2", "-m", f"IC {tid} G2 ready\n\nSnapshot: {g2_sha[:7]}\nSummary: UART DMA delivery ready for H1.\n\nTeam-ID: {tid}\nIC-Gate: G2", g2_sha)
    _write(hub / ".ic-hub" / "artifacts" / tid / "sim.log", "UART DMA regression: 42 tests, 42 passed, 0 failed\n")
    entry = base_entry(tid, "REQ-UART-DMA", "UART DMA 控制器", "waiting_human", "phase-3", "H1", base2,
                       ["rtl/uart_dma/", "dv/uart_dma/", f"ic-team/runs/{tid}/"], wt,
                       "2026-12-15T09:00:00", "2026-12-22T10:30:00")
    entry.update({
        "current_round": 3,
        "candidate_sha": g2_sha,
        "compatibility": {"main_sha": base2, "candidate_sha": g2_sha, "compatible": True, "checked_at": "2026-12-22T10:00:00"},
        "tags": [f"ic/{tid}-h0", f"ic/{tid}-g1", f"ic/{tid}-g2"],
    })
    teams[tid] = entry

    # ------------------------------------------------------------------
    # Team B: T-20261216-02 — SPI Master（Phase 2 R2 进行中）
    # ------------------------------------------------------------------
    tid = "T-20261216-02"
    wt = _add_worktree(main_repo, worktree_root, tid, base2)
    owned = "`rtl/spi/`, `dv/spi/`, `ic-team/runs/T-20261216-02/`"
    run = wt / "ic-team" / "runs" / tid
    _write(run / "requirements" / "requirement-baseline.md", _requirement(tid, "REQ-SPI-MASTER", "SPI Master"))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "3/3", "closed", "已签收"),
        ("T-REV-01", "任务", "REV 架构评审", "3/3", "closed", "PASS"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
    ], [
        (1, "T-ARC-01", "R1", "TL", "ARC", "计划/提问", "提交架构计划", "tasks/T-ARC-01.md", "TL 答复并开 R2", "—", "是"),
        (2, "G-H0", "R2", "TL", "Human", "人工决策", "批准 REQ-v1.0", "requirements/requirement-baseline.md", "冻结基线", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", "见 tag", "`ic/T-20261216-02-h0`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-SPI-MASTER", "SPI Master", base2, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", "见 tag", "`ic/T-20261216-02-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", "—", "`ic/T-20261216-02-g1`", "pending", "—"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261216-02-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261216-02-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    h0_sha = _commit_all(wt, f"docs(ic-team): approve H0 requirements baseline\n\nRecord the approved SPI Master requirements baseline REQ-v1.0.\n\nTeam-ID: {tid}\nIC-Gate: H0")
    _tag(wt, f"ic/{tid}-h0", f"IC {tid} H0 approved\n\nSnapshot: {h0_sha[:7]}\nSummary: SPI Master requirements baseline approved.\n\nTeam-ID: {tid}\nIC-Gate: H0", h0_sha)

    _write(run / "architecture" / "architecture-spec.md", _architecture(tid))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261216-02-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", "见 tag", "`ic/T-20261216-02-g1`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-SPI-MASTER", "SPI Master", base2, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261216-02-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", "见 tag", "`ic/T-20261216-02-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261216-02-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261216-02-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    g1_sha = _commit_all(wt, f"docs(ic-team): freeze G1 architecture baseline\n\nFreeze ARCH-v1.0 after REV pass.\n\nTeam-ID: {tid}\nIC-Gate: G1")
    _tag(wt, f"ic/{tid}-g1", f"IC {tid} G1 frozen\n\nSnapshot: {g1_sha[:7]}\nSummary: SPI Master architecture frozen.\n\nTeam-ID: {tid}\nIC-Gate: G1", g1_sha)

    _write(wt / "rtl" / "spi" / "spi_master.sv", "module spi_master(input logic clk, input logic rst_n);\n  // SPI master R2 candidate\nendmodule\n")
    _write(wt / "dv" / "spi" / "tb_spi_master.sv", "module tb_spi_master;\n  // SPI master testbench R2\nendmodule\n")
    _write(run / "deliveries" / "design-delivery.md", _design_delivery(tid, base2, "SPI Master"))
    _write(run / "deliveries" / "verification-delivery.md", _verification_delivery(tid, base2, "SPI Master"))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "3/3", "closed", "已签收"),
        ("T-REV-01", "任务", "REV 架构评审", "3/3", "closed", "PASS"),
        ("T-DE-01", "任务", "DE RTL 实现", "2/3", "active", "R2 候选已提交，等待 R3 指令"),
        ("T-DV-01", "任务", "DV 验证", "2/3", "active", "R2 首次回归进行中"),
        ("T-REV-02", "任务", "REV 设计/验证评审", "2/3", "active", "R2 审计进行中"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
    ], [
        (1, "T-DE-01", "R1", "TL", "DE", "计划/提问", "提交实现计划", "tasks/T-DE-01.md", "TL 答复并开 R2", "—", "是"),
        (2, "T-DV-01", "R1", "TL", "DV", "计划/提问", "提交验证计划", "tasks/T-DV-01.md", "TL 答复并开 R2", "—", "是"),
        (3, "T-DE-01", "R2", "TL", "DE", "提交", "提交 RTL 候选", "deliveries/design-delivery.md", "等待 DV/REV 同步", "—", "是"),
        (4, "T-DV-01", "R2", "TL", "DV", "提交", "首次回归进行中", "deliveries/verification-delivery.md", "等待 DE 候选", "—", "是"),
        (5, "T-REV-02", "R2", "TL", "REV", "提交", "审计进行中", "deliveries/review-report.md", "等待同步", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261216-02-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", g1_sha[:10], "`ic/T-20261216-02-g1`", "本文件"),
        ("G2 交付就绪", "Phase 2 R2", "TL + REV", "DE/DV/REV 交付", "pending", "R2 进行中", "—", "—", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-SPI-MASTER", "SPI Master", base2, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261216-02-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", g1_sha[:10], "`ic/T-20261216-02-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261216-02-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261216-02-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    _commit_all(wt, f"chore(ic-team): checkpoint phase-2/R2 for {tid}\n\nAdd RTL candidate, DV first regression snapshot, and REV R2 findings.\nNo blocking issue is waived.\n\nTeam-ID: {tid}\nIC-Thread: T-DE-01\nIC-Round: R2")
    _write(hub / ".ic-hub" / "artifacts" / tid / "sim.log", "SPI Master R2 regression: 18 tests, 16 passed, 2 failed (in progress)\n")
    entry = base_entry(tid, "REQ-SPI-MASTER", "SPI Master", "active", "phase-2", "G2", base2,
                       ["rtl/spi/", "dv/spi/", f"ic-team/runs/{tid}/"], wt,
                       "2026-12-16T09:00:00", "2026-12-22T09:15:00")
    entry.update({
        "current_round": 2,
        "tags": [f"ic/{tid}-h0", f"ic/{tid}-g1"],
    })
    teams[tid] = entry

    # ------------------------------------------------------------------
    # Team C: T-20261210-03 — I2C Slave（已终止 archive，worktree 已清理）
    # ------------------------------------------------------------------
    tid = "T-20261210-03"
    wt = _add_worktree(main_repo, worktree_root, tid, base2)
    owned = "`rtl/i2c/`, `dv/i2c/`, `ic-team/runs/T-20261210-03/`"
    run = wt / "ic-team" / "runs" / tid
    _write(run / "requirements" / "requirement-baseline.md", _requirement(tid, "REQ-I2C-SLAVE", "I2C Slave"))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "2/3", "terminated", "项目终止"),
        ("T-REV-01", "任务", "REV 架构评审", "2/3", "terminated", "项目终止"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
    ], [
        (1, "T-ARC-01", "R1", "TL", "ARC", "计划/提问", "提交架构计划", "tasks/T-ARC-01.md", "TL 答复并开 R2", "—", "是"),
        (2, "G-H0", "R2", "TL", "Human", "人工决策", "批准 REQ-v1.0", "requirements/requirement-baseline.md", "冻结基线", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", "见 tag", "`ic/T-20261210-03-h0`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-I2C-SLAVE", "I2C Slave", base2, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", "见 tag", "`ic/T-20261210-03-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v0.2`", "—", "—", "pending", "—"),
        ("Phase 2 / G2", "candidate `C`", "—", "—", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "—", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    h0_sha = _commit_all(wt, f"docs(ic-team): approve H0 requirements baseline\n\nRecord the approved I2C Slave requirements baseline REQ-v1.0.\n\nTeam-ID: {tid}\nIC-Gate: H0")
    _tag(wt, f"ic/{tid}-h0", f"IC {tid} H0 approved\n\nSnapshot: {h0_sha[:7]}\nSummary: I2C Slave requirements baseline approved.\n\nTeam-ID: {tid}\nIC-Gate: H0", h0_sha)
    _write(run / "architecture" / "architecture-spec.md", _architecture(tid, "ARCH-v0.2", "draft"))
    _write(run / "logs" / "termination-record.md", _termination_record(tid, "phase-1", "需求方取消项目，经人确认按 archive 归档。", "见 tag"))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261210-03-h0`", "本文件"),
    ], term_rows=[
        ("终止（archive）", "需求方取消项目", "Phase 1 / G1", "Human", "archive", "见 tag", "`logs/termination-record.md`"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-I2C-SLAVE", "I2C Slave", base2, dep_sha, "terminated", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261210-03-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v0.2`", "—", "—", "terminated", "`logs/termination-record.md`"),
        ("Phase 2 / G2", "candidate `C`", "—", "—", "—", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "—", "—", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "—", "—"),
        ("终止（如有）", "终止时 HEAD", "见 tag", "`ic/T-20261210-03-terminated`", "archive", "`logs/termination-record.md`"),
    ]))
    term_sha = _commit_all(wt, f"chore(ic-team): archive terminated team {tid} at phase-1/R2\n\nHuman stopped the project after requirements were approved.\nNo merge to main.\n\nTeam-ID: {tid}\nIC-Gate: G1")
    _tag(wt, f"ic/{tid}-terminated", f"IC {tid} terminated\n\nSnapshot: {term_sha[:7]}\nSummary: I2C Slave archived at phase-1/R2.\n\nTeam-ID: {tid}\nIC-Gate: G1", term_sha)
    _remove_worktree(main_repo, wt)
    entry = base_entry(tid, "REQ-I2C-SLAVE", "I2C Slave", "terminated", "phase-1", "G1", base2,
                       ["rtl/i2c/", "dv/i2c/", f"ic-team/runs/{tid}/"], wt,
                       "2026-12-10T09:00:00", "2026-12-12T11:00:00")
    entry.update({
        "current_round": 2,
        "tags": [f"ic/{tid}-h0", f"ic/{tid}-terminated"],
        "termination": {"disposition": "archive", "reason": "需求方取消项目，经人确认按 archive 归档。", "decided_by": "Human", "at": "2026-12-12T11:00:00"},
        "closed_at": "2026-12-12T11:00:00",
    })
    teams[tid] = entry

    # ------------------------------------------------------------------
    # Team E: T-20261218-05 — Timer/PWM（H1 拒绝，已被取代）
    # ------------------------------------------------------------------
    tid = "T-20261218-05"
    wt = _add_worktree(main_repo, worktree_root, tid, base2)
    owned = "`rtl/timer/`, `dv/timer/`, `ic-team/runs/T-20261218-05/`"
    run = wt / "ic-team" / "runs" / tid
    _write(run / "requirements" / "requirement-baseline.md", _requirement(tid, "REQ-TIMER-PWM", "Timer/PWM"))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "3/3", "closed", "已签收"),
        ("T-REV-01", "任务", "REV 架构评审", "3/3", "closed", "PASS"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
    ], [
        (1, "T-ARC-01", "R1", "TL", "ARC", "计划/提问", "提交架构计划", "tasks/T-ARC-01.md", "TL 答复并开 R2", "—", "是"),
        (2, "G-H0", "R2", "TL", "Human", "人工决策", "批准 REQ-v1.0", "requirements/requirement-baseline.md", "冻结基线", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", "见 tag", "`ic/T-20261218-05-h0`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-TIMER-PWM", "Timer/PWM", base2, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", "见 tag", "`ic/T-20261218-05-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", "—", "`ic/T-20261218-05-g1`", "pending", "—"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261218-05-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261218-05-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    h0_sha = _commit_all(wt, f"docs(ic-team): approve H0 requirements baseline\n\nRecord the approved Timer/PWM requirements baseline REQ-v1.0.\n\nTeam-ID: {tid}\nIC-Gate: H0")
    _tag(wt, f"ic/{tid}-h0", f"IC {tid} H0 approved\n\nSnapshot: {h0_sha[:7]}\nSummary: Timer/PWM requirements baseline approved.\n\nTeam-ID: {tid}\nIC-Gate: H0", h0_sha)

    _write(run / "architecture" / "architecture-spec.md", _architecture(tid))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261218-05-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", "见 tag", "`ic/T-20261218-05-g1`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-TIMER-PWM", "Timer/PWM", base2, dep_sha, "active", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261218-05-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", "见 tag", "`ic/T-20261218-05-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261218-05-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261218-05-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    g1_sha = _commit_all(wt, f"docs(ic-team): freeze G1 architecture baseline\n\nFreeze ARCH-v1.0 after REV pass.\n\nTeam-ID: {tid}\nIC-Gate: G1")
    _tag(wt, f"ic/{tid}-g1", f"IC {tid} G1 frozen\n\nSnapshot: {g1_sha[:7]}\nSummary: Timer/PWM architecture frozen.\n\nTeam-ID: {tid}\nIC-Gate: G1", g1_sha)

    _write(wt / "rtl" / "timer" / "timer_pwm.sv", "module timer_pwm(input logic clk, input logic rst_n);\n  // Timer/PWM demo\nendmodule\n")
    _write(wt / "dv" / "timer" / "tb_timer_pwm.sv", "module tb_timer_pwm;\n  // Timer/PWM testbench demo\nendmodule\n")
    _write(run / "deliveries" / "design-delivery.md", _design_delivery(tid, base2, "Timer/PWM"))
    _write(run / "deliveries" / "verification-delivery.md", _verification_delivery(tid, base2, "Timer/PWM"))
    _write(run / "deliveries" / "review-report.md", _review_report(tid, "T-REV-02", "PASS"))
    _write(run / "acceptance" / "acceptance-package.md", _acceptance(tid, "见 tag", [], [], [], "接受"))
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("T-ARC-01", "任务", "ARC 架构设计", "3/3", "closed", "已签收"),
        ("T-REV-01", "任务", "REV 架构评审", "3/3", "closed", "PASS"),
        ("T-DE-01", "任务", "DE RTL 实现", "3/3", "closed", "已交付"),
        ("T-DV-01", "任务", "DV 验证", "3/3", "closed", "已交付"),
        ("T-REV-02", "任务", "REV 设计/验证评审", "3/3", "closed", "PASS"),
        ("G-H0", "人工门禁", "需求基线澄清与验收", "2/3", "closed", "approved"),
        ("G-H1", "人工门禁", "最终验收", "1/3", "closed", "rejected"),
    ], [
        (1, "T-DE-01", "R3", "TL", "DE", "提交", "提交最终 RTL", "deliveries/design-delivery.md", "G2 处置", "—", "是"),
        (2, "T-DV-01", "R3", "TL", "DV", "提交", "最终回归通过", "deliveries/verification-delivery.md", "G2 处置", "—", "是"),
        (3, "T-REV-02", "R3", "TL", "REV", "提交", "终审 PASS", "deliveries/review-report.md", "G2 通过", "—", "是"),
        (4, "G-H1", "R1", "TL", "Human", "人工决策", "拒绝候选 C，要求变更范围", "acceptance/acceptance-package.md", "CR 新 cycle", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261218-05-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", g1_sha[:10], "`ic/T-20261218-05-g1`", "本文件"),
        ("G2 交付就绪", "Phase 2 R3", "TL + REV", "DE/DV/REV 交付 + 试合并兼容检查", "ready", "无", "见 tag", "`ic/T-20261218-05-g2`", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-TIMER-PWM", "Timer/PWM", base2, dep_sha, "accepted", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261218-05-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", g1_sha[:10], "`ic/T-20261218-05-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", "见 tag", "`ic/T-20261218-05-g2`", "ready", "`logs/decision-log.md`"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261218-05-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    g2_sha = _commit_all(wt, f"docs(ic-team): record G2 delivery readiness\n\nRecord Timer/PWM delivery readiness and candidate snapshot.\n\nTeam-ID: {tid}\nIC-Gate: G2")
    _tag(wt, f"ic/{tid}-g2", f"IC {tid} G2 ready\n\nSnapshot: {g2_sha[:7]}\nSummary: Timer/PWM delivery ready for H1.\n\nTeam-ID: {tid}\nIC-Gate: G2", g2_sha)

    _write(run / "acceptance" / "acceptance-package.md", _acceptance(tid, g2_sha[:10], [], [], [("R1", "rejected", "需调整 PWM 分辨率与寄存器映射", "CR-01 → 新 cycle T-20261218-05-c2")], "不接受"))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R2", "Human", "`REQ-v1.0`", "approved", "无", h0_sha[:10], "`ic/T-20261218-05-h0`", "本文件"),
        ("G1 架构冻结", "Phase 1 R3", "TL + REV", "`ARCH-v1.0` + `REV-01`", "frozen", "无", g1_sha[:10], "`ic/T-20261218-05-g1`", "本文件"),
        ("G2 交付就绪", "Phase 2 R3", "TL + REV", "DE/DV/REV 交付 + 试合并兼容检查", "ready", "无", g2_sha[:10], "`ic/T-20261218-05-g2`", "本文件"),
        ("H1 最终验收", "G-H1 R1", "Human", "`acceptance-package` + candidate `C`", "rejected", "需调整 PWM 分辨率与寄存器映射", "—", "—", "本文件"),
    ], crs=[
        ("`G-CR-01` / `CR-01`", "G-H1 R1", "H1 拒绝：PWM 分辨率不足", "需求/架构/寄存器映射", "新 cycle 调整基线", "approved", "`REQ-v1.1` / `ARCH-v1.1`", "`superseded`", "`T-20261218-05-c2` / `ic/T-20261218-05-c2`", "closed"),
    ], term_rows=[
        ("superseded", "H1 拒绝/CR", "Phase 3 / H1", "Human", "旧 cycle 保留、开新 cycle", f"旧 HEAD `{g2_sha[:10]}`；新 `team-id`", "本文件 + `run-manifest.md`"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-TIMER-PWM", "Timer/PWM", base2, dep_sha, "superseded", owned, [
        ("Phase 0 / H0", "`REQ-v1.0`", h0_sha[:10], "`ic/T-20261218-05-h0`", "approved", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.0`", g1_sha[:10], "`ic/T-20261218-05-g1`", "frozen", "`logs/decision-log.md`"),
        ("Phase 2 / G2", "candidate `C`", g2_sha[:10], "`ic/T-20261218-05-g2`", "ready", "`logs/decision-log.md`"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "—", "rejected", "`logs/decision-log.md`"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "—", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "superseded", "`logs/decision-log.md`"),
    ]))
    _commit_all(wt, f"docs(ic-team): record H1 rejection for {tid}\n\nHuman rejected candidate {g2_sha[:10]} and approved CR-01 for a new cycle.\n\nTeam-ID: {tid}\nIC-Gate: H1")
    _remove_worktree(main_repo, wt)
    entry = base_entry(tid, "REQ-TIMER-PWM", "Timer/PWM", "superseded", "phase-3", "H1", base2,
                       ["rtl/timer/", "dv/timer/", f"ic-team/runs/{tid}/"], wt,
                       "2026-12-18T09:00:00", "2026-12-21T17:00:00")
    entry.update({
        "current_round": 3,
        "candidate_sha": g2_sha,
        "compatibility": {"main_sha": base2, "candidate_sha": g2_sha, "compatible": True, "checked_at": "2026-12-21T15:00:00"},
        "tags": [f"ic/{tid}-h0", f"ic/{tid}-g1", f"ic/{tid}-g2"],
        "superseded_by": "T-20261218-05-c2",
        "closed_at": "2026-12-21T17:00:00",
    })
    teams[tid] = entry

    # ------------------------------------------------------------------
    # Team F: T-20261218-05-c2 — Timer/PWM cycle 2（Phase 0 等待 H0）
    # ------------------------------------------------------------------
    tid = "T-20261218-05-c2"
    wt = _add_worktree(main_repo, worktree_root, tid, base2)
    owned = "`rtl/timer/`, `dv/timer/`, `ic-team/runs/T-20261218-05-c2/`"
    run = wt / "ic-team" / "runs" / tid
    _write(run / "requirements" / "intake.md", "# 需求澄清草稿 — Timer/PWM cycle 2\n\n- 目标：按 CR-01 调整 PWM 分辨率与寄存器映射。\n- 待确认：分辨率位宽、寄存器地址、兼容性要求。\n")
    _write(run / "logs" / "round-ledger.md", _round_ledger(tid, [
        ("G-H0", "人工门禁", "需求基线澄清与验收", "1/3", "active", "等待人对澄清问题的答复"),
    ], [
        (1, "G-H0", "R1", "TL", "Human", "人工决策", "提交澄清问题（分辨率/地址/兼容性）", "requirements/intake.md", "等待回复", "—", "是"),
    ]))
    _write(run / "logs" / "decision-log.md", _decision_log(tid, [
        ("H0 需求基线", "G-H0 R1", "Human", "`REQ-v1.1` 草案", "pending", "等待澄清答复", "—", "—", "本文件"),
    ]))
    _write(run / "run-manifest.md", _manifest(tid, "REQ-TIMER-PWM", "Timer/PWM（cycle 2）", base2, dep_sha, "waiting_human", owned, [
        ("Phase 0 / H0", "`REQ-v1.1` 草案", "—", "`ic/T-20261218-05-c2-h0`", "pending", "`logs/decision-log.md`"),
        ("Phase 1 / G1", "`ARCH-v1.1`", "—", "`ic/T-20261218-05-c2-g1`", "pending", "—"),
        ("Phase 2 / G2", "candidate `C`", "—", "`ic/T-20261218-05-c2-g2`", "pending", "—"),
        ("Phase 3 / H1", "accepted `C`；H1 record `D`", "—", "`ic/T-20261218-05-c2-h1`", "pending", "—"),
        ("合并", "main merge commit（`merge_sha`）", "—", "无（记录 SHA）", "pending", "—"),
        ("终止（如有）", "终止时 HEAD", "—", "—", "—", "—"),
    ]))
    _commit_all(wt, f"docs(ic-team): start phase 0 for {tid}\n\nStart cycle 2 after CR-01; submit H0 clarification questions.\n\nTeam-ID: {tid}\nIC-Thread: G-H0\nIC-Round: R1")
    entry = base_entry(tid, "REQ-TIMER-PWM", "Timer/PWM（cycle 2）", "waiting_human", "phase-0", "H0", base2,
                       ["rtl/timer/", "dv/timer/", f"ic-team/runs/{tid}/"], wt,
                       "2026-12-21T17:30:00", "2026-12-22T08:45:00")
    entry.update({"current_round": 1, "tags": []})
    teams[tid] = entry

    # 3. 写 config / registry
    config = {
        "main_repo": str(main_repo),
        "protected_branch": "main",
        "worktree_root": str(worktree_root),
        "integration_dir": str(worktree_root / "_integration"),
        "artifact_store": str(ic_hub / "artifacts"),
        "local_repos_dir": str(local_repos),
    }
    _write(ic_hub / "config.json", json.dumps(config, ensure_ascii=False, indent=2))
    registry = {
        "schema": "ic-hub.registry.v1",
        "hub": {
            "hub_root": str(hub),
            "main_repo": str(main_repo),
            "protected_branch": "main",
            "worktree_root": str(worktree_root),
            "integration_dir": str(worktree_root / "_integration"),
            "artifact_store": str(ic_hub / "artifacts"),
            "local_repos_dir": str(local_repos),
            "commit_policy": "conventional-commits-1.0.0 + Team-ID trailer",
        },
        "teams": teams,
        "locks": {"main-merge": None, "paths": {}},
    }
    _write(ic_hub / "registry.json", json.dumps(registry, ensure_ascii=False, indent=2))
    return hub
