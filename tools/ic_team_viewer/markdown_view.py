"""轻量 Markdown 渲染控件（基于 tk.Text），用于预览运行记录。"""
from __future__ import annotations

import re
import tkinter as tk
import unicodedata
from tkinter import font as tkfont

from .model import split_table_row, strip_md

# 预编译 Markdown 行级/内联正则，避免每次渲染重复编译。
_TABLE_SEP_RE = re.compile(r":?-{2,}:?")
_HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")
_HR_RE = re.compile(r"^\s*([-*_])\1{2,}\s*$")
_QUOTE_RE = re.compile(r"^\s*>\s?(.*)$")
_UL_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
_OL_RE = re.compile(r"^(\s*)(\d+[.)])\s+(.*)$")
_INLINE_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def disp_width(text: str) -> int:
    width = 0
    for ch in text:
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def fit_cell(text: str, width: int) -> str:
    if disp_width(text) <= width:
        return text
    out = []
    used = 0
    for ch in text:
        w = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if used + w > width - 1:
            break
        out.append(ch)
        used += w
    return "".join(out) + "…"


def pad_cell(text: str, width: int) -> str:
    return text + " " * max(0, width - disp_width(text))


class MarkdownText(tk.Text):
    def __init__(self, master, **kwargs):
        defaults = dict(
            wrap="word",
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            padx=16,
            pady=12,
            bg="#ffffff",
            fg="#1f2937",
            insertbackground="#1f2937",
            selectbackground="#bfdbfe",
            selectforeground="#111827",
        )
        defaults.update(kwargs)
        super().__init__(master, **defaults)
        self._setup_tags()
        self.configure(state="disabled")

    def _setup_tags(self) -> None:
        base = tkfont.nametofont("TkDefaultFont").actual()
        family = base.get("family", "Microsoft YaHei UI")
        size = int(base.get("size", 10))
        try:
            mono = tkfont.nametofont("TkFixedFont").actual().get("family", "Courier New")
        except tk.TclError:
            mono = "Courier New"
        self.tag_configure("h1", font=(family, size + 6, "bold"), foreground="#111827", spacing1=10, spacing3=6)
        self.tag_configure("h2", font=(family, size + 3, "bold"), foreground="#1f2937", spacing1=14, spacing3=4)
        self.tag_configure("h3", font=(family, size + 1, "bold"), foreground="#374151", spacing1=10, spacing3=3)
        self.tag_configure("h4", font=(family, size, "bold"), foreground="#4b5563", spacing1=8, spacing3=2)
        self.tag_configure("bold", font=(family, size, "bold"))
        self.tag_configure("code", font=(mono, max(9, size)), background="#f3f4f6", foreground="#b91c1c")
        self.tag_configure("code_block", font=(mono, max(9, size)), background="#f8fafc", foreground="#1f2937")
        self.tag_configure("table", font=(mono, max(9, size - 1)), foreground="#1f2937", spacing1=0, spacing3=0)
        self.tag_configure("table_header", font=(mono, max(9, size - 1), "bold"), foreground="#111827", spacing1=0, spacing3=0)
        self.tag_configure("table_sep", font=(mono, max(9, size - 1)), foreground="#9ca3af", spacing1=0, spacing3=0)
        self.tag_configure("quote", foreground="#6b7280", lmargin1=18, lmargin2=18, font=(family, size, "italic"))
        self.tag_configure("bullet", lmargin1=18, lmargin2=34)
        self.tag_configure("hr", foreground="#d1d5db")
        self.tag_configure("muted", foreground="#6b7280")

    # ------------------------------------------------------------------ API
    def set_markdown(self, text: str) -> None:
        self.configure(state="normal")
        self.delete("1.0", "end")
        self._render(text or "")
        self.configure(state="disabled")
        self.yview_moveto(0.0)

    def set_plain(self, text: str, mono: bool = False) -> None:
        self.configure(state="normal")
        self.delete("1.0", "end")
        if mono:
            self.insert("end", text or "", "code_block")
        else:
            self.insert("end", text or "")
        self.configure(state="disabled")
        self.yview_moveto(0.0)

    def set_message(self, text: str) -> None:
        self.configure(state="normal")
        self.delete("1.0", "end")
        self.insert("end", text, "muted")
        self.configure(state="disabled")

    # -------------------------------------------------------------- 渲染
    def _render(self, text: str) -> None:
        lines = text.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            # 表格
            if line.strip().startswith("|") and i + 1 < len(lines):
                sep_cells = split_table_row(lines[i + 1]) if "|" in lines[i + 1] else []
                if sep_cells and all(_TABLE_SEP_RE.fullmatch(c.replace(" ", "")) for c in sep_cells):
                    block = [line, lines[i + 1]]
                    j = i + 2
                    while j < len(lines) and lines[j].strip().startswith("|"):
                        block.append(lines[j])
                        j += 1
                    self._render_table(block)
                    i = j
                    continue
            # 标题
            m = _HEADING_RE.match(line)
            if m:
                level = len(m.group(1))
                tag = f"h{level}"
                self.insert("end", strip_md(m.group(2)) + "\n", tag)
                i += 1
                continue
            # 分隔线
            if _HR_RE.match(line):
                self.insert("end", "─" * 60 + "\n", "hr")
                i += 1
                continue
            # 引用
            m = _QUOTE_RE.match(line)
            if m:
                self.insert("end", "▎ ", "quote")
                self._insert_inline(m.group(1), "quote")
                self.insert("end", "\n")
                i += 1
                continue
            # 无序列表
            m = _UL_RE.match(line)
            if m:
                indent = m.group(1)
                self.insert("end", indent + "• ", "bullet")
                self._insert_inline(m.group(2), "bullet")
                self.insert("end", "\n")
                i += 1
                continue
            # 有序列表
            m = _OL_RE.match(line)
            if m:
                self.insert("end", m.group(1) + m.group(2) + " ", "bullet")
                self._insert_inline(m.group(3), "bullet")
                self.insert("end", "\n")
                i += 1
                continue
            # 空行
            if not line.strip():
                self.insert("end", "\n")
                i += 1
                continue
            # 普通段落
            self._insert_inline(line)
            self.insert("end", "\n")
            i += 1

    def _render_table(self, block: list[str]) -> None:
        rows: list[list[str]] = []
        for idx, raw in enumerate(block):
            if idx == 1:
                continue
            cells = [strip_md(c) for c in split_table_row(raw)]
            rows.append(cells)
        if not rows:
            return
        ncols = max(len(r) for r in rows)
        for r in rows:
            if len(r) < ncols:
                r.extend([""] * (ncols - len(r)))
        widths = []
        for c in range(ncols):
            w = max(disp_width(r[c]) for r in rows)
            widths.append(min(max(w, 3), 38))
        header = rows[0]
        body = rows[1:]
        self.insert("end", self._fmt_row(header, widths) + "\n", "table_header")
        self.insert("end", "├─" + "─┼─".join("─" * w for w in widths) + "─┤\n", "table_sep")
        for row in body:
            self.insert("end", self._fmt_row(row, widths) + "\n", "table")
        self.insert("end", "\n")

    @staticmethod
    def _fmt_row(row: list[str], widths: list[int]) -> str:
        cells = [pad_cell(fit_cell(row[i], widths[i]), widths[i]) for i in range(len(widths))]
        return "│ " + " │ ".join(cells) + " │"

    def _insert_inline(self, text: str, base_tag: str | None = None) -> None:
        pos = 0
        for m in _INLINE_RE.finditer(text):
            if m.start() > pos:
                self._insert_plain(text[pos:m.start()], base_tag)
            token = m.group(0)
            if token.startswith("**") and token.endswith("**"):
                tags = ["bold"] + ([base_tag] if base_tag else [])
                self.insert("end", token[2:-2], tuple(tags))
            elif token.startswith("`") and token.endswith("`"):
                tags = ["code"] + ([base_tag] if base_tag else [])
                self.insert("end", token[1:-1], tuple(tags))
            else:
                lm = _LINK_RE.match(token)
                if lm:
                    self._insert_plain(lm.group(1), base_tag)
                    self.insert("end", f" ({lm.group(2)})", "muted")
                else:
                    self._insert_plain(token, base_tag)
            pos = m.end()
        if pos < len(text):
            self._insert_plain(text[pos:], base_tag)

    def _insert_plain(self, text: str, base_tag: str | None = None) -> None:
        if base_tag:
            self.insert("end", text, base_tag)
        else:
            self.insert("end", text)
