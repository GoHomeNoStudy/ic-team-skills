"""主题常量与可复用的小控件。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import tkinter as tk
from tkinter import ttk

# ---------------------------------------------------------------------------
# 颜色与映射
# ---------------------------------------------------------------------------

BG = "#f3f5f9"
PANEL = "#ffffff"
BORDER = "#e2e8f0"
TEXT = "#0f172a"
SUBTEXT = "#334155"
MUTED = "#64748b"
FAINT = "#94a3b8"
ACCENT = "#2563eb"
ACCENT_DARK = "#1d4ed8"
ACCENT_SOFT = "#eff6ff"
TOP_BG = "#0f172a"
TOP_MUTED = "#94a3b8"

SEVERITY_COLORS = {
    "high": ("#dc2626", "#fee2e2"),
    "medium": ("#c2410c", "#ffedd5"),
    "low": ("#0369a1", "#e0f2fe"),
    "info": ("#475569", "#e2e8f0"),
}

STAGE_VISUALS = {
    "done": ("#16a34a", "#16a34a", "#ffffff", "✓"),
    "current": (ACCENT, ACCENT, "#ffffff", "●"),
    "blocked": ("#d97706", "#d97706", "#ffffff", "!"),
    "pending": ("#ffffff", "#cbd5e1", "#94a3b8", ""),
    "terminated": ("#6b7280", "#6b7280", "#ffffff", "×"),
    "superseded": ("#7c3aed", "#7c3aed", "#ffffff", "↺"),
    "skipped": ("#f1f5f9", "#cbd5e1", "#94a3b8", "–"),
}

STAGE_BADGE_COLORS = {
    "done": ("#dcfce7", "#15803d"),
    "current": ("#dbeafe", "#1d4ed8"),
    "blocked": ("#ffedd5", "#c2410c"),
    "pending": ("#f1f5f9", "#64748b"),
    "terminated": ("#f3f4f6", "#4b5563"),
    "superseded": ("#ede9fe", "#6d28d9"),
    "skipped": ("#f8fafc", "#94a3b8"),
}

THREAD_STATUS_LABELS = {
    "active": "进行中",
    "waiting": "等待中",
    "closed": "已关闭",
    "escalated": "已升级",
    "terminated": "已终止",
    "superseded": "已取代",
    "done": "已完成",
}

RUN_ORIGIN_LABELS = {
    "worktree": "worktree 运行目录",
    "main": "main 仓库运行目录",
    "git": "Git 引用（worktree 已清理）",
    "none": "未找到运行记录",
}

TABS = [
    ("overview", "总览"),
    ("workflow", "工作流"),
    ("threads", "轮次台账"),
    ("attention", "关键事项"),
    ("files", "交付物"),
    ("git", "Git 与依赖"),
    ("records", "原始记录"),
]

STATUS_FILTER_ORDER = [
    "waiting_human",
    "ready_for_integration",
    "accepted",
    "active",
    "created",
    "merged",
    "closed",
    "terminated",
    "superseded",
    "unknown",
]

SIDEBAR_STATUS_RANK = {
    "waiting_human": 0,
    "ready_for_integration": 1,
    "accepted": 2,
    "active": 3,
    "created": 4,
    "merged": 5,
    "closed": 6,
    "terminated": 7,
    "superseded": 8,
    "unknown": 9,
}


# ---------------------------------------------------------------------------
# 格式化
# ---------------------------------------------------------------------------

def fmt_size(size: Optional[int]) -> str:
    if size is None:
        return "—"
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def fmt_timestamp(value: Optional[float]) -> str:
    if not value:
        return "—"
    try:
        return datetime.fromtimestamp(value).strftime("%Y-%m-%d %H:%M:%S")
    except (OSError, OverflowError, ValueError):
        return "—"


def short_text(text: Optional[str], limit: int = 60, default: str = "—") -> str:
    raw = (text or "").strip()
    if not raw:
        return default
    raw = raw.replace("\n", " ")
    if len(raw) <= limit:
        return raw
    return raw[: max(1, limit - 1)] + "…"


def short_path(path: Optional[str], limit: int = 56) -> str:
    if not path:
        return "—"
    p = str(path)
    if len(p) <= limit:
        return p
    tail = p[-(limit - 3):]
    return "…" + tail


def thread_status_label(status: str) -> str:
    s = (status or "").strip()
    if not s:
        return "—"
    return THREAD_STATUS_LABELS.get(s.lower(), s)


def decision_colors(text: str) -> tuple[str, str]:
    """返回 (fg, bg)。"""
    t = (text or "").lower()
    if any(x in t for x in ("reject", "拒绝", "fail", "失败", "不接受")):
        return "#b91c1c", "#fee2e2"
    if any(x in t for x in ("conditional", "带条件", "with conditions")):
        return "#c2410c", "#ffedd5"
    if any(x in t for x in ("deferred", "待定", "pending", "等待")):
        return "#a16207", "#fef9c3"
    if any(x in t for x in ("approve", "accept", "frozen", "ready", "merged", "批准", "接受", "冻结", "通过", "合入", "满足")):
        return "#15803d", "#dcfce7"
    return "#475569", "#e2e8f0"


# ---------------------------------------------------------------------------
# 控件
# ---------------------------------------------------------------------------

class Card(tk.Frame):
    """带细边框与内边距的白色卡片；内容放入 ``card.body``。"""

    def __init__(
        self,
        master,
        padx: int = 16,
        pady: int = 14,
        bg: str = PANEL,
        border: str = BORDER,
        **kwargs,
    ):
        kwargs.setdefault("highlightthickness", 1)
        kwargs.setdefault("highlightbackground", border)
        kwargs.setdefault("highlightcolor", border)
        kwargs.setdefault("bd", 0)
        super().__init__(master, bg=bg, **kwargs)
        self.bg = bg
        self.body = tk.Frame(self, bg=bg)
        self.body.pack(fill="both", expand=True, padx=padx, pady=pady)


class ScrollFrame(tk.Frame):
    """Canvas + 内部 Frame 的纵向滚动容器；内容放入 ``inner``。"""

    def __init__(self, master, bg: str = BG, **kwargs):
        super().__init__(master, bg=bg, **kwargs)
        self.bg = bg
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vsb.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

    def _on_inner_configure(self, _event=None) -> None:
        bbox = self.canvas.bbox("all") or (0, 0, 0, 0)
        self.canvas.configure(scrollregion=bbox)

    def _on_canvas_configure(self, event) -> None:
        self.canvas.itemconfigure(self._win, width=event.width)

    def clear(self) -> None:
        for child in self.inner.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0.0)

    def scroll_to_top(self) -> None:
        self.canvas.yview_moveto(0.0)


def bind_click_recursive(widget: tk.Misc, callback: Callable[[], None]) -> None:
    """让整个卡片及其子控件都可点击，并设置手型光标。"""

    def handler(_event=None):
        callback()

    def apply(w: tk.Misc) -> None:
        try:
            w.bind("<Button-1>", handler, add="+")
        except tk.TclError:
            pass
        try:
            w.configure(cursor="hand2")
        except tk.TclError:
            pass
        for child in w.winfo_children():
            apply(child)

    apply(widget)


def open_in_explorer(path: Path) -> bool:
    """在系统文件管理器中打开路径；成功返回 True。"""
    import os
    import subprocess
    import sys

    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return True
    except Exception:
        return False
