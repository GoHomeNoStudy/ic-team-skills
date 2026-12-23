"""IC Team Viewer 主窗口：Hub 加载、团队列表、页签编排与公共组件。"""
from __future__ import annotations

import os
import queue
import threading
import time
from collections import Counter, OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

from .demo import default_demo_hub, ensure_demo_hub
from .model import (
    CATEGORY_LABELS,
    STATUS_BG,
    STATUS_COLORS,
    STATUS_LABELS,
    HubData,
    TeamRecord,
    load_hub,
)
from .tabs_data import DataTabsMixin
from .tabs_plan import PlanTabsMixin
from .ui import (
    ACCENT,
    ACCENT_DARK,
    BG,
    BORDER,
    FAINT,
    MUTED,
    PANEL,
    SIDEBAR_STATUS_RANK,
    STATUS_FILTER_ORDER,
    SUBTEXT,
    TABS,
    TEXT,
    TOP_BG,
    TOP_MUTED,
    Card,
    ScrollFrame,
    bind_click_recursive,
    fmt_timestamp,
    open_in_explorer,
    short_path,
    short_text,
)


class ICViewerApp(PlanTabsMixin, DataTabsMixin, tk.Tk):
    def __init__(self, hub_path: Optional[str | Path] = None):
        super().__init__()
        self._closing = False
        self._queue: "queue.Queue[tuple]" = queue.Queue()
        self._load_token = 0
        self._loading = False
        self._load_started = 0.0
        self._hub: Optional[HubData] = None
        self._hub_path: Optional[Path] = None
        self._selected_team_id: Optional[str] = None
        self._rendered_team: Optional[str] = None
        self._filtered_ids: list[str] = []
        self._status_map: dict[str, Optional[str]] = {"全部状态": None}
        self._suspend_filter = False
        self._filter_after_id: Optional[str] = None
        self._status_restore_id: Optional[str] = None
        self._base_status = "就绪：请选择包含 .ic-hub / worktrees 的 Hub 根目录"
        self._current_tab = "overview"
        self._tab_buttons: dict[str, tk.Button] = {}
        self._tab_frames: dict[str, tk.Frame] = {}
        self._tab_builders: dict[str, Any] = {}
        self._tab_content: Optional[tk.Frame] = None
        self._tab_rec: Optional[TeamRecord] = None
        self._active_tab_key: Optional[str] = None
        self._team_cards: dict[str, tk.Frame] = {}
        self._panel_states: "OrderedDict[str, dict[str, Any]]" = OrderedDict()
        self._visible_panel: Optional[tk.Frame] = None
        self._active_panel_state: Optional[dict[str, Any]] = None
        self._panel_cache_limit = 8
        self._thread_all = False

        self.title("IC Team Viewer")
        self.configure(bg=BG)
        self._setup_fonts()
        self._setup_style()

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(1460, max(1120, sw - 80)), min(920, max(700, sh - 100))
        x, y = max(0, (sw - w) // 2), max(0, (sh - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(1120, 700)

        self._build_topbar()
        self._build_statusbar()
        self._build_body()

        self.bind_all("<MouseWheel>", self._on_mousewheel)
        self.bind_all("<Button-4>", self._on_mousewheel)
        self.bind_all("<Button-5>", self._on_mousewheel)
        self.bind("<F5>", lambda _e: self._refresh())
        self.bind("<Control-r>", lambda _e: self._refresh())
        self.bind("<Control-f>", lambda _e: self._focus_search())
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._show_welcome()
        if hub_path is not None:
            self.after(50, lambda p=Path(hub_path): self.load_hub_async(p))
        self.after(80, self._poll_queue)

    # ------------------------------------------------------------------
    # 字体与样式
    # ------------------------------------------------------------------
    def _setup_fonts(self) -> None:
        families = set(tkfont.families())
        font = next((f for f in ("Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Segoe UI", "Arial") if f in families), "TkDefaultFont")
        mono = next((f for f in ("Cascadia Mono", "Consolas", "JetBrains Mono", "SFMono-Regular", "Courier New") if f in families), "TkFixedFont")
        self.font = font
        self.mono = mono
        for name, fam, size in (
            ("TkDefaultFont", font, 10),
            ("TkTextFont", font, 10),
            ("TkMenuFont", font, 10),
            ("TkHeadingFont", font, 10),
            ("TkTooltipFont", font, 9),
            ("TkFixedFont", mono, 10),
        ):
            try:
                tkfont.nametofont(name).configure(family=fam, size=size)
            except tk.TclError:
                pass
        self.option_add("*Font", (font, 10))
        self.option_add("*TCombobox*Listbox.font", (font, 9))

    def _setup_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Treeview",
            background=PANEL,
            fieldbackground=PANEL,
            foreground=TEXT,
            rowheight=30,
            font=(self.font, 9),
            borderwidth=0,
            relief="flat",
        )
        style.configure(
            "Treeview.Heading",
            background="#f1f5f9",
            foreground="#475569",
            font=(self.font, 9, "bold"),
            relief="flat",
            padding=(8, 7),
            borderwidth=0,
        )
        style.map(
            "Treeview",
            background=[("selected", "#dbeafe")],
            foreground=[("selected", "#0f172a")],
        )
        style.map("Treeview.Heading", background=[("active", "#e2e8f0")])
        style.configure("TCombobox", padding=4)
        style.configure(
            "Accent.Horizontal.TProgressbar",
            troughcolor="#e2e8f0",
            background=ACCENT,
            bordercolor="#e2e8f0",
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            thickness=8,
        )
        style.configure("TSeparator", background=BORDER)

    # ------------------------------------------------------------------
    # 顶栏 / 状态栏 / 主体
    # ------------------------------------------------------------------
    def _build_topbar(self) -> None:
        top = tk.Frame(self, bg=TOP_BG, height=64)
        top.pack(side="top", fill="x")
        top.pack_propagate(False)

        logo = tk.Frame(top, bg=ACCENT, width=38, height=38)
        logo.pack(side="left", padx=(18, 0), pady=13)
        logo.pack_propagate(False)
        tk.Label(logo, text="IC", bg=ACCENT, fg="#ffffff", font=(self.mono, 13, "bold")).pack(expand=True)

        titles = tk.Frame(top, bg=TOP_BG)
        titles.pack(side="left", padx=(12, 0), pady=11)
        tk.Label(titles, text="IC Team Viewer", bg=TOP_BG, fg="#ffffff", font=(self.font, 14, "bold")).pack(anchor="w")
        tk.Label(titles, text="ic-team 工作流 · 产出 · 关键事项", bg=TOP_BG, fg=TOP_MUTED, font=(self.font, 9)).pack(anchor="w")

        btns = tk.Frame(top, bg=TOP_BG)
        btns.pack(side="right", padx=(8, 16))

        def top_btn(text: str, command, primary: bool = False):
            b = tk.Button(
                btns,
                text=text,
                command=command,
                bg=ACCENT if primary else "#1e293b",
                fg="#ffffff" if primary else "#e2e8f0",
                activebackground=ACCENT_DARK if primary else "#334155",
                activeforeground="#ffffff",
                relief="flat",
                bd=0,
                padx=13,
                pady=6,
                font=(self.font, 9, "bold" if primary else "normal"),
                cursor="hand2",
                highlightthickness=0,
            )
            b.pack(side="left", padx=(8, 0))
            return b

        top_btn("选择 Hub…", self._choose_hub)
        top_btn("刷新", self._refresh)
        top_btn("生成演示 Hub", self._generate_demo, primary=True)

        self.hub_var = tk.StringVar(value="未选择 Hub")
        self.hub_chip = tk.Label(
            top,
            textvariable=self.hub_var,
            bg="#1e293b",
            fg="#cbd5e1",
            font=(self.mono, 9),
            padx=10,
            pady=5,
        )
        self.hub_chip.pack(side="right", padx=(8, 0))

    def _build_statusbar(self) -> None:
        bar = tk.Frame(self, bg="#e7ecf4", height=27)
        bar.pack(side="bottom", fill="x")
        bar.pack_propagate(False)
        self.status_var = tk.StringVar(value=self._base_status)
        self.status_right_var = tk.StringVar(value="")
        tk.Label(bar, textvariable=self.status_var, bg="#e7ecf4", fg="#475569", font=(self.font, 9), anchor="w").pack(
            side="left", fill="x", expand=True, padx=12
        )
        tk.Label(bar, textvariable=self.status_right_var, bg="#e7ecf4", fg=MUTED, font=(self.font, 9), anchor="e").pack(
            side="right", padx=12
        )

    def _build_body(self) -> None:
        self.paned = tk.PanedWindow(
            self,
            orient="horizontal",
            bg=BG,
            bd=0,
            relief="flat",
            sashwidth=6,
            sashrelief="flat",
            showhandle=False,
        )
        self.paned.pack(side="top", fill="both", expand=True)

        left = tk.Frame(self.paned, bg=BG)
        self.paned.add(left, minsize=326, width=392)
        left.rowconfigure(4, weight=1)
        left.columnconfigure(0, weight=1)

        stats = tk.Frame(left, bg=BG)
        stats.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 10))
        stats.columnconfigure(0, weight=1, uniform="stat")
        stats.columnconfigure(1, weight=1, uniform="stat")
        self._stat_vars: dict[str, tk.StringVar] = {}
        stat_defs = [
            ("total", "全部团队", "#1d4ed8"),
            ("active", "活跃中", "#0369a1"),
            ("attention", "需处理", "#dc2626"),
            ("done", "已完成", "#15803d"),
        ]
        for idx, (key, label, color) in enumerate(stat_defs):
            card = tk.Frame(stats, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, bd=0)
            card.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=(0 if idx % 2 == 0 else 5, 5 if idx % 2 == 0 else 0), pady=(0, 5))
            var = tk.StringVar(value="0")
            self._stat_vars[key] = var
            tk.Label(card, textvariable=var, bg=PANEL, fg=color, font=(self.mono, 19, "bold"), anchor="w").pack(
                anchor="w", padx=12, pady=(8, 0)
            )
            tk.Label(card, text=label, bg=PANEL, fg=MUTED, font=(self.font, 9), anchor="w").pack(
                anchor="w", padx=12, pady=(0, 8)
            )

        search_box = tk.Frame(left, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, bd=0)
        search_box.grid(row=1, column=0, sticky="ew", padx=14, pady=(2, 8))
        tk.Label(search_box, text="搜索", bg=PANEL, fg=FAINT, font=(self.font, 9)).pack(side="left", padx=(10, 6), pady=7)
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(
            search_box,
            textvariable=self.search_var,
            relief="flat",
            bg=PANEL,
            fg=TEXT,
            insertbackground=TEXT,
            font=(self.font, 10),
            highlightthickness=0,
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=7)
        self.search_entry.bind("<FocusIn>", lambda _e: search_box.configure(highlightbackground=ACCENT))
        self.search_entry.bind("<FocusOut>", lambda _e: search_box.configure(highlightbackground=BORDER))
        self.search_entry.bind("<Escape>", self._clear_search)
        self.search_var.trace_add("write", self._on_filter_changed)

        filt = tk.Frame(left, bg=BG)
        filt.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 0))
        tk.Label(filt, text="状态", bg=BG, fg=MUTED, font=(self.font, 9)).pack(side="left", padx=(0, 8))
        self.status_filter_var = tk.StringVar(value="全部状态")
        self.status_combo = ttk.Combobox(
            filt,
            textvariable=self.status_filter_var,
            values=["全部状态"],
            state="readonly",
            width=19,
            font=(self.font, 9),
        )
        self.status_combo.pack(side="left")
        self.status_combo.bind("<<ComboboxSelected>>", lambda _e: self._apply_filters())
        self.side_count_var = tk.StringVar(value="")
        tk.Label(filt, textvariable=self.side_count_var, bg=BG, fg=FAINT, font=(self.font, 9)).pack(side="right")

        self.side_scroll = ScrollFrame(left, bg=BG)
        self.side_scroll.grid(row=4, column=0, sticky="nsew", padx=(14, 6), pady=(8, 12))
        self.side_scroll.inner.columnconfigure(0, weight=1)

        self.right = tk.Frame(self.paned, bg=BG)
        self.paned.add(self.right, minsize=700)

    # ------------------------------------------------------------------
    # 公共小组件
    # ------------------------------------------------------------------
    def _clear_frame(self, frame: tk.Misc) -> None:
        for child in frame.winfo_children():
            child.destroy()

    def _clear_right(self) -> None:
        self._clear_frame(self.right)
        self._tab_buttons = {}
        self._tab_frames = {}
        self._tab_builders = {}
        self._tab_content = None
        self._tab_rec = None
        self._active_tab_key = None
        self._panel_states = OrderedDict()
        self._visible_panel = None
        self._active_panel_state = None

    def _save_active_panel_state(self) -> None:
        state = self._active_panel_state
        if state is None:
            return
        state.update(
            tab_buttons=self._tab_buttons,
            tab_frames=self._tab_frames,
            tab_builders=self._tab_builders,
            tab_content=self._tab_content,
            tab_rec=self._tab_rec,
            active_tab_key=self._active_tab_key,
            current_tab=self._current_tab,
        )

    def _restore_panel_state(self, state: dict[str, Any]) -> None:
        self._tab_buttons = state["tab_buttons"]
        self._tab_frames = state["tab_frames"]
        self._tab_builders = state["tab_builders"]
        self._tab_content = state["tab_content"]
        self._tab_rec = state["tab_rec"]
        self._active_tab_key = state["active_tab_key"]
        self._current_tab = state["current_tab"]

    def _trim_panel_cache(self) -> None:
        while len(self._panel_states) > self._panel_cache_limit:
            evicted = None
            for tid, state in self._panel_states.items():
                if state.get("frame") is not self._visible_panel:
                    evicted = tid
                    break
            if evicted is None:
                break
            state = self._panel_states.pop(evicted)
            frame = state.get("frame")
            try:
                if frame is not None and frame.winfo_exists():
                    frame.destroy()
            except tk.TclError:
                pass

    def _flat_button(
        self,
        parent,
        text: str,
        command,
        kind: str = "secondary",
        padx: int = 12,
        pady: int = 5,
        size: int = 9,
    ) -> tk.Button:
        palette = {
            "primary": (ACCENT, "#ffffff", ACCENT_DARK, "#ffffff"),
            "secondary": (PANEL, TEXT, "#f1f5f9", TEXT),
            "ghost": (BG, SUBTEXT, "#e2e8f0", TEXT),
            "danger": ("#dc2626", "#ffffff", "#b91c1c", "#ffffff"),
        }
        bg, fg, active_bg, active_fg = palette.get(kind, palette["secondary"])
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=active_bg,
            activeforeground=active_fg,
            relief="flat",
            bd=0,
            highlightthickness=1 if kind == "secondary" else 0,
            highlightbackground=BORDER,
            padx=padx,
            pady=pady,
            font=(self.font, size, "bold" if kind == "primary" else "normal"),
            cursor="hand2",
            disabledforeground="#cbd5e1",
        )
        return btn

    def _badge(self, parent, text: str, fg: str, bg: str, size: int = 9, bold: bool = True, padx: int = 8, pady: int = 2) -> tk.Label:
        return tk.Label(
            parent,
            text=text,
            bg=bg,
            fg=fg,
            font=(self.font, size, "bold" if bold else "normal"),
            padx=padx,
            pady=pady,
        )

    def _section_head(self, parent, title: str, subtitle: str = "", right_text: str = "", right_command=None, bg: str = PANEL) -> tk.Frame:
        head = tk.Frame(parent, bg=bg)
        left = tk.Frame(head, bg=bg)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, bg=bg, fg=TEXT, font=(self.font, 11, "bold"), anchor="w").pack(anchor="w")
        if subtitle:
            tk.Label(left, text=subtitle, bg=bg, fg=MUTED, font=(self.font, 9), anchor="w", justify="left").pack(anchor="w", pady=(2, 0))
        if right_text and right_command:
            link = tk.Button(
                head,
                text=right_text,
                command=right_command,
                bg=bg,
                fg=ACCENT,
                activebackground=bg,
                activeforeground=ACCENT_DARK,
                relief="flat",
                bd=0,
                highlightthickness=0,
                font=(self.font, 9),
                cursor="hand2",
                padx=2,
                pady=2,
            )
            link.pack(side="right", anchor="ne")
        return head

    def _kv_row(self, parent, row: int, key: str, value: Any, mono: bool = False, wrap: int = 460, fg: str = TEXT, bg: str = PANEL) -> tk.Label:
        tk.Label(
            parent,
            text=key,
            bg=bg,
            fg=MUTED,
            font=(self.font, 9),
            anchor="nw",
            justify="left",
            width=11,
        ).grid(row=row, column=0, sticky="nw", padx=(0, 10), pady=4)
        text = "—" if value is None or str(value).strip() == "" else str(value)
        lbl = tk.Label(
            parent,
            text=text,
            bg=bg,
            fg=fg,
            font=(self.mono, 9) if mono else (self.font, 9),
            anchor="w",
            justify="left",
            wraplength=wrap,
        )
        lbl.grid(row=row, column=1, sticky="ew", pady=4)
        return lbl

    def _hint(self, parent, text: str, bg: str = PANEL, wrap: int = 800, pady: int = 10) -> tk.Label:
        lbl = tk.Label(
            parent,
            text=text,
            bg=bg,
            fg=MUTED,
            font=(self.font, 9),
            anchor="w",
            justify="left",
            wraplength=wrap,
        )
        lbl.pack(fill="x", pady=pady)
        return lbl

    def _make_tree(
        self,
        parent,
        columns: list[str],
        headings: list[str],
        widths: list[int],
        height: int = 6,
        hscroll: bool = False,
        anchors: Optional[dict[str, str]] = None,
        stretch_col: Optional[str] = None,
    ) -> tuple[tk.Frame, ttk.Treeview]:
        wrap = tk.Frame(parent, bg=PANEL)
        tree = ttk.Treeview(wrap, columns=columns, show="headings", height=height, selectmode="browse")
        anchors = anchors or {}
        for col, heading, width in zip(columns, headings, widths):
            tree.heading(col, text=heading, anchor="w")
            tree.column(
                col,
                width=width,
                minwidth=min(46, width),
                anchor=anchors.get(col, "w"),
                stretch=(col == stretch_col),
            )
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        if hscroll:
            hsb = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
            tree.configure(xscrollcommand=hsb.set)
            hsb.grid(row=1, column=0, sticky="ew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        return wrap, tree

    def _set_status(self, text: str) -> None:
        self._base_status = text
        self.status_var.set(text)

    def _flash_status(self, text: str, ms: int = 3200) -> None:
        if self._status_restore_id is not None:
            try:
                self.after_cancel(self._status_restore_id)
            except Exception:
                pass
        self.status_var.set(text)

        def restore():
            self._status_restore_id = None
            self.status_var.set(self._base_status)

        self._status_restore_id = self.after(ms, restore)

    def _copy_text(self, text: str, label: str = "") -> None:
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update_idletasks()
            self._flash_status(f"已复制{('：' + label) if label else ''}")
        except tk.TclError:
            pass

    def _open_path(self, path: Optional[Path]) -> None:
        if not path or not Path(path).exists():
            messagebox.showinfo("路径不存在", f"路径不存在或已被清理：\n{path or '—'}", parent=self)
            return
        if not open_in_explorer(Path(path)):
            messagebox.showinfo("无法打开", f"无法调用系统文件管理器打开：\n{path}", parent=self)

    # ------------------------------------------------------------------
    # 欢迎 / 空状态 / 加载中
    # ------------------------------------------------------------------
    def _center_wrap(self):
        wrap = tk.Frame(self.right, bg=BG)
        wrap.place(relx=0.5, rely=0.47, anchor="center")
        return wrap

    def _show_welcome(self, error: str = "") -> None:
        self._clear_right()
        wrap = self._center_wrap()
        tk.Label(wrap, text="IC TEAM VIEWER", bg=BG, fg=ACCENT, font=(self.mono, 10, "bold")).pack()
        tk.Label(wrap, text="把每个 IC 团队的进展，摊开在一屏里", bg=BG, fg=TEXT, font=(self.font, 23, "bold")).pack(pady=(8, 8))
        tk.Label(
            wrap,
            text="读取 .ic-hub/registry.json 与各 team 运行目录中的 Markdown 记录（worktree 清理后回退到 Git 引用），\n"
            "以只读方式汇总工作流、轮次台账、关键事项、交付物与 Git 快照。",
            bg=BG,
            fg=MUTED,
            font=(self.font, 10),
            justify="center",
        ).pack(pady=(0, 16))
        if error:
            tk.Label(wrap, text=f"上次加载失败：{error}", bg="#fef2f2", fg="#b91c1c", font=(self.font, 9), padx=12, pady=6).pack(pady=(0, 12))

        feats = tk.Frame(wrap, bg=BG)
        feats.pack(pady=(0, 18))
        feat_defs = [
            ("工作流时间线", "Phase 0–3、H0 / G1 / G2 / H1 与合入状态，一眼看到卡在哪里。"),
            ("轮次与关键事项", "每个线程已用轮次 / 3、到期升级、Gate 结论与验收遗留条件。"),
            ("产出与 Git 快照", "交付文档 Markdown 预览、候选 C / 记录 D / merge SHA 与依赖锁定。"),
        ]
        for idx, (title, desc) in enumerate(feat_defs):
            card = tk.Frame(feats, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, width=236, height=118)
            card.grid(row=0, column=idx, padx=(0 if idx == 0 else 10, 0), sticky="nsew")
            card.grid_propagate(False)
            tk.Label(card, text=f"0{idx + 1}", bg=PANEL, fg="#bfdbfe", font=(self.mono, 14, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
            tk.Label(card, text=title, bg=PANEL, fg=TEXT, font=(self.font, 10, "bold")).pack(anchor="w", padx=14)
            tk.Label(card, text=desc, bg=PANEL, fg=MUTED, font=(self.font, 9), justify="left", wraplength=208).pack(anchor="w", padx=14, pady=(4, 8))

        actions = tk.Frame(wrap, bg=BG)
        actions.pack(pady=(0, 14))
        btn1 = self._flat_button(actions, "选择 Hub 目录…", self._choose_hub, kind="primary", padx=20, pady=9, size=10)
        btn1.pack(side="left", padx=(0, 10))
        btn2 = self._flat_button(actions, "生成演示数据", self._generate_demo, kind="secondary", padx=20, pady=9, size=10)
        btn2.pack(side="left")

        tk.Label(
            wrap,
            text="Hub 目录结构：.ic-hub/（registry.json、locks、archive） · worktrees/<team-id>/ · main-repo/ · local-repos/",
            bg=BG,
            fg=FAINT,
            font=(self.mono, 8),
        ).pack()

    def _show_empty_hub(self, message: str = "") -> None:
        self._clear_right()
        wrap = self._center_wrap()
        tk.Label(wrap, text="没有可展示的团队", bg=BG, fg=TEXT, font=(self.font, 21, "bold")).pack()
        path_text = str(self._hub.hub_root) if self._hub else "—"
        tk.Label(wrap, text=path_text, bg=BG, fg=MUTED, font=(self.mono, 9)).pack(pady=(8, 4))
        hint = message or (
            "未在该目录下发现 .ic-hub/registry.json、worktrees/<team-id>/ic-team/runs/<team-id>/ 或 main-repo/ic-team/runs/<team-id>/。\n"
            "请确认选择的是 Hub 根目录（包含 .ic-hub、worktrees、main-repo 的那一层），或先用“生成演示 Hub”体验。"
        )
        tk.Label(wrap, text=hint, bg=BG, fg=MUTED, font=(self.font, 10), justify="center").pack(pady=(4, 16))
        actions = tk.Frame(wrap, bg=BG)
        actions.pack()
        self._flat_button(actions, "重新选择 Hub…", self._choose_hub, kind="primary", padx=18, pady=8, size=10).pack(side="left", padx=(0, 10))
        self._flat_button(actions, "刷新", self._refresh, kind="secondary", padx=18, pady=8, size=10).pack(side="left", padx=(0, 10))
        self._flat_button(actions, "生成演示 Hub", self._generate_demo, kind="secondary", padx=18, pady=8, size=10).pack(side="left")

    def _show_no_match(self) -> None:
        self._clear_right()
        wrap = self._center_wrap()
        tk.Label(wrap, text="没有匹配的团队", bg=BG, fg=TEXT, font=(self.font, 19, "bold")).pack()
        tk.Label(wrap, text="调整搜索关键词或状态筛选，或者清空筛选查看全部团队。", bg=BG, fg=MUTED, font=(self.font, 10)).pack(pady=(8, 14))
        self._flat_button(wrap, "清空筛选", self._clear_filters, kind="primary", padx=18, pady=8, size=10).pack()

    def _show_loading(self, message: str) -> None:
        self._clear_right()
        wrap = self._center_wrap()
        tk.Label(wrap, text="IC", bg=ACCENT, fg="#ffffff", font=(self.mono, 16, "bold"), width=4, height=1, padx=8, pady=8).pack()
        tk.Label(wrap, text=message, bg=BG, fg=TEXT, font=(self.font, 15, "bold")).pack(pady=(14, 8))
        pb = ttk.Progressbar(wrap, mode="indeterminate", length=300, style="Accent.Horizontal.TProgressbar")
        pb.pack(pady=(0, 10))
        pb.start(12)
        tk.Label(
            wrap,
            text="正在解析 registry 与 Markdown 记录；首次加载或生成演示 Hub 可能需要几秒钟。",
            bg=BG,
            fg=MUTED,
            font=(self.font, 9),
        ).pack()

    # ------------------------------------------------------------------
    # 数据加载（后台线程 + 队列轮询）
    # ------------------------------------------------------------------
    def load_hub_async(self, path: Path) -> None:
        path = Path(path).expanduser()
        self._load_token += 1
        token = self._load_token
        self._loading = True
        self._load_started = time.time()
        self.hub_var.set(short_path(str(path), 62))
        self._show_loading("正在读取 Hub 数据…")
        self._set_status(f"正在加载：{path}")
        self.status_right_var.set("加载中…")
        threading.Thread(target=self._worker_load, args=(token, path), daemon=True).start()

    def generate_demo_async(self, target: Optional[Path] = None) -> None:
        if self._loading:
            self._flash_status("当前正在加载，请稍候再生成演示 Hub")
            return
        target = Path(target) if target else default_demo_hub()
        self._load_token += 1
        token = self._load_token
        self._loading = True
        self._load_started = time.time()
        self.hub_var.set(short_path(str(target), 62))
        self._show_loading("正在生成演示 Hub…")
        self._set_status(f"正在生成演示 Hub（真实 Git 仓库 + worktree）：{target}")
        self.status_right_var.set("生成演示数据中…")
        threading.Thread(target=self._worker_demo, args=(token, target), daemon=True).start()

    def _worker_load(self, token: int, path: Path) -> None:
        try:
            data = load_hub(path)
            self._queue.put(("hub", token, data, None, None))
        except Exception as exc:  # pragma: no cover - 防御
            self._queue.put(("error", token, None, None, f"{type(exc).__name__}: {exc}"))

    def _worker_demo(self, token: int, target: Path) -> None:
        try:
            hub = ensure_demo_hub(target)
            data = load_hub(hub)
            self._queue.put(("hub", token, data, str(hub), None))
        except Exception as exc:  # pragma: no cover - 防御
            self._queue.put(("error", token, None, None, f"生成演示 Hub 失败：{exc}"))

    def _poll_queue(self) -> None:
        if self._closing:
            return
        try:
            while True:
                kind, token, data, extra, err = self._queue.get_nowait()
                if token != self._load_token:
                    continue
                if kind == "hub":
                    self._on_hub_loaded(data, extra)
                else:
                    self._on_load_error(err or "未知错误")
        except queue.Empty:
            pass
        if not self._closing:
            self.after(80, self._poll_queue)

    def _on_hub_loaded(self, data: HubData, demo_path: Optional[str]) -> None:
        elapsed = max(0.0, time.time() - self._load_started)
        self._loading = False
        self._hub = data
        self._hub_path = Path(data.hub_root)
        self._selected_team_id = None
        self._rendered_team = None
        self.hub_var.set(short_path(str(data.hub_root), 62))
        extra = f" · 解析警告 {len(data.errors)}" if data.errors else ""
        self._set_status(f"Hub：{data.hub_root}   ·   团队 {len(data.teams)}   ·   锁 {len(data.locks)}{extra}")
        self.status_right_var.set(f"上次刷新 {datetime.now().strftime('%H:%M:%S')} · 耗时 {elapsed:.2f}s")
        if demo_path:
            self._flash_status(f"演示 Hub 已生成并加载：{demo_path}", 5000)
        elif data.errors:
            self._flash_status("部分团队解析失败：" + "；".join(data.errors)[:120], 5000)
        else:
            self._flash_status("Hub 已加载")
        self._suspend_filter = True
        self.search_var.set("")
        self._refresh_filter_options()
        self._suspend_filter = False
        self._update_stats()
        if not data.teams:
            self._filtered_ids = []
            self._render_sidebar_cards()
            self._show_empty_hub()
            return
        self._apply_filters()

    def _on_load_error(self, error: str) -> None:
        self._loading = False
        self.status_right_var.set("加载失败")
        self._flash_status(f"加载失败：{error}", 6000)
        messagebox.showerror("加载失败", f"无法加载 Hub：\n\n{error}", parent=self)
        if self._hub is not None:
            if self._selected_team_id:
                rec = self._team_by_id(self._selected_team_id)
                if rec:
                    self._rendered_team = rec.team_id
                    self._build_right_for_team(rec)
                    return
            self._show_empty_hub()
        else:
            self.hub_var.set("未选择 Hub")
            self._show_welcome(error)

    # ------------------------------------------------------------------
    # 筛选与侧栏
    # ------------------------------------------------------------------
    def _team_by_id(self, tid: Optional[str]) -> Optional[TeamRecord]:
        if not tid or self._hub is None:
            return None
        for rec in self._hub.teams:
            if rec.team_id == tid:
                return rec
        return None

    def _focus_search(self) -> None:
        try:
            self.search_entry.focus_set()
            self.search_entry.selection_range(0, "end")
        except tk.TclError:
            pass

    def _clear_search(self, _event=None):
        self.search_var.set("")
        return "break"

    def _clear_filters(self) -> None:
        self._suspend_filter = True
        self.search_var.set("")
        self.status_filter_var.set("全部状态")
        self._suspend_filter = False
        self._apply_filters()

    def _on_filter_changed(self, *_args) -> None:
        if self._suspend_filter:
            return
        if self._filter_after_id is not None:
            try:
                self.after_cancel(self._filter_after_id)
            except Exception:
                pass
        self._filter_after_id = self.after(130, self._apply_filters)

    def _refresh_filter_options(self) -> None:
        counts = Counter(rec.status for rec in (self._hub.teams if self._hub else []))
        labels = ["全部状态"]
        mapping: dict[str, Optional[str]] = {"全部状态": None}
        ordered = list(STATUS_FILTER_ORDER) + [k for k in sorted(counts) if k not in STATUS_FILTER_ORDER]
        for key in ordered:
            n = counts.get(key, 0)
            if not n:
                continue
            label = f"{STATUS_LABELS.get(key, key)} ({n})"
            labels.append(label)
            mapping[label] = key
        self._status_map = mapping
        self.status_combo.configure(values=labels)
        self.status_filter_var.set("全部状态")

    def _update_stats(self) -> None:
        teams = self._hub.teams if self._hub else []
        active_statuses = {"created", "active", "waiting_human", "ready_for_integration", "accepted"}
        values = {
            "total": len(teams),
            "active": sum(1 for r in teams if r.status in active_statuses),
            "attention": sum(1 for r in teams if r.high_attention_count > 0),
            "done": sum(1 for r in teams if r.status in ("merged", "closed")),
        }
        for key, var in self._stat_vars.items():
            var.set(str(values.get(key, 0)))

    def _apply_filters(self) -> None:
        self._filter_after_id = None
        if self._suspend_filter or self._loading or self._hub is None:
            return
        query = self.search_var.get().strip().lower()
        status_key = self._status_map.get(self.status_filter_var.get())
        matched: list[TeamRecord] = []
        for rec in self._hub.teams:
            if status_key and rec.status != status_key:
                continue
            if query:
                haystack = " ".join(
                    [
                        rec.team_id,
                        rec.title,
                        rec.requirement_id,
                        rec.requirement_title,
                        rec.branch,
                        rec.phase,
                        rec.gate,
                        rec.status_label,
                        rec.status,
                        rec.superseded_by or "",
                    ]
                ).lower()
                if query not in haystack:
                    continue
            matched.append(rec)
        matched.sort(key=lambda r: r.team_id, reverse=True)
        matched.sort(key=lambda r: SIDEBAR_STATUS_RANK.get(r.status, 9))
        self._filtered_ids = [r.team_id for r in matched]
        self._render_sidebar_cards()
        if self._selected_team_id not in self._filtered_ids:
            self._select_team(self._filtered_ids[0] if self._filtered_ids else None)

    def _render_sidebar_cards(self) -> None:
        sf = self.side_scroll
        try:
            pos = sf.canvas.yview()[0]
        except tk.TclError:
            pos = 0.0
        sf.clear()
        self._team_cards = {}
        inner = sf.inner
        inner.columnconfigure(0, weight=1)
        if self._hub is None:
            self.side_count_var.set("")
            return
        by_id = {r.team_id: r for r in self._hub.teams}
        teams = [by_id[tid] for tid in self._filtered_ids if tid in by_id]
        self.side_count_var.set(f"显示 {len(teams)} / {len(self._hub.teams)}")
        if not teams:
            tk.Label(
                inner,
                text="没有符合筛选条件的团队。\n试试修改搜索词或状态筛选。",
                bg=BG,
                fg=MUTED,
                font=(self.font, 9),
                justify="left",
                wraplength=300,
            ).grid(row=0, column=0, sticky="w", padx=6, pady=18)
            return
        for idx, rec in enumerate(teams):
            card = self._build_team_card(inner, rec)
            card.grid(row=idx, column=0, sticky="ew", pady=(0, 9))
            self._team_cards[rec.team_id] = card
        self.after_idle(lambda p=pos: self._restore_side_scroll(p))

    def _paint_team_card(self, card: tk.Frame, selected: bool) -> None:
        """只重绘侧栏单张卡片的选中配色，避免切换团队时整列重建。"""
        bg = "#eff6ff" if selected else PANEL
        border = ACCENT if selected else BORDER
        try:
            card.configure(highlightbackground=border, highlightcolor=border, highlightthickness=2 if selected else 1)
        except tk.TclError:
            return
        stack = [card]
        while stack:
            widget = stack.pop()
            if not getattr(widget, "_ic_keep_bg", False):
                try:
                    widget.configure(bg=bg)
                except tk.TclError:
                    pass
            stack.extend(widget.winfo_children())

    def _update_sidebar_selection(self, old_tid: Optional[str], new_tid: Optional[str]) -> None:
        for tid, selected in ((old_tid, False), (new_tid, True)):
            if not tid:
                continue
            card = self._team_cards.get(tid)
            if card is not None:
                self._paint_team_card(card, selected)

    def _restore_side_scroll(self, pos: float) -> None:
        try:
            self.side_scroll.inner.update_idletasks()
            bbox = self.side_scroll.canvas.bbox("all") or (0, 0, 0, 0)
            self.side_scroll.canvas.configure(scrollregion=bbox)
            self.side_scroll.canvas.yview_moveto(pos)
        except tk.TclError:
            pass

    def _build_team_card(self, parent, rec: TeamRecord) -> tk.Frame:
        selected = rec.team_id == self._selected_team_id
        bg = "#eff6ff" if selected else PANEL
        border = ACCENT if selected else BORDER
        card = tk.Frame(
            parent,
            bg=bg,
            highlightbackground=border,
            highlightcolor=border,
            highlightthickness=2 if selected else 1,
            bd=0,
        )
        card.columnconfigure(1, weight=1)
        bar = tk.Frame(card, bg=STATUS_COLORS.get(rec.status, "#64748b"), width=5, bd=0)
        bar.grid(row=0, column=0, rowspan=4, sticky="ns")
        bar._ic_keep_bg = True  # type: ignore[attr-defined]

        body = tk.Frame(card, bg=bg)
        body.grid(row=0, column=1, sticky="ew", padx=12, pady=9)
        body.columnconfigure(0, weight=1)

        top = tk.Frame(body, bg=bg)
        top.grid(row=0, column=0, sticky="ew")
        badge = tk.Label(
            top,
            text=rec.status_label,
            bg=STATUS_BG.get(rec.status, "#f1f5f9"),
            fg=STATUS_COLORS.get(rec.status, MUTED),
            font=(self.font, 8, "bold"),
            padx=8,
            pady=2,
        )
        badge.pack(side="right", padx=(8, 0))
        badge._ic_keep_bg = True  # type: ignore[attr-defined]
        title = tk.Label(
            top,
            text=short_text(rec.title, 28, rec.team_id),
            bg=bg,
            fg=TEXT,
            font=(self.font, 10, "bold"),
            anchor="w",
            justify="left",
        )
        title.pack(side="left", fill="x", expand=True)

        sub = tk.Label(
            body,
            text=f"{rec.team_id}  ·  {rec.requirement_id or '未关联需求'}",
            bg=bg,
            fg=MUTED,
            font=(self.mono, 8),
            anchor="w",
        )
        sub.grid(row=1, column=0, sticky="ew", pady=(3, 2))

        meta = tk.Frame(body, bg=bg)
        meta.grid(row=2, column=0, sticky="ew")
        right_text = ""
        if rec.high_attention_count > 0:
            right_text = f"需处理 {rec.high_attention_count}"
        elif rec.attention:
            right_text = f"关注 {len(rec.attention)}"
        if right_text:
            fg = "#dc2626" if rec.high_attention_count > 0 else "#0369a1"
            tk.Label(meta, text=right_text, bg=bg, fg=fg, font=(self.font, 8, "bold")).pack(side="right")
        rounds = rec.max_round_used
        tk.Label(meta, text=f"轮次 {rounds}/3", bg=bg, fg=FAINT, font=(self.mono, 8)).pack(side="right", padx=(0, 8))
        tk.Label(meta, text=rec.phase_gate, bg=bg, fg=SUBTEXT, font=(self.font, 9), anchor="w").pack(side="left")

        footer_bits: list[str] = []
        if rec.updated_at:
            footer_bits.append(rec.updated_at.replace("T", " ")[:16])
        if rec.termination:
            footer_bits.append(f"处置 {rec.termination.get('disposition') or 'archive'}")
        if rec.superseded_by:
            footer_bits.append(f"→ {rec.superseded_by}")
        if rec.merged_main_sha:
            footer_bits.append("已合入 main")
        if footer_bits:
            tk.Label(body, text="  ·  ".join(footer_bits), bg=bg, fg=FAINT, font=(self.font, 8), anchor="w").grid(
                row=3, column=0, sticky="ew", pady=(3, 0)
            )

        bind_click_recursive(card, lambda tid=rec.team_id: self._select_team(tid))
        return card

    def _select_team(self, tid: Optional[str]) -> None:
        if self._hub is None:
            return
        if tid is not None and tid == self._selected_team_id and self._rendered_team == tid:
            return
        old_tid = self._selected_team_id
        self._selected_team_id = tid
        self._rendered_team = tid
        if old_tid != tid:
            self._update_sidebar_selection(old_tid, tid)
        if tid is None:
            self._show_no_match()
            return
        rec = self._team_by_id(tid)
        if rec is None:
            self._show_no_match()
            return
        self._build_right_for_team(rec)

    def _refresh(self) -> None:
        if self._loading:
            self._flash_status("正在加载中，请稍候…")
            return
        target = self._hub_path
        if target is None:
            self._flash_status("请先选择 Hub 目录或生成演示 Hub")
            return
        self.load_hub_async(target)

    def _choose_hub(self) -> None:
        if self._loading:
            self._flash_status("正在加载中，请稍候…")
            return
        initial = str(self._hub_path) if self._hub_path else (str(Path.home()) if Path.home().exists() else os.getcwd())
        chosen = filedialog.askdirectory(parent=self, title="选择 IC Hub 根目录", initialdir=initial, mustexist=True)
        if chosen:
            self.load_hub_async(Path(chosen))

    def _generate_demo(self) -> None:
        self.generate_demo_async()

    # ------------------------------------------------------------------
    # 右侧团队视图与页签
    # ------------------------------------------------------------------
    def _build_right_for_team(self, rec: TeamRecord) -> None:
        # 按 team 缓存已构建的右侧面板（LRU），切换回访问过的团队时不重建控件与预览。
        self._save_active_panel_state()
        if self._visible_panel is not None:
            try:
                self._visible_panel.pack_forget()
            except tk.TclError:
                pass
            self._visible_panel = None

        tid = rec.team_id
        state = self._panel_states.get(tid)
        if state is not None:
            frame = state.get("frame")
            if frame is not None and frame.winfo_exists():
                self._panel_states.move_to_end(tid)
                self._restore_panel_state(state)
                self._visible_panel = frame
                self._active_panel_state = state
                frame.pack(fill="both", expand=True)
                return
            self._panel_states.pop(tid, None)

        self._thread_all = False
        self._active_panel_state = None
        self._tab_buttons = {}
        self._tab_frames = {}
        self._tab_builders = {}
        self._tab_content = None
        self._tab_rec = rec
        self._active_tab_key = None
        panel = tk.Frame(self.right, bg=BG)
        self._visible_panel = panel
        self._active_panel_state = {
            "frame": panel,
            "tab_buttons": self._tab_buttons,
            "tab_frames": self._tab_frames,
            "tab_builders": self._tab_builders,
            "tab_content": self._tab_content,
            "tab_rec": rec,
            "active_tab_key": self._active_tab_key,
            "current_tab": self._current_tab,
        }
        self._panel_states[tid] = self._active_panel_state
        panel.pack(fill="both", expand=True)
        self._build_team_header(panel, rec)
        self._build_tabbar(panel, rec)
        content = tk.Frame(panel, bg=BG)
        content.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        content.rowconfigure(0, weight=1)
        content.columnconfigure(0, weight=1)
        self._tab_content = content
        self._tab_rec = rec
        self._tab_builders = {
            "overview": self._tab_overview,
            "workflow": self._tab_workflow,
            "threads": self._tab_threads,
            "attention": self._tab_attention,
            "files": self._tab_files,
            "git": self._tab_git,
            "records": self._tab_records,
        }
        self._tab_frames = {}
        # 只在首次打开某页签时才构建其控件与 Markdown 预览，避免切换团队时一次性构建 7 个页签。
        target = self._current_tab if self._current_tab in self._tab_builders else "overview"
        self._select_tab(target)
        self._save_active_panel_state()
        self._trim_panel_cache()

    def _build_team_header(self, parent, rec: TeamRecord) -> None:
        header = tk.Frame(parent, bg=BG)
        header.pack(fill="x", padx=18, pady=(15, 8))
        header.columnconfigure(0, weight=1)

        left = tk.Frame(header, bg=BG)
        left.grid(row=0, column=0, sticky="ew")

        chips = tk.Frame(left, bg=BG)
        chips.pack(anchor="w")
        if rec.requirement_id:
            self._badge(chips, rec.requirement_id, "#3730a3", "#e0e7ff", size=8).pack(side="left", padx=(0, 6))
        self._badge(
            chips,
            rec.status_label,
            STATUS_COLORS.get(rec.status, MUTED),
            STATUS_BG.get(rec.status, "#f1f5f9"),
            size=8,
        ).pack(side="left", padx=(0, 6))
        if rec.archived or rec.source == "archive":
            self._badge(chips, "归档快照", "#6d28d9", "#ede9fe", size=8).pack(side="left", padx=(0, 6))
        if rec.source in ("worktree", "main") and rec.run_source is None:
            self._badge(chips, "仅发现工作区", "#475569", "#e2e8f0", size=8).pack(side="left", padx=(0, 6))
        if rec.termination:
            self._badge(
                chips,
                f"终止处置 {rec.termination.get('disposition') or 'archive'}",
                "#4b5563",
                "#f3f4f6",
                size=8,
            ).pack(side="left", padx=(0, 6))
        if rec.superseded_by:
            self._badge(chips, f"被 {rec.superseded_by} 取代", "#6d28d9", "#ede9fe", size=8).pack(side="left", padx=(0, 6))

        tk.Label(
            left,
            text=rec.title,
            bg=BG,
            fg=TEXT,
            font=(self.font, 19, "bold"),
            anchor="w",
            justify="left",
            wraplength=720,
        ).pack(anchor="w", pady=(7, 2))

        origin_label = {
            "worktree": "worktree 运行记录",
            "main": "main 运行记录",
            "git": "Git 引用读取",
            "none": "未找到运行记录",
        }.get(rec.run_origin, rec.run_origin)
        sub_parts = [rec.team_id, rec.branch or "无分支", rec.phase_gate, origin_label]
        if rec.updated_at:
            sub_parts.append(rec.updated_at.replace("T", " ")[:16])
        tk.Label(
            left,
            text="   ·   ".join(sub_parts),
            bg=BG,
            fg=MUTED,
            font=(self.font, 9),
            anchor="w",
            justify="left",
            wraplength=760,
        ).pack(anchor="w")

        actions = tk.Frame(header, bg=BG)
        actions.grid(row=0, column=1, sticky="ne", padx=(12, 0))
        self._flat_button(actions, "复制 Team ID", lambda: self._copy_text(rec.team_id, f"Team ID {rec.team_id}")).pack(anchor="e", pady=(0, 5))
        if rec.run_dir and rec.run_dir.is_dir():
            self._flat_button(actions, "打开运行目录", lambda p=rec.run_dir: self._open_path(p)).pack(anchor="e", pady=(0, 5))
        wt_path = Path(rec.worktree) if rec.worktree else None
        if wt_path and wt_path.is_dir():
            self._flat_button(actions, "打开 worktree", lambda p=wt_path: self._open_path(p), kind="primary").pack(anchor="e", pady=(0, 5))

    def _build_tabbar(self, parent, rec: TeamRecord) -> None:
        bar = tk.Frame(parent, bg=BG)
        bar.pack(fill="x", padx=18, pady=(0, 10))
        self._tab_buttons = {}
        for key, label in TABS:
            text = label
            if key == "attention" and rec.attention:
                text = f"{label} {len(rec.attention)}"
            elif key == "threads" and rec.threads:
                text = f"{label} {len(rec.threads)}"
            elif key == "files" and rec.files:
                text = f"{label} {len(rec.files)}"
            btn = tk.Button(
                bar,
                text=text,
                command=lambda k=key: self._select_tab(k),
                relief="flat",
                bd=0,
                highlightthickness=0,
                padx=14,
                pady=7,
                font=(self.font, 9),
                cursor="hand2",
                bg="#e8edf5",
                fg="#475569",
                activebackground="#dbeafe",
                activeforeground=ACCENT_DARK,
            )
            btn.pack(side="left", padx=(0, 4))
            self._tab_buttons[key] = btn

    def _select_tab(self, key: str) -> None:
        if key not in self._tab_builders:
            key = "overview"
        if key not in self._tab_builders:
            return
        old_key = self._active_tab_key
        self._current_tab = key
        self._active_tab_key = key
        for k in {old_key, key}:
            if k is None or k not in self._tab_buttons:
                continue
            btn = self._tab_buttons[k]
            selected = k == key
            btn.configure(
                bg=ACCENT if selected else "#e8edf5",
                fg="#ffffff" if selected else "#475569",
                font=(self.font, 9, "bold" if selected else "normal"),
                activebackground=ACCENT_DARK if selected else "#dbeafe",
                activeforeground="#ffffff" if selected else ACCENT_DARK,
            )

        if old_key and old_key != key:
            old_frame = self._tab_frames.get(old_key)
            if old_frame is not None:
                old_frame.grid_remove()

        frame = self._tab_frames.get(key)
        if frame is None:
            frame = tk.Frame(self._tab_content, bg=BG)
            self._tab_frames[key] = frame
            builder = self._tab_builders[key]
            rec = self._tab_rec
            try:
                builder(frame, rec)
            except Exception as exc:  # pragma: no cover - 防御：单页签失败不影响其他页签
                tk.Label(
                    frame,
                    text=f"该页签渲染失败：{type(exc).__name__}: {exc}",
                    bg=BG,
                    fg="#b91c1c",
                    font=(self.font, 10),
                    justify="left",
                    wraplength=760,
                ).pack(anchor="nw", padx=8, pady=20)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.tkraise()
        if self._active_panel_state is not None:
            self._active_panel_state["active_tab_key"] = key
            self._active_panel_state["current_tab"] = key

    # ------------------------------------------------------------------
    # 鼠标滚轮与退出
    # ------------------------------------------------------------------
    def _on_mousewheel(self, event) -> None:
        try:
            widget = self.winfo_containing(self.winfo_pointerx(), self.winfo_pointery())
        except Exception:
            return
        if widget is None:
            return
        # Text / Treeview 自己处理滚动，避免双重滚动
        if isinstance(widget, (tk.Text, ttk.Treeview, ttk.Combobox)):
            return
        w = widget
        canvas = None
        while w is not None:
            if isinstance(w, tk.Canvas):
                canvas = w
                break
            w = getattr(w, "master", None)
        if canvas is None:
            return
        if getattr(event, "num", None) == 4:
            delta = -1
        elif getattr(event, "num", None) == 5:
            delta = 1
        else:
            delta = -1 if getattr(event, "delta", 0) > 0 else 1
        try:
            canvas.yview_scroll(delta * 3, "units")
        except tk.TclError:
            pass

    def _on_close(self) -> None:
        self._closing = True
        try:
            self.destroy()
        except tk.TclError:
            pass
