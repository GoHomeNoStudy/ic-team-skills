"""总览、工作流、轮次台账、关键事项页签。"""
from __future__ import annotations

from pathlib import Path
from tkinter import ttk
import tkinter as tk

from .model import (
    SEVERITY_LABELS,
    STAGE_DEFS,
    STAGE_STATUS_LABELS,
    STATUS_COLORS,
    TeamRecord,
)
from .ui import (
    ACCENT,
    BG,
    BORDER,
    FAINT,
    MUTED,
    PANEL,
    RUN_ORIGIN_LABELS,
    SEVERITY_COLORS,
    STAGE_BADGE_COLORS,
    STAGE_VISUALS,
    SUBTEXT,
    TEXT,
    THREAD_STATUS_LABELS,
    Card,
    ScrollFrame,
    decision_colors,
    short_path,
    short_text,
    thread_status_label,
)


def _placeholder(text: str) -> bool:
    return (text or "").strip() in ("", "-", "—", "–", "无", "N/A", "n/a", "none", "None")


class PlanTabsMixin:
    # ==================================================================
    # 总览
    # ==================================================================
    def _tab_overview(self, parent, rec: TeamRecord) -> None:
        sf = ScrollFrame(parent, bg=BG)
        sf.pack(fill="both", expand=True)
        inner = sf.inner
        inner.columnconfigure(0, weight=5, uniform="ov")
        inner.columnconfigure(1, weight=4, uniform="ov")
        left = tk.Frame(inner, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(0, weight=1)
        right = tk.Frame(inner, bg=BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(0, weight=1)

        # ---------------- 当前进展 ----------------
        done = sum(1 for s in rec.stages if s.status == "done")
        total = len(rec.stages) or 1
        card = Card(left)
        card.pack(fill="x", pady=(0, 10))
        body = card.body
        self._section_head(body, "当前进展", f"{done} / {total} 步已完成").pack(fill="x")
        pb = ttk.Progressbar(body, maximum=total, value=done, style="Accent.Horizontal.TProgressbar")
        pb.pack(fill="x", pady=(10, 10))

        active = next((s for s in rec.stages if s.status in ("current", "blocked", "terminated", "superseded")), None)
        cur = tk.Frame(body, bg="#f8fafc", highlightbackground=BORDER, highlightthickness=1, bd=0)
        cur.pack(fill="x", pady=(0, 12))
        cur_inner = tk.Frame(cur, bg="#f8fafc")
        cur_inner.pack(fill="x", padx=11, pady=8)
        tk.Label(cur_inner, text="当前步骤", bg="#f8fafc", fg=FAINT, font=(self.font, 8)).pack(anchor="w")
        if active is not None:
            sfg, sbg = STAGE_BADGE_COLORS.get(active.status, ("#475569", "#e2e8f0"))
            row = tk.Frame(cur_inner, bg="#f8fafc")
            row.pack(fill="x", pady=(2, 2))
            self._badge(row, STAGE_STATUS_LABELS.get(active.status, active.status), sfg, sbg, size=8).pack(side="right", padx=(8, 0))
            tk.Label(
                row,
                text=active.label,
                bg="#f8fafc",
                fg=TEXT,
                font=(self.font, 11, "bold"),
                anchor="w",
                justify="left",
                wraplength=360,
            ).pack(side="left", fill="x", expand=True)
            tk.Label(
                cur_inner,
                text=active.detail or "—",
                bg="#f8fafc",
                fg=SUBTEXT,
                font=(self.font, 9),
                anchor="w",
                justify="left",
                wraplength=430,
            ).pack(anchor="w")
        else:
            tk.Label(
                cur_inner,
                text="全部流程步骤已完成，等待归档或后续维护。",
                bg="#f8fafc",
                fg=SUBTEXT,
                font=(self.font, 9),
                anchor="w",
            ).pack(anchor="w", pady=(3, 0))

        kv = tk.Frame(body, bg=PANEL)
        kv.pack(fill="x")
        kv.columnconfigure(1, weight=1)
        r = 0
        req_text = f"{rec.requirement_id or '—'} · {rec.requirement_title or rec.title}"
        r = self._ov_row(kv, r, "需求", req_text, wrap=450)
        rounds_text = f"最大已用 {rec.max_round_used} / 3 轮"
        if rec.threads:
            active_threads = sum(1 for t in rec.threads if (t.get("status") or "").lower() in ("active", "waiting", "escalated"))
            rounds_text += f" · 线程 {len(rec.threads)} 个（活动中 {active_threads}）"
        r = self._ov_row(kv, r, "线程轮次", rounds_text, wrap=450)
        r = self._ov_row(kv, r, "当前阶段", rec.phase_gate, wrap=450)
        origin = RUN_ORIGIN_LABELS.get(rec.run_origin, rec.run_origin)
        if rec.run_origin == "git":
            origin += f"：{rec.run_ref}"
        elif rec.run_dir is not None:
            origin += f"：{rec.run_dir}"
        r = self._ov_row(kv, r, "运行记录", origin, wrap=450)
        if rec.worktree:
            wt_exists = Path(rec.worktree).is_dir()
            wt_text = rec.worktree + ("" if wt_exists else "（目录已清理/归档）")
        else:
            wt_text = "—"
        r = self._ov_row(kv, r, "Worktree", wt_text, wrap=450)
        r = self._ov_row(kv, r, "候选 C", rec.candidate_sha or "—", mono=True, wrap=450)
        if rec.accepted_code_sha:
            r = self._ov_row(kv, r, "已接受 C", rec.accepted_code_sha, mono=True, wrap=450)
        r = self._ov_row(kv, r, "H1 记录 D", rec.h1_record_sha or "—", mono=True, wrap=450)
        r = self._ov_row(kv, r, "合并 main", rec.merged_main_sha or "—", mono=True, wrap=450)
        updated = rec.updated_at or rec.closed_at or "—"
        r = self._ov_row(kv, r, "更新时间", updated.replace("T", " "), wrap=450)

        # ---------------- 评审、验收与终止 ----------------
        card2 = Card(left)
        card2.pack(fill="x", pady=(0, 10))
        body2 = card2.body
        self._section_head(
            body2,
            "评审、验收与终止",
            "REV verdict、验收包结论、未关闭条件与终止处置",
            right_text="查看验收包 ›",
            right_command=lambda: self._select_tab("records"),
        ).pack(fill="x")
        grid = tk.Frame(body2, bg=PANEL)
        grid.pack(fill="x", pady=(8, 0))
        grid.columnconfigure(1, weight=1)
        row = 0

        tk.Label(grid, text="REV 评审", bg=PANEL, fg=MUTED, font=(self.font, 9), width=11, anchor="nw", justify="left").grid(
            row=row, column=0, sticky="nw", padx=(0, 10), pady=4
        )
        rev_box = tk.Frame(grid, bg=PANEL)
        rev_box.grid(row=row, column=1, sticky="ew", pady=4)
        if rec.review_verdicts:
            for rv in rec.review_verdicts:
                verdict = (rv.get("verdict") or "").strip() or "未记录"
                upper = verdict.upper()
                if "FAIL" in upper:
                    fg, bg = "#b91c1c", "#fee2e2"
                elif "CONDITION" in upper:
                    fg, bg = "#c2410c", "#ffedd5"
                elif "PASS" in upper:
                    fg, bg = "#15803d", "#dcfce7"
                else:
                    fg, bg = "#475569", "#e2e8f0"
                line = tk.Frame(rev_box, bg=PANEL)
                line.pack(fill="x", pady=(0, 3))
                self._badge(line, verdict, fg, bg, size=8).pack(side="left", padx=(0, 8))
                tk.Label(
                    line,
                    text=short_text(rv.get("file", ""), 40),
                    bg=PANEL,
                    fg=SUBTEXT,
                    font=(self.mono, 8),
                    anchor="w",
                    justify="left",
                ).pack(side="left", fill="x", expand=True)
        else:
            self._badge(rev_box, "尚未发现 review-report", "#64748b", "#f1f5f9", size=8, bold=False).pack(anchor="w")
        row += 1

        r = self._ov_row(grid, row, "TL 建议", rec.acceptance_suggestion or "—", wrap=430)
        row += 1

        g2_gate = self._acceptance_value(rec, "交付就绪")
        compat = self._acceptance_value(rec, "试合并")
        if g2_gate or compat:
            combined = "；".join(x for x in (g2_gate, compat) if x)
            r = self._ov_row(grid, row, "G2 / 兼容", combined, wrap=430)
            row += 1

        if rec.conditions:
            parts = []
            for c in rec.conditions[:3]:
                cid = c.get("id") or ""
                desc = c.get("desc") or ""
                parts.append(("；".join(x for x in (cid, desc) if x)))
            cond_text = f"{len(rec.conditions)} 项：" + "；".join(parts) + ("…" if len(rec.conditions) > 3 else "")
            fg = "#c2410c" if rec.status in ("waiting_human", "ready_for_integration") else TEXT
            r = self._ov_row(grid, row, "未关闭条件", cond_text, wrap=430, fg=fg)
            row += 1

        if rec.acceptance_questions:
            q_text = f"{len(rec.acceptance_questions)} 个：" + "；".join(rec.acceptance_questions[:2])
            r = self._ov_row(grid, row, "待确认问题", q_text, wrap=430)
            row += 1

        if rec.h1_decisions:
            h1_text = "；".join(
                " ".join(x for x in (d.get("round", ""), d.get("decision", "")) if x)
                + (f"（条件：{d.get('conditions')}）" if d.get("conditions") and not _placeholder(d.get("conditions", "")) else "")
                for d in rec.h1_decisions
            )
            fg, _bg = decision_colors(h1_text)
            r = self._ov_row(grid, row, "H1 人工决定", h1_text, wrap=430, fg=fg)
            row += 1

        if rec.termination:
            disp = rec.termination.get("disposition") or "archive"
            reason = rec.termination.get("reason") or ""
            r = self._ov_row(grid, row, "终止处置", f"{disp} · {reason}" if reason else disp, wrap=430)
            row += 1
        if rec.superseded_by:
            r = self._ov_row(grid, row, "Superseded", f"旧 cycle 由 {rec.superseded_by} 接续；旧分支/标签/记录保留。", wrap=430)
            row += 1

        # ---------------- 右侧：关键事项 ----------------
        card3 = Card(right)
        card3.pack(fill="x", pady=(0, 10))
        body3 = card3.body
        high = rec.high_attention_count
        subtitle = f"高优先级 {high} 项 · 共 {len(rec.attention)} 项" if high else f"共 {len(rec.attention)} 项"
        self._section_head(
            body3,
            "关键事项",
            subtitle,
            right_text="查看全部 ›",
            right_command=lambda: self._select_tab("attention"),
        ).pack(fill="x")
        items = rec.attention[:4]
        if not items:
            self._hint(body3, "暂无需要关注的事项。", wrap=320)
        for item in items:
            self._ov_attention_item(body3, item)
        if len(rec.attention) > 4:
            more = tk.Button(
                body3,
                text=f"还有 {len(rec.attention) - 4} 项，查看全部关键事项 ›",
                command=lambda: self._select_tab("attention"),
                bg=PANEL,
                fg=ACCENT,
                activebackground=PANEL,
                activeforeground=ACCENT_DARK,
                relief="flat",
                bd=0,
                highlightthickness=0,
                font=(self.font, 9),
                cursor="hand2",
                padx=0,
                pady=3,
            )
            more.pack(anchor="w", pady=(2, 0))

        # ---------------- 右侧：Gate 决策 ----------------
        card4 = Card(right)
        card4.pack(fill="x", pady=(0, 10))
        body4 = card4.body
        self._section_head(
            body4,
            "Gate 决策",
            "H0 / G1 / G2 / H1 与合并记录",
            right_text="工作流详情 ›",
            right_command=lambda: self._select_tab("workflow"),
        ).pack(fill="x")
        if rec.gate_rows:
            for idx, g in enumerate(rec.gate_rows):
                if idx:
                    tk.Frame(body4, bg=BORDER, height=1).pack(fill="x", pady=(7, 7))
                self._ov_gate_row(body4, g)
        else:
            self._hint(body4, "未发现 gate 决策记录；可查看工作流页签中的 manifest 快照。", wrap=320)

        # ---------------- 右侧：标签 ----------------
        card5 = Card(right)
        card5.pack(fill="x", pady=(0, 10))
        body5 = card5.body
        self._section_head(body5, "版本标签", f"已识别 {len(rec.tags)} 个真实 tag").pack(fill="x")
        if rec.tags:
            tags_box = tk.Frame(body5, bg=PANEL)
            tags_box.pack(fill="x", pady=(8, 0))
            for tag in rec.tags:
                tk.Label(
                    tags_box,
                    text=tag,
                    bg="#eef2ff",
                    fg="#3730a3",
                    font=(self.mono, 8),
                    padx=8,
                    pady=3,
                    anchor="w",
                ).pack(fill="x", pady=(0, 4))
        else:
            self._hint(body5, "尚未检测到 ic/<team-id>-* 标签。", wrap=320)

    def _ov_row(self, grid, row: int, key: str, value, mono: bool = False, wrap: int = 430, fg: str = TEXT) -> int:
        bg = grid.cget("bg")
        tk.Label(grid, text=key, bg=bg, fg=MUTED, font=(self.font, 9), width=11, anchor="nw", justify="left").grid(
            row=row, column=0, sticky="nw", padx=(0, 10), pady=4
        )
        text = "—" if value is None or str(value).strip() == "" else str(value)
        lbl = tk.Label(
            grid,
            text=text,
            bg=bg,
            fg=fg,
            font=(self.mono, 9) if mono else (self.font, 9),
            anchor="w",
            justify="left",
            wraplength=wrap,
        )
        lbl.grid(row=row, column=1, sticky="ew", pady=4)
        return row + 1

    @staticmethod
    def _acceptance_value(rec: TeamRecord, keyword: str) -> str:
        for key, value in rec.acceptance_kv.items():
            if keyword in key and value and not _placeholder(value):
                return f"{key}：{value}"
        return ""

    def _ov_attention_item(self, parent, item) -> None:
        fg, bg = SEVERITY_COLORS.get(item.severity, ("#475569", "#e2e8f0"))
        wrap = tk.Frame(parent, bg=PANEL)
        wrap.pack(fill="x", pady=(0, 9))
        bar = tk.Frame(wrap, bg=fg, width=3, bd=0)
        bar.pack(side="left", fill="y", padx=(0, 9))
        content = tk.Frame(wrap, bg=PANEL)
        content.pack(side="left", fill="x", expand=True)
        top = tk.Frame(content, bg=PANEL)
        top.pack(anchor="w")
        self._badge(top, SEVERITY_LABELS.get(item.severity, item.severity), fg, bg, size=8).pack(side="left", padx=(0, 6))
        tk.Label(top, text=item.category, bg=PANEL, fg=MUTED, font=(self.font, 8)).pack(side="left")
        tk.Label(
            content,
            text=item.title,
            bg=PANEL,
            fg=TEXT,
            font=(self.font, 10, "bold"),
            anchor="w",
            justify="left",
            wraplength=300,
        ).pack(anchor="w", pady=(3, 1))
        if item.detail:
            tk.Label(
                content,
                text=item.detail,
                bg=PANEL,
                fg=SUBTEXT,
                font=(self.font, 9),
                anchor="w",
                justify="left",
                wraplength=300,
            ).pack(anchor="w")

    def _ov_gate_row(self, parent, row: dict) -> None:
        decision = row.get("decision") or "—"
        fg, bg = decision_colors(decision)
        top = tk.Frame(parent, bg=PANEL)
        top.pack(fill="x")
        self._badge(top, decision, fg, bg, size=8).pack(side="right", padx=(6, 0))
        tk.Label(
            top,
            text=row.get("gate") or "Gate",
            bg=PANEL,
            fg=TEXT,
            font=(self.font, 9, "bold"),
            anchor="w",
            justify="left",
            wraplength=180,
        ).pack(side="left", fill="x", expand=True)
        meta_bits = [x for x in (row.get("when"), row.get("decider")) if x and not _placeholder(x)]
        if meta_bits:
            tk.Label(parent, text=" · ".join(meta_bits), bg=PANEL, fg=MUTED, font=(self.font, 8), anchor="w", justify="left", wraplength=320).pack(
                anchor="w", pady=(2, 0)
            )
        cond = row.get("conditions") or ""
        if cond and not _placeholder(cond):
            tk.Label(
                parent,
                text=f"条件 / 风险：{cond}",
                bg=PANEL,
                fg=SUBTEXT,
                font=(self.font, 9),
                anchor="w",
                justify="left",
                wraplength=320,
            ).pack(anchor="w", pady=(2, 0))
        ref_bits = []
        if row.get("sha") and not _placeholder(row.get("sha")):
            ref_bits.append(str(row.get("sha")))
        if row.get("tag") and not _placeholder(row.get("tag")):
            ref_bits.append(str(row.get("tag")))
        if ref_bits:
            tk.Label(parent, text=" · ".join(ref_bits), bg=PANEL, fg=FAINT, font=(self.mono, 8), anchor="w", justify="left", wraplength=320).pack(
                anchor="w", pady=(2, 0)
            )

    # ==================================================================
    # 工作流
    # ==================================================================
    def _tab_workflow(self, parent, rec: TeamRecord) -> None:
        sf = ScrollFrame(parent, bg=BG)
        sf.pack(fill="both", expand=True)
        inner = sf.inner
        inner.columnconfigure(0, weight=1)

        card = Card(inner)
        card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        body = card.body
        done = sum(1 for s in rec.stages if s.status == "done")
        self._section_head(
            body,
            "阶段时间线",
            "Phase 0–3 与 H0 / G1 / G2 / H1；DE / DV 在 G1 后并行；任意阶段均可终止或经人批准开新 cycle",
            right_text=f"{done} / {len(rec.stages)} 步完成",
        ).pack(fill="x", pady=(0, 8))

        prev_status = ""
        last = len(rec.stages) - 1
        for idx, stage in enumerate(rec.stages):
            row = tk.Frame(body, bg=PANEL)
            row.pack(fill="x")
            visual = STAGE_VISUALS.get(stage.status, STAGE_VISUALS["pending"])
            fill, outline, symbol_fg, symbol = visual
            canvas = tk.Canvas(row, width=38, height=58, bg=PANEL, highlightthickness=0, bd=0)
            canvas.pack(side="left")
            if idx > 0:
                before_color = "#16a34a" if prev_status == "done" else "#cbd5e1"
                canvas.create_line(19, 0, 19, 18, fill=before_color, width=2)
            if idx < last:
                after_color = "#16a34a" if stage.status == "done" else "#cbd5e1"
                canvas.create_line(19, 39, 19, 58, fill=after_color, width=2)
            canvas.create_oval(10, 20, 28, 38, fill=fill, outline=outline, width=2)
            if symbol:
                canvas.create_text(19, 29, text=symbol, fill=symbol_fg, font=(self.font, 9, "bold"))

            sfg, sbg = STAGE_BADGE_COLORS.get(stage.status, ("#475569", "#e2e8f0"))
            self._badge(row, STAGE_STATUS_LABELS.get(stage.status, stage.status), sfg, sbg, size=8).pack(
                side="right", anchor="n", padx=(8, 0), pady=(9, 0)
            )
            info = tk.Frame(row, bg=PANEL)
            info.pack(side="left", fill="x", expand=True, padx=(6, 0), pady=(8, 4))
            tk.Label(
                info,
                text=stage.label,
                bg=PANEL,
                fg=TEXT if stage.status not in ("pending", "skipped") else MUTED,
                font=(self.font, 10, "bold"),
                anchor="w",
                justify="left",
            ).pack(anchor="w")
            tk.Label(
                info,
                text=stage.detail or "—",
                bg=PANEL,
                fg=SUBTEXT if stage.status in ("current", "blocked", "terminated", "superseded") else MUTED,
                font=(self.font, 9),
                anchor="w",
                justify="left",
                wraplength=700,
            ).pack(anchor="w", pady=(2, 0))
            prev_status = stage.status

        # Gate 决策表
        card2 = Card(inner)
        card2.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        body2 = card2.body
        self._section_head(
            body2,
            "Gate 决策与人工签字",
            "来自 logs/decision-log.md；只有 TL 登记的明确人工决定可作为下游依据",
            right_text="打开决策台账 ›",
            right_command=lambda: self._select_tab("records"),
        ).pack(fill="x", pady=(0, 8))
        if rec.gate_rows:
            cols = ["gate", "when", "decider", "decision", "conditions", "sha", "tag"]
            heads = ["Gate", "日期 / 轮次", "决策人", "决定", "条件 / 残余风险", "快照 SHA", "Tag"]
            widths = [122, 100, 108, 106, 210, 96, 170]
            wrap, tree = self._make_tree(body2, cols, heads, widths, height=min(max(len(rec.gate_rows), 2), 7), hscroll=True, stretch_col="conditions")
            wrap.pack(fill="x")
            tree.tag_configure("bad", foreground="#b91c1c")
            tree.tag_configure("warn", foreground="#c2410c")
            tree.tag_configure("good", foreground="#15803d")
            for idx, g in enumerate(rec.gate_rows):
                decision = g.get("decision") or ""
                fg, _bg = decision_colors(decision)
                tag = "bad" if fg == "#b91c1c" else ("warn" if fg in ("#c2410c", "#a16207") else ("good" if fg == "#15803d" else ""))
                tree.insert(
                    "",
                    "end",
                    iid=f"g{idx}",
                    values=(
                        g.get("gate") or "—",
                        g.get("when") or "—",
                        g.get("decider") or "—",
                        decision or "—",
                        g.get("conditions") or "—",
                        g.get("sha") or "—",
                        g.get("tag") or "—",
                    ),
                    tags=(tag,) if tag else (),
                )
        else:
            self._hint(body2, "未解析到 Gate 决策表（decision-log.md 可能尚未创建或表格格式不同）。", wrap=860)

        # Manifest 快照表
        card3 = Card(inner)
        card3.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        body3 = card3.body
        self._section_head(
            body3,
            "Manifest 基线与快照",
            "来自 run-manifest.md 的基线与轮次快照表（含计划中的 Tag 与结论）",
            right_text="打开运行清单 ›",
            right_command=lambda: self._select_tab("records"),
        ).pack(fill="x", pady=(0, 8))
        if rec.manifest_snapshots:
            cols = ["stage", "baseline", "sha", "tag", "result", "location"]
            heads = ["阶段 / 门禁", "基线版本 / 候选", "快照 commit SHA", "Tag", "批准 / 结论", "记录位置"]
            widths = [150, 150, 115, 200, 130, 190]
            wrap, tree = self._make_tree(body3, cols, heads, widths, height=min(max(len(rec.manifest_snapshots), 2), 7), hscroll=True, stretch_col="location")
            wrap.pack(fill="x")
            for idx, s in enumerate(rec.manifest_snapshots):
                tree.insert(
                    "",
                    "end",
                    iid=f"s{idx}",
                    values=(
                        s.get("stage") or "—",
                        s.get("baseline") or "—",
                        s.get("sha") or "—",
                        s.get("tag") or "—",
                        s.get("result") or "—",
                        s.get("location") or "—",
                    ),
                )
        else:
            self._hint(body3, "未解析到 manifest 快照表（run-manifest.md 可能缺失或格式不同）。", wrap=860)

    # ==================================================================
    # 轮次台账
    # ==================================================================
    def _tab_threads(self, parent, rec: TeamRecord) -> None:
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(2, weight=1)
        strip = tk.Frame(parent, bg=BG)
        strip.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        active_n = sum(1 for t in rec.threads if (t.get("status") or "").lower() in ("active", "waiting", "escalated"))
        full_n = sum(
            1
            for t in rec.threads
            if int(t.get("rounds_used") or 0) >= int(t.get("rounds_max") or 3)
            and (t.get("status") or "").lower() not in ("closed", "terminated", "superseded", "done")
        )
        gate_n = sum(1 for t in rec.threads if (t.get("id") or "").startswith("G-") and (t.get("status") or "").lower() not in ("closed", "terminated", "superseded", "done"))
        self._badge(strip, f"线程 {len(rec.threads)} 个", "#334155", "#e2e8f0", size=9).pack(side="left", padx=(0, 6))
        self._badge(strip, f"活动中 {active_n}", "#1d4ed8", "#dbeafe", size=9).pack(side="left", padx=(0, 6))
        if full_n:
            self._badge(strip, f"已达 R3 上限 {full_n}", "#b91c1c", "#fee2e2", size=9).pack(side="left", padx=(0, 6))
        if gate_n:
            self._badge(strip, f"人工门禁线程 {gate_n}", "#c2410c", "#ffedd5", size=9).pack(side="left", padx=(0, 6))
        tk.Label(strip, text="每线程最多 3 轮 · 无 R4 · R3 后只能签收 / 升级 / 终止", bg=BG, fg=MUTED, font=(self.font, 9)).pack(side="right")

        # 线程状态表
        card = Card(parent, padx=14, pady=12)
        card.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        body = card.body
        self._section_head(body, "线程状态总表", "来自 logs/round-ledger.md · 点击一行查看该线程的每轮明细").pack(fill="x", pady=(0, 8))
        tree = None
        if rec.threads:
            cols = ["id", "type", "subject", "rounds", "status", "next"]
            heads = ["Thread ID", "类型", "对象 / 议题", "轮次 / 上限", "状态", "下一步 / 负责人"]
            widths = [104, 86, 232, 108, 82, 250]
            wrap, tree = self._make_tree(body, cols, heads, widths, height=min(max(len(rec.threads), 2), 7), stretch_col="next")
            wrap.pack(fill="x")
            tree.tag_configure("full", background="#fee2e2", foreground="#b91c1c")
            tree.tag_configure("warn", background="#ffedd5", foreground="#c2410c")
            tree.tag_configure("closed", foreground="#64748b")
            tree.tag_configure("muted", foreground="#7c3aed")
            initial_iid = None
            initial_rank = 99
            for idx, t in enumerate(rec.threads):
                used = int(t.get("rounds_used") or 0)
                maximum = int(t.get("rounds_max") or 3)
                raw_status = (t.get("status") or "").strip()
                low = raw_status.lower()
                if low == "escalated":
                    tag = "warn"
                elif used >= maximum and low not in ("closed", "terminated", "superseded", "done"):
                    tag = "full"
                elif low in ("terminated", "superseded"):
                    tag = "muted"
                elif low in ("closed", "done"):
                    tag = "closed"
                else:
                    tag = ""
                iid = f"th{idx}"
                tree.insert(
                    "",
                    "end",
                    iid=iid,
                    values=(
                        t.get("id") or "—",
                        t.get("type") or "—",
                        t.get("subject") or "—",
                        f"{used} / {maximum}",
                        thread_status_label(raw_status),
                        t.get("next") or "—",
                    ),
                    tags=(tag,) if tag else (),
                )
                rank = 0 if tag in ("full", "warn") else (1 if low in ("active", "waiting") else 2)
                if rank < initial_rank:
                    initial_rank = rank
                    initial_iid = iid
        else:
            self._hint(body, "未解析到线程状态表（round-ledger.md 可能缺失或尚无线程）。", wrap=860)

        # 每轮明细
        card2 = Card(parent, padx=14, pady=12)
        card2.grid(row=2, column=0, sticky="nsew")
        body2 = card2.body
        dhead = tk.Frame(body2, bg=PANEL)
        dhead.pack(fill="x", pady=(0, 8))
        title_var = tk.StringVar(value="每轮明细")
        tk.Label(dhead, textvariable=title_var, bg=PANEL, fg=TEXT, font=(self.font, 11, "bold")).pack(side="left")
        detail_sf = ScrollFrame(body2, bg=PANEL)
        detail_sf.pack(fill="both", expand=True)
        detail_sf.inner.columnconfigure(0, weight=1)
        self._flat_button(
            dhead,
            "显示全部轮次",
            lambda: self._show_thread_details(rec, None, detail_sf, title_var),
            padx=9,
            pady=3,
            size=8,
        ).pack(side="right")

        if tree is not None and initial_iid is not None:
            # 先完成初始选中与明细渲染，再绑定事件，避免同一轮明细被渲染两次。
            tree.selection_set(initial_iid)
            tree.focus(initial_iid)
            tree.see(initial_iid)
            values = tree.item(initial_iid, "values")
            self._show_thread_details(rec, values[0] if values else None, detail_sf, title_var)

            def on_thread_select(_event=None):
                sel = tree.selection()
                if not sel:
                    return
                values = tree.item(sel[0], "values")
                self._show_thread_details(rec, values[0] if values else None, detail_sf, title_var)

            tree.bind("<<TreeviewSelect>>", on_thread_select)
        else:
            self._show_thread_details(rec, None, detail_sf, title_var)

    def _show_thread_details(self, rec: TeamRecord, thread_id, sf: ScrollFrame, title_var: tk.StringVar) -> None:
        sf.clear()
        inner = sf.inner
        inner.columnconfigure(0, weight=1)
        title_var.set(f"每轮明细 · {thread_id}" if thread_id else "每轮明细 · 全部线程")
        matches = [d for d in rec.round_details if not thread_id or d.get("thread") == thread_id]
        if not matches:
            tk.Label(
                inner,
                text="暂无可展示的每轮明细。" + (f"（{thread_id} 尚无登记轮次）" if thread_id else ""),
                bg=PANEL,
                fg=MUTED,
                font=(self.font, 9),
                anchor="w",
                justify="left",
                wraplength=760,
            ).grid(row=0, column=0, sticky="w", padx=4, pady=14)
        for i, d in enumerate(matches):
            box = tk.Frame(inner, bg="#f8fafc", highlightbackground=BORDER, highlightthickness=1, bd=0)
            box.grid(row=i, column=0, sticky="ew", pady=(0, 8))
            box.columnconfigure(0, weight=1)
            top = tk.Frame(box, bg="#f8fafc")
            top.grid(row=0, column=0, sticky="ew", padx=12, pady=(9, 0))
            idx_text = d.get("index") or str(i + 1)
            d_type = d.get("type") or ""
            if d_type:
                type_fg, type_bg = self._thread_type_colors(d_type)
                self._badge(top, d_type, type_fg, type_bg, size=8).pack(side="right", padx=(8, 0))
            tk.Label(
                top,
                text=f"#{idx_text}   {d.get('thread') or '—'}  ·  {d.get('round') or '—'}",
                bg="#f8fafc",
                fg=TEXT,
                font=(self.font, 10, "bold"),
                anchor="w",
            ).pack(side="left")
            tk.Label(
                top,
                text=f"{d.get('from') or '—'} → {d.get('to') or '—'}",
                bg="#f8fafc",
                fg=MUTED,
                font=(self.font, 9),
                anchor="w",
            ).pack(side="left", padx=(10, 0))
            tk.Label(
                box,
                text=d.get("summary") or "—",
                bg="#f8fafc",
                fg=TEXT,
                font=(self.font, 10),
                anchor="w",
                justify="left",
                wraplength=760,
            ).grid(row=1, column=0, sticky="ew", padx=12, pady=(4, 2))
            bits = []
            if d.get("artifact") and not _placeholder(d.get("artifact")):
                bits.append(f"产物 / 证据：{d['artifact']}")
            if d.get("action") and not _placeholder(d.get("action")):
                bits.append(f"本轮处置：{d['action']}")
            if d.get("sha") and not _placeholder(d.get("sha")):
                bits.append(f"快照：{d['sha']}")
            if d.get("counted") and not _placeholder(d.get("counted")):
                bits.append(f"计轮：{d['counted']}")
            tk.Label(
                box,
                text="   ·   ".join(bits) if bits else "无附加记录",
                bg="#f8fafc",
                fg=MUTED,
                font=(self.font, 8),
                anchor="w",
                justify="left",
                wraplength=760,
            ).grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 9))
        next_row = len(matches)
        if rec.escalations:
            esc_head = tk.Frame(inner, bg=PANEL)
            esc_head.grid(row=next_row, column=0, sticky="ew", pady=(4, 6))
            tk.Label(esc_head, text="到期与升级记录", bg=PANEL, fg=TEXT, font=(self.font, 10, "bold")).pack(side="left")
            tk.Label(
                esc_head,
                text="R3 未收敛 / 阻塞 / 越界 / 基线冲突的 TL 处置（全部线程）",
                bg=PANEL,
                fg=MUTED,
                font=(self.font, 8),
            ).pack(side="left", padx=(8, 0))
            for idx, esc in enumerate(rec.escalations):
                box = tk.Frame(inner, bg="#fff7ed", highlightbackground="#fdba74", highlightthickness=1, bd=0)
                box.grid(row=next_row + 1 + idx, column=0, sticky="ew", pady=(0, 8))
                bits = [esc.get("thread") or "—", esc.get("round") or ""]
                text = " ".join(x for x in bits if x)
                if esc.get("reason"):
                    text += f" · {esc['reason']}"
                if esc.get("action"):
                    text += f" → {esc['action']}"
                extra = []
                if esc.get("ref") and not _placeholder(esc.get("ref")):
                    extra.append(f"关联 {esc['ref']}")
                extra.append(f"结果：{esc.get('result') or '未填写'}")
                tk.Label(
                    box,
                    text=text,
                    bg="#fff7ed",
                    fg="#7c2d12",
                    font=(self.font, 9, "bold"),
                    anchor="w",
                    justify="left",
                    wraplength=760,
                ).pack(fill="x", padx=12, pady=(8, 2))
                tk.Label(
                    box,
                    text="；".join(extra),
                    bg="#fff7ed",
                    fg="#9a3412",
                    font=(self.font, 8),
                    anchor="w",
                    justify="left",
                    wraplength=760,
                ).pack(fill="x", padx=12, pady=(0, 8))
        sf.canvas.yview_moveto(0.0)

    @staticmethod
    def _thread_type_colors(d_type: str) -> tuple[str, str]:
        if "人工" in d_type or "终止" in d_type or "终局" in d_type:
            return "#6d28d9", "#ede9fe"
        if "阻塞" in d_type or "修订" in d_type:
            return "#c2410c", "#ffedd5"
        if "提交" in d_type:
            return "#15803d", "#dcfce7"
        if "计划" in d_type or "提问" in d_type:
            return "#1d4ed8", "#dbeafe"
        return "#475569", "#e2e8f0"

    # ==================================================================
    # 关键事项
    # ==================================================================
    def _tab_attention(self, parent, rec: TeamRecord) -> None:
        sf = ScrollFrame(parent, bg=BG)
        sf.pack(fill="both", expand=True)
        inner = sf.inner
        inner.columnconfigure(0, weight=1)

        strip = tk.Frame(inner, bg=BG)
        strip.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        for sev in ("high", "medium", "low", "info"):
            n = sum(1 for a in rec.attention if a.severity == sev)
            fg, bg = SEVERITY_COLORS[sev]
            self._badge(strip, f"{SEVERITY_LABELS.get(sev, sev)} {n}", fg if n else "#94a3b8", bg if n else "#eef2f7", size=9).pack(
                side="left", padx=(0, 6)
            )
        tk.Label(
            strip,
            text="由 registry 状态、轮次台账、Gate / REV 结论、验收条件与工作区状态自动推导",
            bg=BG,
            fg=MUTED,
            font=(self.font, 9),
        ).pack(side="right")

        if not rec.attention:
            self._hint(inner, "暂无需要关注的事项。", bg=BG, wrap=880, pady=30)
            return

        for idx, item in enumerate(rec.attention):
            fg, bg = SEVERITY_COLORS.get(item.severity, ("#475569", "#e2e8f0"))
            card = tk.Frame(inner, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, bd=0)
            card.grid(row=idx + 1, column=0, sticky="ew", pady=(0, 9))
            card.columnconfigure(1, weight=1)
            bar = tk.Frame(card, bg=fg, width=5, bd=0)
            bar.grid(row=0, column=0, rowspan=2, sticky="ns")
            head = tk.Frame(card, bg=PANEL)
            head.grid(row=0, column=1, sticky="ew", padx=14, pady=(12, 2))
            self._badge(head, SEVERITY_LABELS.get(item.severity, item.severity), fg, bg, size=8).pack(side="left", padx=(0, 8))
            self._badge(head, item.category, "#475569", "#f1f5f9", size=8, bold=False).pack(side="left", padx=(0, 8))
            tk.Label(
                head,
                text=item.title,
                bg=PANEL,
                fg=TEXT,
                font=(self.font, 11, "bold"),
                anchor="w",
                justify="left",
            ).pack(side="left", fill="x", expand=True)
            if item.detail:
                tk.Label(
                    card,
                    text=item.detail,
                    bg=PANEL,
                    fg=SUBTEXT,
                    font=(self.font, 9),
                    anchor="w",
                    justify="left",
                    wraplength=900,
                ).grid(row=1, column=1, sticky="ew", padx=14, pady=(0, 12))
