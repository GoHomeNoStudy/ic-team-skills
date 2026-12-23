"""交付物、Git 与依赖、原始记录页签。"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from tkinter import messagebox, ttk
import tkinter as tk

from .markdown_view import MarkdownText
from .model import CATEGORY_LABELS, TeamRecord
from .ui import (
    ACCENT,
    BG,
    BORDER,
    FAINT,
    MUTED,
    PANEL,
    RUN_ORIGIN_LABELS,
    SUBTEXT,
    TEXT,
    Card,
    ScrollFrame,
    fmt_size,
    short_path,
)

CATEGORY_ORDER = ["manifest", "requirements", "architecture", "tasks", "deliveries", "acceptance", "logs", "patches", "other"]

ROLE_LABELS = [
    ("manifest", "运行清单 · run-manifest.md"),
    ("acceptance", "验收包 · acceptance-package.md"),
    ("requirement", "需求基线 · requirement-baseline.md"),
    ("architecture", "架构规格 · architecture-spec.md"),
    ("round_ledger", "轮次台账 · round-ledger.md"),
    ("decision_log", "决策台账 · decision-log.md"),
    ("design_delivery", "DE 设计交付 · design-delivery.md"),
    ("verification_delivery", "DV 验证交付 · verification-delivery.md"),
    ("termination", "终止记录 · termination-record.md"),
    ("intake", "需求澄清草稿 · intake.md"),
]


def _is_placeholder(value) -> bool:
    return str(value or "").strip() in ("", "-", "—", "–", "无", "N/A", "n/a", "none", "None")


class DataTabsMixin:
    # ==================================================================
    # 文本预览
    # ==================================================================
    def _render_doc_content(self, md: MarkdownText, rec: TeamRecord, rel: str, limit: int = 300_000) -> None:
        data = rec.read_bytes(rel)
        if data is None:
            md.set_message(
                "无法读取该文件。\n可能原因：文件超过 5 MB、磁盘上已不存在、或 Git 引用读取失败。"
            )
            return
        if b"\x00" in data[:4096]:
            md.set_message(f"这是二进制文件（{fmt_size(len(data))}），无法在文本预览中显示。")
            return
        text = data.decode("utf-8", errors="replace")
        truncated = False
        if len(text) > limit:
            text = text[:limit]
            truncated = True
        lowered = rel.lower()
        if lowered.endswith((".md", ".markdown", ".mdown")):
            md.set_markdown(text + ("\n\n> 内容过长，已截断，仅显示前 300,000 个字符。" if truncated else ""))
        else:
            md.set_plain(text + ("\n\n…（内容过长，已截断）" if truncated else ""), mono=True)

    # ==================================================================
    # 交付物
    # ==================================================================
    def _tab_files(self, parent, rec: TeamRecord) -> None:
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        self._files_current_rel: str = ""
        self._files_by_iid: dict[str, str] = {}
        self._files_rel_to_iid: dict[str, str] = {}

        strip = tk.Frame(parent, bg=BG)
        strip.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        cats = Counter(f.category for f in rec.files)
        self._badge(strip, f"全部文件 {len(rec.files)}", "#334155", "#e2e8f0", size=9).pack(side="left", padx=(0, 6))
        for cat in CATEGORY_ORDER:
            if cats.get(cat):
                self._badge(strip, f"{CATEGORY_LABELS.get(cat, cat)} {cats[cat]}", "#1d4ed8", "#dbeafe", size=9, bold=False).pack(
                    side="left", padx=(0, 5)
                )
        origin = RUN_ORIGIN_LABELS.get(rec.run_origin, rec.run_origin)
        right_text = origin if rec.run_origin != "git" else f"{origin} · {rec.run_ref}"
        tk.Label(strip, text=right_text, bg=BG, fg=MUTED, font=(self.font, 9)).pack(side="right")

        main = tk.Frame(parent, bg=BG)
        main.grid(row=1, column=0, sticky="nsew")
        main.rowconfigure(0, weight=1)
        main.columnconfigure(0, minsize=368, weight=0)
        main.columnconfigure(1, weight=1)

        left = Card(main, padx=12, pady=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        lbody = left.body
        self._section_head(lbody, "运行记录文件", "选择文件后在右侧预览；双击树行可打开所在位置").pack(fill="x", pady=(0, 8))

        ordered = sorted(
            rec.files,
            key=lambda f: (CATEGORY_ORDER.index(f.category) if f.category in CATEGORY_ORDER else 99, f.rel_path.lower()),
        )
        tree = None
        if ordered:
            cols = ["cat", "path", "size"]
            heads = ["类别", "文件", "大小"]
            widths = [68, 235, 62]
            wrap, tree = self._make_tree(lbody, cols, heads, widths, height=16, stretch_col="path")
            wrap.pack(fill="both", expand=True)
            for idx, info in enumerate(ordered):
                iid = f"f{idx}"
                self._files_by_iid[iid] = info.rel_path
                self._files_rel_to_iid[info.rel_path] = iid
                tree.insert(
                    "",
                    "end",
                    iid=iid,
                    values=(CATEGORY_LABELS.get(info.category, info.category), info.rel_path, fmt_size(info.size)),
                )
            tree.tag_configure("manifest", foreground="#1d4ed8")
            # 运行清单置顶并略突出
            for iid, rel in self._files_by_iid.items():
                info = rec.file_by_rel(rel)
                if info is not None and info.category == "manifest" and tree.exists(iid):
                    tree.item(iid, tags=("manifest",))
        else:
            self._hint(lbody, "未找到运行记录文件。可能该 team 仅存在于 registry，或 worktree 与 Git 引用均不可用。", wrap=300)

        actions = tk.Frame(lbody, bg=PANEL)
        actions.pack(fill="x", pady=(8, 0))
        self._files_open_btn = self._flat_button(actions, "打开文件", lambda: self._open_selected_file(rec), padx=10, pady=4, size=8)
        self._files_open_btn.configure(state="disabled")
        self._files_open_btn.pack(side="left", padx=(0, 6))
        self._files_copy_btn = self._flat_button(actions, "复制相对路径", lambda: self._copy_selected_file_path(), padx=10, pady=4, size=8)
        self._files_copy_btn.configure(state="disabled")
        self._files_copy_btn.pack(side="left")

        # 右侧预览
        right = Card(main, padx=0, pady=0)
        right.grid(row=0, column=1, sticky="nsew")
        rbody = right.body
        head = tk.Frame(rbody, bg=PANEL)
        head.pack(fill="x", padx=14, pady=(10, 8))
        head.columnconfigure(0, weight=1)
        self._files_title_var = tk.StringVar(value="预览")
        self._files_meta_var = tk.StringVar(value="")
        tlabel = tk.Label(head, textvariable=self._files_title_var, bg=PANEL, fg=TEXT, font=(self.mono, 10, "bold"), anchor="w", justify="left")
        tlabel.grid(row=0, column=0, sticky="ew")
        tk.Label(head, textvariable=self._files_meta_var, bg=PANEL, fg=MUTED, font=(self.font, 8), anchor="w", justify="left").grid(
            row=1, column=0, sticky="ew", pady=(2, 0)
        )
        self._flat_button(head, "打开文件", lambda: self._open_selected_file(rec), padx=10, pady=4, size=8).grid(
            row=0, column=1, rowspan=2, sticky="e", padx=(10, 0)
        )
        tk.Frame(rbody, bg=BORDER, height=1).pack(fill="x")
        md_box = tk.Frame(rbody, bg=PANEL)
        md_box.pack(fill="both", expand=True)
        self._files_md = MarkdownText(md_box, bg=PANEL)
        sb = ttk.Scrollbar(md_box, orient="vertical", command=self._files_md.yview)
        self._files_md.configure(yscrollcommand=sb.set)
        self._files_md.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        if tree is not None and ordered:
            # 先完成默认选中与预览，再绑定事件，避免首次预览解析两遍。
            preferred = [
                rec.record_files.get(role)
                for role in ("manifest", "acceptance", "requirement", "architecture", "round_ledger", "decision_log", "design_delivery", "verification_delivery", "termination", "intake")
            ] + list(rec.review_report_paths)
            chosen_rel = next((p for p in preferred if p and p in self._files_rel_to_iid), ordered[0].rel_path)
            chosen_iid = self._files_rel_to_iid[chosen_rel]
            tree.selection_set(chosen_iid)
            tree.focus(chosen_iid)
            tree.see(chosen_iid)
            self._preview_selected_file(rec, chosen_rel)

            def on_file_select(_event=None):
                sel = tree.selection()
                if not sel:
                    return
                rel = self._files_by_iid.get(sel[0], "")
                if rel:
                    self._preview_selected_file(rec, rel)

            tree.bind("<<TreeviewSelect>>", on_file_select)
        else:
            self._files_title_var.set("无文件可预览")
            self._files_meta_var.set("")
            self._files_md.set_message("该 team 没有可展示的运行记录文件。\n\n如果 worktree 已被清理，Viewer 会尝试从 ic/<team-id> 分支或 gate tag 的 Git 引用中读取 ic-team/runs/<team-id>/。")

    def _preview_selected_file(self, rec: TeamRecord, rel: str) -> None:
        info = rec.file_by_rel(rel)
        self._files_current_rel = rel
        self._files_title_var.set(rel)
        if info is not None:
            source_label = "磁盘文件" if info.source == "disk" else "Git 引用"
            self._files_meta_var.set(
                f"{CATEGORY_LABELS.get(info.category, info.category)}  ·  {fmt_size(info.size)}  ·  {source_label}  ·  修改时间 {self._fmt_mtime(info.mtime)}"
            )
        else:
            self._files_meta_var.set("")
        has_disk = bool(info is not None and info.path is not None and info.path.exists())
        self._files_open_btn.configure(state="normal" if has_disk else "disabled")
        self._files_copy_btn.configure(state="normal")
        self._render_doc_content(self._files_md, rec, rel)

    @staticmethod
    def _fmt_mtime(mtime) -> str:
        if not mtime:
            return "—"
        from datetime import datetime

        try:
            return datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
        except (OSError, OverflowError, ValueError):
            return "—"

    def _open_selected_file(self, rec: TeamRecord) -> None:
        rel = self._files_current_rel
        if not rel:
            return
        info = rec.file_by_rel(rel)
        if info is not None and info.path is not None and info.path.exists():
            self._open_path(info.path)
            return
        ref = rec.run_ref or "已清理的 worktree"
        messagebox.showinfo(
            "文件不在磁盘上",
            f"该文件来自 Git 引用（{ref}），没有可直接打开的磁盘副本。\n\n{rel}\n\n可在右侧预览内容，或使用 Git 命令查看。",
            parent=self,
        )

    def _copy_selected_file_path(self) -> None:
        rel = getattr(self, "_files_current_rel", "")
        if rel:
            self._copy_text(rel, "相对路径")

    # ==================================================================
    # Git 与依赖
    # ==================================================================
    def _tab_git(self, parent, rec: TeamRecord) -> None:
        sf = ScrollFrame(parent, bg=BG)
        sf.pack(fill="both", expand=True)
        inner = sf.inner
        inner.columnconfigure(0, weight=1)
        row = 0

        # ---------------- 基本信息 ----------------
        card = Card(inner)
        card.grid(row=row, column=0, sticky="ew", pady=(0, 10))
        row += 1
        body = card.body
        self._section_head(body, "分支、快照与工作区", "registry、run-manifest 与 Git 实时状态的合并视图").pack(fill="x", pady=(0, 8))
        grid = tk.Frame(body, bg=PANEL)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)

        wt_exists = bool(rec.worktree and Path(rec.worktree).is_dir())
        wt_text = rec.worktree or "—"
        if rec.worktree and not wt_exists:
            wt_text += "（目录已清理 / 归档）"
        repo_text = rec.git.repo or str(rec.main_repo or "—")
        origin = RUN_ORIGIN_LABELS.get(rec.run_origin, rec.run_origin)
        if rec.run_origin == "git":
            origin += f"：{rec.run_ref}"
        elif rec.run_dir is not None:
            origin += f"：{rec.run_dir}"
        comp = rec.compatibility or {}
        comp_bits = []
        if comp.get("compatible") is not None:
            comp_bits.append(f"compatible={str(comp.get('compatible')).lower()}")
        if comp.get("main_sha"):
            comp_bits.append(f"M={comp.get('main_sha')}")
        if comp.get("candidate_sha"):
            comp_bits.append(f"C={comp.get('candidate_sha')}")
        if comp.get("checked_at"):
            comp_bits.append(f"checked_at={comp.get('checked_at')}")
        if rec.git.available:
            git_state = f"可用 · 分支 {rec.git.branch or '—'}"
            if rec.git.dirty:
                git_state += f" · 未提交改动 {len(rec.git.dirty)} 项"
            else:
                git_state += " · 工作区干净" if wt_exists else ""
        else:
            git_state = f"不可用 · {rec.git.error or '未检测到 Git 仓库'}"

        rows = [
            ("Team 分支", rec.branch or rec.git.branch or "—", True),
            ("当前 HEAD", rec.git.head_sha or "—", True),
            ("main HEAD", rec.git.main_sha or "—", True),
            ("Base SHA", rec.base_sha or "—", True),
            ("候选 C", rec.candidate_sha or "—", True),
            ("已接受 C", rec.accepted_code_sha or "—", True),
            ("H1 记录 D", rec.h1_record_sha or "—", True),
            ("合并 commit", rec.merged_main_sha or "—", True),
            ("G2 兼容性", " · ".join(comp_bits) or "—", bool(comp_bits)),
            ("Git 状态", git_state, False),
            ("Worktree", wt_text, False),
            ("主仓库", repo_text, False),
            ("运行记录来源", origin, False),
        ]
        for idx, (key, value, mono) in enumerate(rows):
            fg = TEXT
            if key == "G2 兼容性" and comp.get("compatible") is False:
                fg = "#b91c1c"
            self._ov_row(grid, idx, key, value, mono=mono, wrap=780, fg=fg)

        # ---------------- 标签 ----------------
        card_tags = Card(inner)
        card_tags.grid(row=row, column=0, sticky="ew", pady=(0, 10))
        row += 1
        body_tags = card_tags.body
        self._section_head(body_tags, "标签（Tags）", "真实存在于仓库的 ic/<team-id>-* 标签；不含 manifest 计划占位").pack(fill="x", pady=(0, 8))
        if rec.tags:
            box = tk.Frame(body_tags, bg=PANEL)
            box.pack(fill="x")
            per_row = 3
            for i in range(per_row):
                box.columnconfigure(i, weight=1, uniform="tag")
            for idx, tag in enumerate(rec.tags):
                tk.Label(
                    box,
                    text=tag,
                    bg="#eef2ff",
                    fg="#3730a3",
                    font=(self.mono, 9),
                    padx=9,
                    pady=5,
                    anchor="w",
                ).grid(row=idx // per_row, column=idx % per_row, sticky="ew", padx=(0, 6), pady=(0, 6))
        else:
            self._hint(body_tags, "尚未检测到 ic/<team-id>-* 标签。", wrap=860)

        # ---------------- 提交与变更 ----------------
        two = tk.Frame(inner, bg=BG)
        two.grid(row=row, column=0, sticky="ew", pady=(0, 10))
        row += 1
        two.columnconfigure(0, weight=1, uniform="git")
        two.columnconfigure(1, weight=1, uniform="git")

        c_commits = Card(two)
        c_commits.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        self._section_head(c_commits.body, "近期提交", "当前 HEAD 最近 8 条提交").pack(fill="x", pady=(0, 8))
        if rec.git.recent_commits:
            cols = ["sha", "date", "subject"]
            heads = ["SHA", "日期", "提交信息"]
            widths = [72, 86, 300]
            wrap, tree = self._make_tree(c_commits.body, cols, heads, widths, height=7, stretch_col="subject")
            wrap.pack(fill="both", expand=True)
            for idx, c in enumerate(rec.git.recent_commits):
                tree.insert("", "end", iid=f"c{idx}", values=(c.get("sha") or "—", c.get("date") or "—", c.get("subject") or "—"))
        else:
            msg = "没有可用的 Git 提交信息。" + (f"（{rec.git.error}）" if rec.git.error else "")
            self._hint(c_commits.body, msg, wrap=390)

        c_changes = Card(two)
        c_changes.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        self._section_head(c_changes.body, "相对 Base 的变更文件", f"git diff --name-status {short_path(rec.base_sha, 12)}..HEAD").pack(fill="x", pady=(0, 8))
        if rec.git.changed_files:
            cols = ["status", "path"]
            heads = ["状态", "路径"]
            widths = [66, 360]
            wrap, tree = self._make_tree(c_changes.body, cols, heads, widths, height=7, stretch_col="path")
            wrap.pack(fill="both", expand=True)
            for idx, c in enumerate(rec.git.changed_files):
                tree.insert("", "end", iid=f"ch{idx}", values=(c.get("status") or "—", c.get("path") or "—"))
        else:
            msg = "没有变更文件记录。"
            if not rec.git.available:
                msg = "Git 不可用，无法计算相对 Base 的变更。" + (f"（{rec.git.error}）" if rec.git.error else "")
            elif not rec.base_sha:
                msg = "registry 中缺少 base_sha，无法计算变更文件。"
            self._hint(c_changes.body, msg, wrap=390)

        # ---------------- 未提交改动 ----------------
        if rec.git.dirty:
            warn = tk.Frame(inner, bg="#fffbeb", highlightbackground="#f59e0b", highlightthickness=1, bd=0)
            warn.grid(row=row, column=0, sticky="ew", pady=(0, 10))
            row += 1
            wbody = tk.Frame(warn, bg="#fffbeb")
            wbody.pack(fill="x", padx=14, pady=10)
            tk.Label(wbody, text=f"worktree 有未提交改动（{len(rec.git.dirty)} 项）", bg="#fffbeb", fg="#92400e", font=(self.font, 10, "bold"), anchor="w").pack(anchor="w")
            dirty_preview = "、".join(rec.git.dirty[:20]) + (" 等" if len(rec.git.dirty) > 20 else "")
            tk.Label(
                wbody,
                text="需 TL 核对并提交或归档：" + dirty_preview,
                bg="#fffbeb",
                fg="#92400e",
                font=(self.font, 9),
                anchor="w",
                justify="left",
                wraplength=860,
            ).pack(anchor="w", pady=(3, 0))

        # ---------------- 本地私有依赖 ----------------
        card_deps = Card(inner)
        card_deps.grid(row=row, column=0, sticky="ew", pady=(0, 10))
        row += 1
        body_deps = card_deps.body
        self._section_head(body_deps, "本地私有依赖锁定", "只读外部依赖：同一 cycle 内 Commit SHA / dirty 指纹不得变化").pack(fill="x", pady=(0, 8))
        deps = self._merge_dependencies(rec)
        if deps:
            cols = ["name", "commit", "dirty", "fingerprint", "source", "note"]
            heads = ["依赖名", "Commit SHA", "Dirty", "Diff 指纹", "来源", "引入 / 变更记录"]
            widths = [150, 170, 58, 160, 80, 240]
            wrap, tree = self._make_tree(body_deps, cols, heads, widths, height=min(max(len(deps), 2), 6), hscroll=True, stretch_col="note")
            wrap.pack(fill="x")
            for idx, d in enumerate(deps.values()):
                tree.insert(
                    "",
                    "end",
                    iid=f"d{idx}",
                    values=(d["name"], d["commit"], d["dirty"], d["fingerprint"], d["source"], d["note"]),
                )
        else:
            self._hint(body_deps, "未记录本地私有依赖；若该 team 使用了 local-repos/<name>/，请在 run-manifest.md 中登记。", wrap=860)

    @staticmethod
    def _bool_label(value) -> str:
        if isinstance(value, bool):
            return "是" if value else "否"
        s = str(value).strip().lower()
        if s in ("true", "1", "yes", "是"):
            return "是"
        if s in ("false", "0", "no", "否"):
            return "否"
        return "—" if s in ("", "-", "—", "none") else str(value)

    def _merge_dependencies(self, rec: TeamRecord) -> dict[str, dict]:
        deps: dict[str, dict] = {}
        for d in rec.local_deps:
            if not isinstance(d, dict):
                continue
            name = str(d.get("name") or "未命名依赖")
            deps[name] = {
                "name": name,
                "commit": str(d.get("commit") or "—"),
                "dirty": self._bool_label(d.get("dirty")),
                "fingerprint": str(d.get("diff_fingerprint") or d.get("fingerprint") or "—"),
                "source": "registry",
                "note": str(d.get("note") or "—"),
            }
        for d in rec.manifest_deps:
            name = str(d.get("name") or "未命名依赖")
            manifest_vals = {
                "commit": str(d.get("commit") or "—"),
                "dirty": self._bool_label(d.get("dirty")),
                "fingerprint": str(d.get("fingerprint") or "—"),
                "note": str(d.get("note") or "—"),
            }
            if name in deps:
                existing = deps[name]
                for key in ("commit", "dirty", "fingerprint", "note"):
                    if existing[key] in ("—", ""):
                        existing[key] = manifest_vals[key]
            else:
                deps[name] = {"name": name, "source": "manifest", **manifest_vals}
        return deps

    # ==================================================================
    # 原始记录
    # ==================================================================
    def _tab_records(self, parent, rec: TeamRecord) -> None:
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        self._records_map: dict[str, str] = {}
        labels: list[str] = []
        used_rels: set[str] = set()

        def add(label: str, rel: str) -> None:
            if not rel or rel in used_rels:
                return
            used_rels.add(rel)
            unique = label
            n = 2
            while unique in self._records_map:
                unique = f"{label} ({n})"
                n += 1
            self._records_map[unique] = rel
            labels.append(unique)

        for role, label in ROLE_LABELS:
            add(label, rec.record_files.get(role, ""))
        for rel in rec.review_report_paths:
            add(f"评审报告 · {rel.rsplit('/', 1)[-1]}", rel)
        used_rels = used_rels  # keep linter quiet

        bar = tk.Frame(parent, bg=BG)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        tk.Label(bar, text="记录文档", bg=BG, fg=MUTED, font=(self.font, 9)).pack(side="left", padx=(0, 8))
        self._records_var = tk.StringVar(value=labels[0] if labels else "")
        self._records_combo = ttk.Combobox(
            bar,
            textvariable=self._records_var,
            values=labels,
            state="readonly" if labels else "disabled",
            width=46,
            font=(self.font, 9),
        )
        self._records_combo.pack(side="left")
        if labels:
            self._records_combo.current(0)
        self._records_open_btn = self._flat_button(bar, "打开源文件", lambda: self._open_current_record(rec), padx=10, pady=4, size=8)
        self._records_open_btn.pack(side="left", padx=(8, 0))
        self._records_copy_btn = self._flat_button(bar, "复制路径", lambda: self._copy_current_record_path(), padx=10, pady=4, size=8)
        self._records_copy_btn.pack(side="left", padx=(6, 0))
        tk.Label(
            bar,
            text=f"共 {len(labels)} 个关键记录 · 完整文件列表见“交付物”页签",
            bg=BG,
            fg=FAINT,
            font=(self.font, 9),
        ).pack(side="right")

        card = Card(parent, padx=0, pady=0)
        card.grid(row=1, column=0, sticky="nsew")
        body = card.body
        head = tk.Frame(body, bg=PANEL)
        head.pack(fill="x", padx=14, pady=(10, 8))
        head.columnconfigure(0, weight=1)
        self._records_title_var = tk.StringVar(value="—")
        self._records_meta_var = tk.StringVar(value="")
        tk.Label(head, textvariable=self._records_title_var, bg=PANEL, fg=TEXT, font=(self.mono, 10, "bold"), anchor="w", justify="left").grid(
            row=0, column=0, sticky="ew"
        )
        tk.Label(head, textvariable=self._records_meta_var, bg=PANEL, fg=MUTED, font=(self.font, 8), anchor="w", justify="left").grid(
            row=1, column=0, sticky="ew", pady=(2, 0)
        )
        tk.Frame(body, bg=BORDER, height=1).pack(fill="x")
        md_box = tk.Frame(body, bg=PANEL)
        md_box.pack(fill="both", expand=True)
        self._records_md = MarkdownText(md_box, bg=PANEL)
        sb = ttk.Scrollbar(md_box, orient="vertical", command=self._records_md.yview)
        self._records_md.configure(yscrollcommand=sb.set)
        self._records_md.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        if not labels:
            self._records_title_var.set("无关键记录")
            self._records_meta_var.set("未发现 run-manifest / round-ledger / decision-log / acceptance-package 等文件")
            self._records_open_btn.configure(state="disabled")
            self._records_copy_btn.configure(state="disabled")
            self._records_md.set_message("该 team 没有可预览的关键记录文档。\n\n请查看“交付物”页签确认是否有其他运行文件，或检查 worktree / Git 引用是否可用。")
            return

        self._records_combo.bind("<<ComboboxSelected>>", lambda _e: self._preview_current_record(rec))
        self._preview_current_record(rec)

    def _preview_current_record(self, rec: TeamRecord) -> None:
        label = self._records_var.get()
        rel = self._records_map.get(label)
        if not rel:
            return
        info = rec.file_by_rel(rel)
        self._records_title_var.set(rel)
        source = "磁盘文件" if (info is not None and info.source == "disk") else "Git 引用"
        if info is not None:
            self._records_meta_var.set(f"{label}  ·  {fmt_size(info.size)}  ·  {source}")
        else:
            self._records_meta_var.set(label)
        has_disk = bool(info is not None and info.path is not None and info.path.exists())
        self._records_open_btn.configure(state="normal" if has_disk else "disabled")
        self._records_copy_btn.configure(state="normal")
        self._render_doc_content(self._records_md, rec, rel)

    def _open_current_record(self, rec: TeamRecord) -> None:
        rel = self._records_map.get(self._records_var.get())
        if not rel:
            return
        info = rec.file_by_rel(rel)
        if info is not None and info.path is not None and info.path.exists():
            self._open_path(info.path)
            return
        ref = rec.run_ref or "已清理的 worktree"
        messagebox.showinfo(
            "文件不在磁盘上",
            f"该文件来自 Git 引用（{ref}），没有可直接打开的磁盘副本。\n\n{rel}",
            parent=self,
        )

    def _copy_current_record_path(self) -> None:
        rel = self._records_map.get(self._records_var.get()) if hasattr(self, "_records_map") else None
        if rel:
            self._copy_text(rel, "记录路径")
