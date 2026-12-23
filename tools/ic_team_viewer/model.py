"""数据模型与解析层：读取 .ic-hub registry、team worktree / Git 引用中的运行记录。"""
from __future__ import annotations

import json
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

STATUS_LABELS = {
    "created": "已创建",
    "active": "进行中",
    "waiting_human": "等待人工",
    "ready_for_integration": "待验收",
    "accepted": "已接受",
    "merged": "已合入",
    "closed": "已关闭",
    "terminated": "已终止",
    "superseded": "已被取代",
    "unknown": "未知",
}

STATUS_COLORS = {
    "created": "#64748b",
    "active": "#2563eb",
    "waiting_human": "#d97706",
    "ready_for_integration": "#0d9488",
    "accepted": "#16a34a",
    "merged": "#15803d",
    "closed": "#15803d",
    "terminated": "#6b7280",
    "superseded": "#7c3aed",
    "unknown": "#64748b",
}

STATUS_BG = {
    "created": "#f1f5f9",
    "active": "#eff6ff",
    "waiting_human": "#fff7ed",
    "ready_for_integration": "#ecfeff",
    "accepted": "#f0fdf4",
    "merged": "#f0fdf4",
    "closed": "#f0fdf4",
    "terminated": "#f3f4f6",
    "superseded": "#f5f3ff",
    "unknown": "#f8fafc",
}

STAGE_DEFS = [
    ("workspace", "工作区建立"),
    ("phase0", "Phase 0 需求澄清"),
    ("h0", "H0 需求基线"),
    ("phase1", "Phase 1 架构与评审"),
    ("g1", "G1 架构冻结"),
    ("phase2", "Phase 2 设计/验证/评审"),
    ("g2", "G2 交付就绪"),
    ("phase3", "Phase 3 最终验收"),
    ("h1", "H1 最终验收"),
    ("merged", "合入 main"),
]

STAGE_STATUS_LABELS = {
    "done": "已完成",
    "current": "进行中",
    "blocked": "等待/阻塞",
    "pending": "未开始",
    "terminated": "已终止",
    "superseded": "已取代",
    "skipped": "跳过",
}

SEVERITY_LABELS = {"high": "高", "medium": "中", "low": "低", "info": "信息"}
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}

CATEGORY_LABELS = {
    "manifest": "清单",
    "requirements": "需求",
    "architecture": "架构",
    "tasks": "任务",
    "deliveries": "交付",
    "acceptance": "验收",
    "logs": "记录",
    "patches": "补丁",
    "other": "其他",
}


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass
class FileInfo:
    rel_path: str
    size: Optional[int]
    mtime: Optional[float]
    category: str
    source: str  # disk / git
    path: Optional[Path] = None


@dataclass
class GitInfo:
    available: bool = False
    repo: str = ""
    branch: str = ""
    head_sha: str = ""
    main_sha: str = ""
    tags: list[str] = field(default_factory=list)
    dirty: list[str] = field(default_factory=list)
    recent_commits: list[dict] = field(default_factory=list)
    changed_files: list[dict] = field(default_factory=list)
    error: str = ""


@dataclass
class StageInfo:
    key: str
    label: str
    status: str
    detail: str = ""


@dataclass
class AttentionItem:
    severity: str
    category: str
    title: str
    detail: str = ""


@dataclass
class HubData:
    hub_root: Path
    main_repo: Optional[Path]
    worktree_root: Path
    config: dict
    teams: list["TeamRecord"]
    locks: list[dict]
    errors: list[str]
    loaded_at: float


# ---------------------------------------------------------------------------
# 运行记录来源（磁盘目录 / Git 引用）
# ---------------------------------------------------------------------------

class RunSource:
    kind: str = "none"

    def list_files(self) -> list[FileInfo]:
        raise NotImplementedError

    def read_bytes(self, rel_path: str) -> Optional[bytes]:
        raise NotImplementedError

    def read_text(self, rel_path: str) -> Optional[str]:
        data = self.read_bytes(rel_path)
        if data is None:
            return None
        if b"\x00" in data[:2048]:
            return None
        return data.decode("utf-8", errors="replace")


class DiskRunSource(RunSource):
    kind = "disk"

    def __init__(self, run_dir: Path):
        self.run_dir = run_dir

    def list_files(self) -> list[FileInfo]:
        files: list[FileInfo] = []
        if not self.run_dir.is_dir():
            return files
        for p in sorted(self.run_dir.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(self.run_dir).as_posix()
            try:
                st = p.stat()
                size: Optional[int] = st.st_size
                mtime: Optional[float] = st.st_mtime
            except OSError:
                size = None
                mtime = None
            files.append(FileInfo(rel, size, mtime, categorize(rel), "disk", p))
        return files

    def read_bytes(self, rel_path: str) -> Optional[bytes]:
        p = self.run_dir / rel_path
        try:
            if p.stat().st_size > 5 * 1024 * 1024:
                return None
            return p.read_bytes()
        except OSError:
            return None


class GitRunSource(RunSource):
    kind = "git"

    def __init__(self, repo: Path, ref: str, prefix: str):
        self.repo = repo
        self.ref = ref
        self.prefix = prefix.rstrip("/")
        self._files: Optional[list[FileInfo]] = None
        self._cache: dict[str, Optional[bytes]] = {}

    def list_files(self) -> list[FileInfo]:
        if self._files is not None:
            return self._files
        files: list[FileInfo] = []
        code, out, _ = run_git(
            self.repo,
            ["-c", "core.quotepath=false", "ls-tree", "-r", "-l", self.ref, "--", self.prefix],
            timeout=10,
        )
        if code == 0:
            for line in out.splitlines():
                if "\t" not in line:
                    continue
                meta, path = line.split("\t", 1)
                parts = meta.split()
                size: Optional[int] = None
                if len(parts) >= 4 and parts[3].isdigit():
                    size = int(parts[3])
                if path.startswith(self.prefix + "/"):
                    rel = path[len(self.prefix) + 1:]
                else:
                    rel = path
                files.append(FileInfo(rel, size, None, categorize(rel), "git", None))
        self._files = sorted(files, key=lambda f: f.rel_path)
        return self._files

    def read_bytes(self, rel_path: str) -> Optional[bytes]:
        if rel_path in self._cache:
            return self._cache[rel_path]
        full = f"{self.prefix}/{rel_path}"
        try:
            p = subprocess.run(
                ["git", "-C", str(self.repo), "show", f"{self.ref}:{full}"],
                capture_output=True,
                timeout=10,
            )
            data = p.stdout if p.returncode == 0 else None
        except Exception:
            data = None
        self._cache[rel_path] = data
        return data


def categorize(rel_path: str) -> str:
    rel = rel_path.replace("\\", "/")
    name = rel.rsplit("/", 1)[-1].lower()
    if name == "run-manifest.md":
        return "manifest"
    if rel.startswith("requirements/"):
        return "requirements"
    if rel.startswith("architecture/"):
        return "architecture"
    if rel.startswith("tasks/"):
        return "tasks"
    if rel.startswith("deliveries/"):
        return "deliveries"
    if rel.startswith("acceptance/"):
        return "acceptance"
    if rel.startswith("logs/"):
        return "logs"
    if rel.startswith("patches/"):
        return "patches"
    return "other"


# ---------------------------------------------------------------------------
# TeamRecord
# ---------------------------------------------------------------------------

@dataclass
class TeamRecord:
    team_id: str
    source: str = "registry"
    requirement_id: str = ""
    requirement_title: str = ""
    status: str = "unknown"
    phase: str = ""
    gate: str = ""
    branch: str = ""
    worktree: str = ""
    base_sha: str = ""
    owned_paths: list[str] = field(default_factory=list)
    current_round: int = 0
    candidate_sha: Optional[str] = None
    accepted_code_sha: Optional[str] = None
    h1_record_sha: Optional[str] = None
    merged_main_sha: Optional[str] = None
    compatibility: dict = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    local_deps: list[dict] = field(default_factory=list)
    threads_registry: list = field(default_factory=list)
    superseded_by: Optional[str] = None
    termination: Optional[dict] = None
    created_at: str = ""
    updated_at: str = ""
    closed_at: Optional[str] = None
    archived: bool = False

    # 运行时解析
    hub_root: Optional[Path] = None
    main_repo: Optional[Path] = None
    run_dir: Optional[Path] = None
    run_source: Optional[RunSource] = None
    run_origin: str = "none"  # worktree / main / git / none
    run_ref: Optional[str] = None

    manifest: dict = field(default_factory=dict)
    manifest_deps: list[dict] = field(default_factory=list)
    manifest_snapshots: list[dict] = field(default_factory=list)
    threads: list[dict] = field(default_factory=list)
    round_details: list[dict] = field(default_factory=list)
    escalations: list[dict] = field(default_factory=list)
    gate_rows: list[dict] = field(default_factory=list)
    cr_rows: list[dict] = field(default_factory=list)
    tl_decisions: list[dict] = field(default_factory=list)
    termination_rows: list[dict] = field(default_factory=list)
    conditions: list[dict] = field(default_factory=list)
    acceptance_kv: dict = field(default_factory=dict)
    acceptance_suggestion: str = ""
    acceptance_questions: list[str] = field(default_factory=list)
    h1_decisions: list[dict] = field(default_factory=list)
    review_verdicts: list[dict] = field(default_factory=list)
    termination_kv: dict = field(default_factory=dict)
    termination_sections: dict = field(default_factory=dict)
    doc_meta: dict[str, dict] = field(default_factory=dict)
    files: list[FileInfo] = field(default_factory=list)
    record_files: dict[str, str] = field(default_factory=dict)
    review_report_paths: list[str] = field(default_factory=list)
    git: GitInfo = field(default_factory=GitInfo)
    stages: list[StageInfo] = field(default_factory=list)
    attention: list[AttentionItem] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    # 便捷属性 -------------------------------------------------------------
    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status or "未知")

    @property
    def title(self) -> str:
        if self.requirement_title:
            return self.requirement_title
        if self.requirement_id:
            return self.requirement_id
        return self.team_id

    @property
    def phase_gate(self) -> str:
        phase = self.phase.replace("phase-", "Phase ") if self.phase else ""
        if phase and self.gate:
            return f"{phase} / {self.gate}"
        return phase or self.gate or "—"

    @property
    def high_attention_count(self) -> int:
        return sum(1 for a in self.attention if a.severity == "high")

    @property
    def max_round_used(self) -> int:
        if self.threads:
            return max((int(t.get("rounds_used") or 0) for t in self.threads), default=0)
        return self.current_round

    def read_text(self, rel_path: str) -> Optional[str]:
        if self.run_source is None:
            return None
        return self.run_source.read_text(rel_path)

    def read_bytes(self, rel_path: str) -> Optional[bytes]:
        if self.run_source is None:
            return None
        return self.run_source.read_bytes(rel_path)

    def file_by_rel(self, rel_path: str) -> Optional[FileInfo]:
        for f in self.files:
            if f.rel_path == rel_path:
                return f
        return None


# ---------------------------------------------------------------------------
# 通用工具
# ---------------------------------------------------------------------------

def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def strip_md(s: Any) -> str:
    if s is None:
        return ""
    text = str(s).strip()
    text = text.replace("**", "").replace("__", "")
    text = text.replace("`", "")
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_table_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    parts = re.split(r"(?<!\\)\|", line)
    return [p.strip().replace("\\|", "|") for p in parts]


def _is_sep_cell(cell: str) -> bool:
    return bool(re.fullmatch(r":?-{2,}:?", cell.replace(" ", "")))


def parse_tables(text: str) -> list[dict]:
    """解析 Markdown 中的管道表格，返回 [{'header': [...], 'rows': [{...}]}]。"""
    lines = text.splitlines()
    tables: list[dict] = []
    i = 0
    while i < len(lines) - 1:
        if "|" in lines[i] and "|" in lines[i + 1]:
            header = split_table_row(lines[i])
            sep = split_table_row(lines[i + 1])
            if len(header) >= 2 and len(sep) == len(header) and all(_is_sep_cell(c) for c in sep):
                rows: list[dict] = []
                j = i + 2
                while j < len(lines) and "|" in lines[j] and lines[j].strip():
                    cells = split_table_row(lines[j])
                    if len(cells) < len(header):
                        cells += [""] * (len(header) - len(cells))
                    elif len(cells) > len(header):
                        cells = cells[: len(header) - 1] + [" | ".join(cells[len(header) - 1:])]
                    rows.append({header[k]: cells[k] for k in range(len(header))})
                    j += 1
                tables.append({"header": header, "rows": rows})
                i = j
                continue
        i += 1
    return tables


def find_table(tables: list[dict], *keywords: str) -> Optional[dict]:
    for table in tables:
        header = " ".join(table["header"]).lower()
        if all(k.lower() in header for k in keywords):
            return table
    return None


def find_tables(tables: list[dict], *keywords: str) -> list[dict]:
    result = []
    for table in tables:
        header = " ".join(table["header"]).lower()
        if all(k.lower() in header for k in keywords):
            result.append(table)
    return result


def get_cell(row: dict, *keywords: str) -> str:
    for key, value in row.items():
        k = str(key).lower()
        if any(kw.lower() in k for kw in keywords):
            return strip_md(value)
    return ""


def parse_sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current = "_preamble"
    buf: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^(#{2,3})\s+(.*)$", line)
        if m:
            sections[current] = "\n".join(buf).strip()
            current = m.group(2).strip()
            buf = []
        else:
            buf.append(line)
    sections[current] = "\n".join(buf).strip()
    return sections


def find_section(sections: dict[str, str], *keywords: str) -> str:
    for name, body in sections.items():
        if all(k.lower() in name.lower() for k in keywords):
            return body
    return ""


def parse_kv_table(tables: list[dict]) -> dict[str, str]:
    table = find_table(tables, "字段", "内容")
    if table is None:
        return {}
    kv: dict[str, str] = {}
    for row in table["rows"]:
        key = get_cell(row, "字段")
        val = get_cell(row, "内容")
        if key:
            kv[key] = val
    return kv


def parse_rounds(raw: str) -> tuple[int, int]:
    m = re.search(r"(\d+)\s*/\s*(\d+)", raw or "")
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"(\d+)", raw or "")
    if m:
        return int(m.group(1)), 3
    return 0, 3


def split_paths(raw: str) -> list[str]:
    parts = re.split(r"[,，、;；]", raw or "")
    return [strip_md(p) for p in parts if strip_md(p)]


def _is_placeholder(value: Any) -> bool:
    text = strip_md(value)
    return text in ("", "-", "—", "–", "无", "N/A", "n/a", "none", "None")


def clean_tags(raw_tags: Any, team_id: str) -> list[str]:
    """只保留形如 ic/<team-id>-<gate> 的合法标签，过滤表格占位与说明文字。"""
    result: list[str] = []
    seen: set[str] = set()
    if isinstance(raw_tags, str):
        raw_tags = [raw_tags]
    if not isinstance(raw_tags, list):
        return result
    for raw in raw_tags:
        tag = strip_md(raw)
        tag = tag.strip("` ")
        m = re.search(r"(ic/[A-Za-z0-9._-]+-(?:h0|g1|g2|h1|terminated))", tag)
        if not m:
            continue
        tid = m.group(1)
        if not tid.startswith(f"ic/{team_id}-"):
            continue
        if tid not in seen:
            seen.add(tid)
            result.append(tid)
    return result


# ---------------------------------------------------------------------------
# 各记录文件解析
# ---------------------------------------------------------------------------

def parse_manifest(text: str) -> dict:
    tables = parse_tables(text)
    kv = parse_kv_table(tables)
    deps_table = find_table(tables, "依赖名") or find_table(tables, "Commit SHA", "dirty")
    deps = []
    if deps_table:
        for row in deps_table["rows"]:
            deps.append({
                "name": get_cell(row, "依赖名"),
                "commit": get_cell(row, "Commit SHA"),
                "dirty": get_cell(row, "dirty"),
                "fingerprint": get_cell(row, "指纹"),
                "note": get_cell(row, "引入", "变更"),
            })
    snap_table = find_table(tables, "阶段", "快照") or find_table(tables, "阶段", "Tag")
    snapshots = []
    if snap_table:
        for row in snap_table["rows"]:
            snapshots.append({
                "stage": get_cell(row, "阶段"),
                "baseline": get_cell(row, "基线"),
                "sha": get_cell(row, "快照"),
                "tag": get_cell(row, "Tag"),
                "result": get_cell(row, "批准", "结论"),
                "location": get_cell(row, "记录位置"),
            })
    return {"kv": kv, "deps": deps, "snapshots": snapshots}


def parse_round_ledger(text: str) -> dict:
    tables = parse_tables(text)
    threads: list[dict] = []
    thread_table = find_table(tables, "Thread ID", "已用轮次") or find_table(tables, "Thread ID", "上限")
    if thread_table:
        for row in thread_table["rows"]:
            raw_rounds = get_cell(row, "已用轮次", "轮次")
            used, maximum = parse_rounds(raw_rounds)
            threads.append({
                "id": get_cell(row, "Thread ID"),
                "type": get_cell(row, "类型"),
                "subject": get_cell(row, "对象", "议题"),
                "rounds_used": used,
                "rounds_max": maximum,
                "status": get_cell(row, "状态"),
                "next": get_cell(row, "下一步"),
            })
    details: list[dict] = []
    detail_table = find_table(tables, "Thread ID", "轮次", "发起方")
    if detail_table:
        for row in detail_table["rows"]:
            details.append({
                "index": get_cell(row, "#"),
                "thread": get_cell(row, "Thread ID"),
                "round": get_cell(row, "轮次"),
                "from": get_cell(row, "发起方"),
                "to": get_cell(row, "回复方"),
                "type": get_cell(row, "类型"),
                "summary": get_cell(row, "摘要"),
                "artifact": get_cell(row, "产物", "证据"),
                "action": get_cell(row, "本轮处置", "下一轮"),
                "sha": get_cell(row, "快照 SHA", "Tag"),
                "counted": get_cell(row, "是否计轮"),
            })
    escalations: list[dict] = []
    esc_table = find_table(tables, "到期原因") or find_table(tables, "Thread ID", "TL 处置")
    if esc_table:
        for row in esc_table["rows"]:
            esc_thread = get_cell(row, "Thread ID")
            esc_reason = get_cell(row, "到期原因")
            if _is_placeholder(esc_thread) and _is_placeholder(esc_reason):
                continue
            escalations.append({
                "thread": esc_thread,
                "round": get_cell(row, "轮次"),
                "reason": esc_reason,
                "action": get_cell(row, "TL 处置"),
                "ref": get_cell(row, "关联", "决策编号"),
                "result": get_cell(row, "结果"),
            })
    return {"threads": threads, "details": details, "escalations": escalations}


def parse_decision_log(text: str) -> dict:
    tables = parse_tables(text)
    gates: list[dict] = []
    gate_table = find_table(tables, "Gate", "决定") or find_table(tables, "Gate", "决策人")
    if gate_table:
        for row in gate_table["rows"]:
            gates.append({
                "gate": get_cell(row, "Gate"),
                "when": get_cell(row, "日期", "轮次"),
                "decider": get_cell(row, "决策人"),
                "basis": get_cell(row, "依据"),
                "decision": get_cell(row, "决定"),
                "conditions": get_cell(row, "条件", "风险"),
                "sha": get_cell(row, "快照 SHA"),
                "tag": get_cell(row, "Tag"),
                "location": get_cell(row, "记录位置"),
            })
    crs: list[dict] = []
    cr_table = find_table(tables, "编号", "人的决定") or find_table(tables, "编号", "新基线")
    if cr_table:
        for row in cr_table["rows"]:
            crs.append({
                "id": get_cell(row, "编号"),
                "thread": get_cell(row, "关联线程"),
                "trigger": get_cell(row, "触发", "背景"),
                "impact": get_cell(row, "影响"),
                "options": get_cell(row, "选项"),
                "decision": get_cell(row, "人的决定"),
                "new_baseline": get_cell(row, "新基线"),
                "old_status": get_cell(row, "旧 cycle"),
                "new_team": get_cell(row, "新 team-id", "分支"),
                "status": get_cell(row, "状态"),
            })
    tl_rows: list[dict] = []
    tl_table = find_table(tables, "是否需追认") or find_table(tables, "编号", "依据（基线条款）")
    if tl_table:
        for row in tl_table["rows"]:
            tl_rows.append({
                "id": get_cell(row, "编号"),
                "when": get_cell(row, "日期", "轮次"),
                "item": get_cell(row, "事项"),
                "basis": get_cell(row, "依据"),
                "decision": get_cell(row, "决定"),
                "impact": get_cell(row, "影响范围"),
                "ratify": get_cell(row, "是否需追认"),
            })
    term_rows: list[dict] = []
    term_table = find_table(tables, "类型", "处置") or find_table(tables, "触发原因", "处置")
    if term_table:
        for row in term_table["rows"]:
            term_rows.append({
                "type": get_cell(row, "类型"),
                "reason": get_cell(row, "触发原因"),
                "phase": get_cell(row, "当前阶段", "Gate"),
                "decider": get_cell(row, "决定人", "批准"),
                "disposition": get_cell(row, "处置"),
                "sha_tag": get_cell(row, "快照 SHA", "Tag", "清理"),
                "record": get_cell(row, "记录位置"),
            })
    return {"gates": gates, "crs": crs, "tl": tl_rows, "terminations": term_rows}


def parse_acceptance(text: str) -> dict:
    tables = parse_tables(text)
    kv = parse_kv_table(tables)
    sections = parse_sections(text)
    conditions: list[dict] = []
    cond_body = find_section(sections, "未关闭问题") or find_section(sections, "条件与风险")
    if cond_body:
        for table in parse_tables(cond_body):
            for row in table["rows"]:
                cid = get_cell(row, "编号")
                desc = get_cell(row, "描述")
                if _is_placeholder(cid) and _is_placeholder(desc):
                    continue
                conditions.append({
                    "id": cid,
                    "desc": desc,
                    "level": get_cell(row, "级别", "影响"),
                    "why": get_cell(row, "为何"),
                    "owner": get_cell(row, "负责人", "期限", "证据"),
                    "human": get_cell(row, "需人决定"),
                })
    questions: list[str] = []
    q_body = find_section(sections, "供人确认的问题")
    for line in q_body.splitlines():
        line = line.strip()
        if re.match(r"^(\d+[\.、)]|[-*])\s+", line):
            q = strip_md(re.sub(r"^(\d+[\.、)]|[-*])\s+", "", line))
            if q and not _is_placeholder(q):
                questions.append(q)
    h1_rows: list[dict] = []
    h1_body = find_section(sections, "H1 人工验收")
    if h1_body:
        for table in parse_tables(h1_body):
            for row in table["rows"]:
                h1_rows.append({
                    "round": get_cell(row, "轮次"),
                    "decision": get_cell(row, "人决定"),
                    "conditions": get_cell(row, "条件"),
                    "record": get_cell(row, "后续"),
                })
    suggestion = ""
    m = re.search(r"TL 建议[：:]\s*(.+)", text)
    if m:
        suggestion = strip_md(m.group(1))
    return {
        "kv": kv,
        "conditions": conditions,
        "questions": questions,
        "h1_decisions": h1_rows,
        "suggestion": suggestion,
    }


def parse_review_report(text: str) -> dict:
    tables = parse_tables(text)
    kv = parse_kv_table(tables)
    verdict = ""
    for key, val in kv.items():
        if "verdict" in key.lower():
            verdict = val
            break
    if not verdict:
        m = re.search(r"(?:最终\s*verdict|REV\s*verdict)[：:]\s*(PASS WITH CONDITIONS|PASS|FAIL)", text, re.I)
        if m:
            verdict = m.group(1).upper()
    return {"kv": kv, "verdict": verdict}


def parse_termination(text: str) -> dict:
    tables = parse_tables(text)
    kv = parse_kv_table(tables)
    sections = parse_sections(text)
    disposition = ""
    for key, val in kv.items():
        if "处置" in key:
            disposition = val
            break
    if not disposition:
        body = find_section(sections, "处置方式")
        for table in parse_tables(body):
            for row in table["rows"]:
                if "处置" in get_cell(row, "项目"):
                    disposition = get_cell(row, "选择", "结果")
    return {"kv": kv, "sections": sections, "disposition": disposition}


def parse_doc_meta(text: str) -> dict:
    tables = parse_tables(text)
    kv = parse_kv_table(tables)
    if kv:
        return kv
    if tables:
        return {strip_md(k): strip_md(v) for k, v in tables[0]["rows"][0].items()} if tables[0]["rows"] else {}
    return {}


# ---------------------------------------------------------------------------
# Git
# ---------------------------------------------------------------------------

def run_git(repo: Path, args: list[str], timeout: int = 5, strip: bool = True) -> tuple[int, str, str]:
    try:
        p = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        out = p.stdout.strip() if strip else p.stdout
        return p.returncode, out, p.stderr.strip()
    except FileNotFoundError:
        return 127, "", "未找到 git 命令"
    except subprocess.TimeoutExpired:
        return 124, "", "git 命令超时"
    except Exception as exc:  # pragma: no cover - 防御
        return 1, "", str(exc)


def collect_git(
    repo: Optional[Path],
    team_id: str,
    base_sha: str,
    ref: Optional[str] = None,
    worktree_exists: bool = False,
) -> GitInfo:
    info = GitInfo(repo=str(repo) if repo else "")
    if not repo or not repo.exists():
        info.error = "目录不存在"
        return info
    code, out, err = run_git(repo, ["rev-parse", "--is-inside-work-tree"])
    if code != 0 or out.strip() != "true":
        info.error = err or "不是 Git 工作区"
        return info
    info.available = True

    if worktree_exists:
        code, out, _ = run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
        info.branch = out.strip() if code == 0 else ""
    else:
        if ref:
            code, _, _ = run_git(repo, ["rev-parse", "--verify", f"refs/heads/{ref}"])
            if code == 0:
                info.branch = ref
            else:
                code, out, _ = run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
                info.branch = out.strip() if code == 0 else ""
        else:
            code, out, _ = run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
            info.branch = out.strip() if code == 0 else ""

    target = "HEAD" if worktree_exists else (ref or "HEAD")
    code, _, _ = run_git(repo, ["rev-parse", "--verify", target])
    if code != 0:
        target = "HEAD"
    code, out, _ = run_git(repo, ["rev-parse", "--short=10", target])
    info.head_sha = out.strip() if code == 0 else ""
    code, out, _ = run_git(repo, ["rev-parse", "--short=10", "main"])
    info.main_sha = out.strip() if code == 0 else ""

    code, out, _ = run_git(repo, ["tag", "--list", f"ic/{team_id}-*"])
    info.tags = sorted([x.strip() for x in out.splitlines() if x.strip()]) if code == 0 else []

    if worktree_exists:
        code, out, _ = run_git(repo, ["status", "--porcelain"], strip=False)
        if code == 0:
            info.dirty = [line[3:].strip() for line in out.splitlines() if line.strip()][:50]

    code, out, _ = run_git(repo, ["log", "-n", "8", "--date=short", "--format=%h%x1f%ad%x1f%s", target])
    if code == 0:
        for line in out.splitlines():
            parts = line.split("\x1f")
            if len(parts) >= 3:
                info.recent_commits.append({"sha": parts[0], "date": parts[1], "subject": parts[2]})

    if base_sha:
        code, out, _ = run_git(repo, ["diff", "--name-status", f"{base_sha}..{target}"])
        if code == 0:
            for line in out.splitlines():
                parts = line.split("\t")
                if len(parts) >= 2:
                    info.changed_files.append({"status": parts[0], "path": parts[-1]})
    return info


# ---------------------------------------------------------------------------
# Hub 解析
# ---------------------------------------------------------------------------

def resolve_hub(path: Path) -> tuple[Path, Optional[Path]]:
    p = path.expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    try:
        p = p.resolve()
    except OSError:
        pass
    if (p / ".ic-hub").is_dir() or (p / "worktrees").is_dir() or (p / "main-repo").is_dir():
        main = p / "main-repo"
        return p, main if main.is_dir() else None
    if (p / "ic-team" / "runs").is_dir() or (p / ".git").exists():
        return p.parent, p
    if p.parent.name == "worktrees":
        return p.parent.parent, p.parent.parent / "main-repo"
    return p, None


def team_from_registry(tid: str, entry: dict, hub_root: Path, main_repo: Optional[Path]) -> TeamRecord:
    rec = TeamRecord(team_id=tid, hub_root=hub_root, main_repo=main_repo)
    rec.requirement_id = str(entry.get("requirement_id") or "")
    rec.requirement_title = str(entry.get("requirement_title") or "")
    rec.status = str(entry.get("status") or "unknown")
    rec.phase = str(entry.get("phase") or "")
    rec.gate = str(entry.get("gate") or "")
    rec.branch = str(entry.get("branch") or f"ic/{tid}")
    rec.worktree = str(entry.get("worktree") or "")
    rec.base_sha = str(entry.get("base_sha") or "")
    op = entry.get("owned_paths") or []
    rec.owned_paths = [str(x) for x in op] if isinstance(op, list) else []
    try:
        rec.current_round = int(entry.get("current_round") or 0)
    except (TypeError, ValueError):
        rec.current_round = 0
    rec.candidate_sha = entry.get("candidate_sha") or None
    rec.accepted_code_sha = entry.get("accepted_code_sha") or None
    rec.h1_record_sha = entry.get("h1_record_sha") or None
    rec.merged_main_sha = entry.get("merged_main_sha") or None
    comp = entry.get("compatibility")
    rec.compatibility = comp if isinstance(comp, dict) else {}
    rec.tags = clean_tags(entry.get("tags") or [], tid)
    deps = entry.get("local_deps") or []
    rec.local_deps = deps if isinstance(deps, list) else []
    threads = entry.get("threads") or []
    rec.threads_registry = threads if isinstance(threads, list) else []
    rec.superseded_by = entry.get("superseded_by") or None
    term = entry.get("termination")
    rec.termination = term if isinstance(term, dict) else None
    rec.created_at = str(entry.get("created_at") or "")
    rec.updated_at = str(entry.get("updated_at") or "")
    rec.closed_at = entry.get("closed_at") or None
    return rec


def scan_locks(hub_root: Path) -> list[dict]:
    locks: list[dict] = []
    d = hub_root / ".ic-hub" / "locks"
    if not d.is_dir():
        return locks
    for child in sorted(d.iterdir()):
        if child.is_dir():
            owner = read_json(child / "owner.json") or {}
            locks.append({"name": child.name, "owner": owner if isinstance(owner, dict) else {}})
    return locks


def _find_record_file(files: list[FileInfo], *patterns: str) -> Optional[FileInfo]:
    for f in files:
        name = f.rel_path.rsplit("/", 1)[-1].lower()
        if all(re.search(p, name) for p in patterns):
            return f
    return None


def _read_source_text(source: RunSource, rel_path: Optional[str]) -> str:
    if not rel_path:
        return ""
    return source.read_text(rel_path) or ""


def _detect_git_run_source(rec: TeamRecord, main_repo: Optional[Path]) -> Optional[GitRunSource]:
    if not main_repo or not main_repo.exists():
        return None
    code, _, _ = run_git(main_repo, ["rev-parse", "--is-inside-work-tree"])
    if code != 0:
        return None
    candidates = [f"refs/heads/ic/{rec.team_id}"]
    for suffix in ("terminated", "h1", "g2", "g1", "h0"):
        candidates.append(f"refs/tags/ic/{rec.team_id}-{suffix}")
    ref = None
    for cand in candidates:
        code, _, _ = run_git(main_repo, ["rev-parse", "--verify", cand])
        if code == 0:
            ref = cand.replace("refs/heads/", "").replace("refs/tags/", "")
            break
    if not ref:
        return None
    prefix = f"ic-team/runs/{rec.team_id}"
    code, out, _ = run_git(main_repo, ["-c", "core.quotepath=false", "ls-tree", "-r", "--name-only", ref, "--", prefix])
    if code != 0 or not out.strip():
        return None
    return GitRunSource(main_repo, ref, prefix)


def hydrate(rec: TeamRecord, hub_root: Path, main_repo: Optional[Path], worktree_root: Path) -> None:
    # 1. 解析运行记录来源
    if rec.run_dir is None:
        candidates: list[Path] = []
        if rec.worktree:
            candidates.append(Path(rec.worktree) / "ic-team" / "runs" / rec.team_id)
        candidates.append(worktree_root / rec.team_id / "ic-team" / "runs" / rec.team_id)
        if main_repo:
            candidates.append(main_repo / "ic-team" / "runs" / rec.team_id)
        for cand in candidates:
            if cand.is_dir():
                rec.run_dir = cand
                rec.run_origin = "worktree" if "worktrees" in cand.parts else "main"
                break
    if rec.run_dir and rec.run_dir.is_dir():
        rec.run_source = DiskRunSource(rec.run_dir)
        if rec.run_origin == "none":
            rec.run_origin = "worktree" if "worktrees" in rec.run_dir.parts else "main"
    else:
        git_source = _detect_git_run_source(rec, main_repo)
        if git_source is not None:
            rec.run_source = git_source
            rec.run_ref = git_source.ref
            rec.run_origin = "git"

    # 2. 读取并解析记录
    if rec.run_source is not None:
        rec.files = rec.run_source.list_files()
        files = rec.files

        def pick(role: str, *patterns: str) -> str:
            f = _find_record_file(files, *patterns)
            if f is None:
                return ""
            rec.record_files[role] = f.rel_path
            return _read_source_text(rec.run_source, f.rel_path)

        manifest_text = pick("manifest", r"run-manifest")
        round_text = pick("round_ledger", r"round-ledger")
        decision_text = pick("decision_log", r"decision-log")
        termination_text = pick("termination", r"termination-record")
        acceptance_text = pick("acceptance", r"acceptance-package")
        req_text = pick("requirement", r"requirements?-baseline")
        arch_text = pick("architecture", r"architecture-spec")
        design_text = pick("design_delivery", r"design-delivery")
        verify_text = pick("verification_delivery", r"verification-delivery")
        pick("intake", r"intake")

        for f in files:
            name = f.rel_path.rsplit("/", 1)[-1].lower()
            if "review-report" in name:
                rec.review_report_paths.append(f.rel_path)

        if manifest_text:
            parsed = parse_manifest(manifest_text)
            rec.manifest = parsed["kv"]
            rec.manifest_deps = parsed["deps"]
            rec.manifest_snapshots = parsed["snapshots"]
        if round_text:
            parsed = parse_round_ledger(round_text)
            rec.threads = parsed["threads"]
            rec.round_details = parsed["details"]
            rec.escalations = parsed["escalations"]
        if decision_text:
            parsed = parse_decision_log(decision_text)
            rec.gate_rows = parsed["gates"]
            rec.cr_rows = parsed["crs"]
            rec.tl_decisions = parsed["tl"]
            rec.termination_rows = parsed["terminations"]
        if acceptance_text:
            parsed = parse_acceptance(acceptance_text)
            rec.acceptance_kv = parsed["kv"]
            rec.acceptance_suggestion = parsed.get("suggestion", "")
            rec.conditions = parsed["conditions"]
            rec.acceptance_questions = parsed["questions"]
            rec.h1_decisions = parsed["h1_decisions"]
        if termination_text:
            parsed = parse_termination(termination_text)
            rec.termination_kv = parsed["kv"]
            rec.termination_sections = parsed["sections"]
            if rec.termination is None:
                reason = ""
                for key, val in rec.termination_kv.items():
                    if "原因" in key or "终止类别" in key:
                        reason = val
                        break
                rec.termination = {
                    "disposition": parsed["disposition"] or "archive",
                    "reason": reason,
                }
        for role, text in (
            ("requirement", req_text),
            ("architecture", arch_text),
            ("design_delivery", design_text),
            ("verification_delivery", verify_text),
        ):
            if text:
                rec.doc_meta[role] = parse_doc_meta(text)
        for rel in rec.review_report_paths:
            text = _read_source_text(rec.run_source, rel)
            if text:
                parsed = parse_review_report(text)
                rec.review_verdicts.append({
                    "file": rel,
                    "verdict": parsed["verdict"],
                    "meta": parsed["kv"],
                })

    # 3. 用 manifest / 决策记录补全 registry 缺失字段
    kv = rec.manifest
    if not rec.requirement_id or not rec.requirement_title:
        raw = kv.get("Requirement ID / 标题") or kv.get("Requirement ID") or ""
        if raw:
            if "/" in raw:
                rid, title = raw.split("/", 1)
                rec.requirement_id = rec.requirement_id or strip_md(rid)
                rec.requirement_title = rec.requirement_title or strip_md(title)
            else:
                rec.requirement_id = rec.requirement_id or strip_md(raw)
    if not rec.base_sha:
        rec.base_sha = kv.get("Base SHA", "")
    if not rec.branch:
        rec.branch = kv.get("Team 分支", "") or f"ic/{rec.team_id}"
    if not rec.owned_paths:
        rec.owned_paths = split_paths(kv.get("Owned Paths", ""))
    if rec.status in ("", "unknown"):
        raw_status = kv.get("状态", "")
        for known in STATUS_LABELS:
            if known != "unknown" and known in raw_status:
                rec.status = known
                break
    if not rec.updated_at:
        rec.updated_at = rec.closed_at or ""

    # manifest 快照表补全
    for snap in rec.manifest_snapshots:
        stage = snap.get("stage", "")
        sha = snap.get("sha", "")
        # 计划中的 Tag 只在真实 tag 已存在时由 Git 补充，这里不把占位标签写入 rec.tags
        if not re.fullmatch(r"[0-9a-fA-F]{7,40}", sha or ""):
            continue
        if "G2" in stage and not rec.candidate_sha:
            rec.candidate_sha = sha
        if "H1" in stage and "Phase 3" in stage and not rec.h1_record_sha:
            rec.h1_record_sha = sha
        if "合并" in stage and not rec.merged_main_sha:
            rec.merged_main_sha = sha

    # 决策记录补全
    for row in rec.gate_rows:
        gate = row.get("gate", "").upper()
        decision = row.get("decision", "").lower()
        sha = row.get("sha", "")
        if "H1" in gate and "合并" not in gate:
            if ("accept" in decision or "接受" in decision or "approved" in decision) and not rec.h1_record_sha:
                if re.fullmatch(r"[0-9a-fA-F]{7,40}", sha or ""):
                    rec.h1_record_sha = sha
        if "合并" in gate and not rec.merged_main_sha:
            m = re.search(r"[0-9a-fA-F]{7,40}", sha or "")
            if m:
                rec.merged_main_sha = m.group(0)

    # 3.5 若状态仍未知，根据证据推断
    if rec.status in ("", "unknown"):
        if rec.merged_main_sha:
            rec.status = "merged"
        elif rec.termination is not None or any("terminated" in t for t in rec.tags):
            rec.status = "terminated"
        elif rec.superseded_by:
            rec.status = "superseded"
        elif rec.candidate_sha:
            rec.status = "ready_for_integration"

    # 4. Git 信息
    wt_path = Path(rec.worktree) if rec.worktree else None
    wt_exists = bool(wt_path and wt_path.is_dir())
    repo: Optional[Path] = None
    if wt_exists:
        repo = wt_path
    elif main_repo and main_repo.exists():
        repo = main_repo
    ref = None
    if repo is not None and not wt_exists:
        code, _, _ = run_git(repo, ["rev-parse", "--verify", f"refs/heads/{rec.branch}"])
        if code == 0:
            ref = rec.branch
    rec.git = collect_git(repo, rec.team_id, rec.base_sha, ref=ref, worktree_exists=wt_exists)
    rec.tags = clean_tags(rec.tags + list(rec.git.tags), rec.team_id)

    if rec.threads and rec.current_round == 0:
        rec.current_round = max((int(t.get("rounds_used") or 0) for t in rec.threads), default=0)

    # 5. 派生工作流与关键事项
    rec.stages = derive_stages(rec)
    rec.attention = derive_attention(rec, hub_root)


def load_hub(path: str | Path) -> HubData:
    hub_root, main_repo = resolve_hub(Path(path))
    errors: list[str] = []
    config = read_json(hub_root / ".ic-hub" / "config.json")
    if not isinstance(config, dict):
        config = {}
    if main_repo is None:
        mr = config.get("main_repo")
        if mr:
            mp = Path(mr)
            if not mp.is_absolute():
                mp = hub_root / mp
            main_repo = mp
        else:
            main_repo = hub_root / "main-repo"
    wr_cfg = config.get("worktree_root")
    if wr_cfg:
        worktree_root = Path(wr_cfg)
        if not worktree_root.is_absolute():
            worktree_root = hub_root / worktree_root
    else:
        worktree_root = hub_root / "worktrees"

    registry = read_json(hub_root / ".ic-hub" / "registry.json")
    teams_raw = registry.get("teams", {}) if isinstance(registry, dict) else {}
    records: dict[str, TeamRecord] = {}
    if isinstance(teams_raw, dict):
        for tid, entry in teams_raw.items():
            if isinstance(entry, dict):
                records[str(tid)] = team_from_registry(str(tid), entry, hub_root, main_repo)

    # 扫描 worktrees。
    # 运行记录的优先级：该 team 自己的 worktree > main 仓库（已合入）> 其他 worktree 中的副本。
    # 已合入的 team 记录会随 merge 出现在多个后续 worktree 中，不能把其他 team 的 worktree 副本当作其运行目录。
    other_worktree_runs: dict[str, Path] = {}
    if worktree_root.is_dir():
        for child in sorted(worktree_root.iterdir()):
            if not child.is_dir() or child.name.startswith("_"):
                continue
            runs = child / "ic-team" / "runs"
            if not runs.is_dir():
                continue
            for run in sorted(runs.iterdir()):
                if not run.is_dir():
                    continue
                tid = run.name
                if tid not in records:
                    records[tid] = TeamRecord(team_id=tid, source="worktree", hub_root=hub_root, main_repo=main_repo)
                rec = records[tid]
                if child.name == tid:
                    if rec.run_dir is None:
                        rec.run_dir = run
                        rec.run_origin = "worktree"
                else:
                    other_worktree_runs.setdefault(tid, run)

    # 扫描 main repo 的 runs
    if main_repo and (main_repo / "ic-team" / "runs").is_dir():
        for run in sorted((main_repo / "ic-team" / "runs").iterdir()):
            if not run.is_dir():
                continue
            tid = run.name
            if tid not in records:
                records[tid] = TeamRecord(team_id=tid, source="main", hub_root=hub_root, main_repo=main_repo)
            rec = records[tid]
            if rec.run_dir is None:
                rec.run_dir = run
                rec.run_origin = "main"

    # 回退：main 中也没有时，才使用其他 worktree 中携带的历史副本
    for tid, run in other_worktree_runs.items():
        rec = records.get(tid)
        if rec is not None and rec.run_dir is None:
            rec.run_dir = run
            rec.run_origin = "worktree"

    # 扫描 archive
    archive_dir = hub_root / ".ic-hub" / "archive"
    if archive_dir.is_dir():
        for f in sorted(archive_dir.glob("*.json")):
            data = read_json(f)
            entries: list[tuple[str, dict]] = []
            if isinstance(data, dict):
                if isinstance(data.get("teams"), dict):
                    entries = [(str(k), v) for k, v in data["teams"].items() if isinstance(v, dict)]
                elif "team_id" in data:
                    entries = [(str(data["team_id"]), data)]
                else:
                    entries = [(f.stem, data)]
            for tid, entry in entries:
                if tid not in records:
                    rec = team_from_registry(tid, entry, hub_root, main_repo)
                    rec.archived = True
                    rec.source = "archive"
                    records[tid] = rec

    for rec in records.values():
        try:
            hydrate(rec, hub_root, main_repo, worktree_root)
        except Exception as exc:  # pragma: no cover - 防御
            rec.errors.append(f"解析失败: {exc}")
            errors.append(f"{rec.team_id}: {exc}")

    locks = scan_locks(hub_root)
    teams = sorted(records.values(), key=lambda r: r.team_id)
    return HubData(
        hub_root=hub_root,
        main_repo=main_repo,
        worktree_root=worktree_root,
        config=config,
        teams=teams,
        locks=locks,
        errors=errors,
        loaded_at=time.time(),
    )


# ---------------------------------------------------------------------------
# 工作流阶段与关键事项推导
# ---------------------------------------------------------------------------

def _gate_row(rec: TeamRecord, *keywords: str) -> Optional[dict]:
    for row in rec.gate_rows:
        gate = row.get("gate", "")
        if all(k.lower() in gate.lower() for k in keywords):
            return row
    return None


def _decision_positive(text: str) -> bool:
    t = (text or "").lower()
    if any(x in t for x in ("reject", "拒绝", "fail", "失败", "deferred", "待定")):
        return False
    return any(x in t for x in ("approve", "accept", "conditional", "frozen", "merged", "批准", "接受", "冻结", "通过", "合入"))


def derive_stages(rec: TeamRecord) -> list[StageInfo]:
    tags = set(rec.tags)
    has_run = rec.run_source is not None
    h0_row = _gate_row(rec, "H0")
    g1_row = _gate_row(rec, "G1")
    g2_row = _gate_row(rec, "G2")
    h1_row = _gate_row(rec, "H1")
    merge_row = _gate_row(rec, "合并")

    h0_done = (
        "ic/%s-h0" % rec.team_id in tags
        or (h0_row is not None and _decision_positive(h0_row.get("decision", "")))
        or any("H0" in s.get("stage", "") and re.fullmatch(r"[0-9a-fA-F]{7,40}", s.get("sha", "") or "") for s in rec.manifest_snapshots)
    )
    g1_done = (
        "ic/%s-g1" % rec.team_id in tags
        or (g1_row is not None and _decision_positive(g1_row.get("decision", "")))
        or any("G1" in s.get("stage", "") and re.fullmatch(r"[0-9a-fA-F]{7,40}", s.get("sha", "") or "") for s in rec.manifest_snapshots)
    )
    g2_done = (
        "ic/%s-g2" % rec.team_id in tags
        or bool(rec.candidate_sha)
        or (g2_row is not None and _decision_positive(g2_row.get("decision", "")))
        or any("G2" in s.get("stage", "") and re.fullmatch(r"[0-9a-fA-F]{7,40}", s.get("sha", "") or "") for s in rec.manifest_snapshots)
    )
    h1_done = (
        "ic/%s-h1" % rec.team_id in tags
        or bool(rec.h1_record_sha)
        or bool(rec.accepted_code_sha)
        or (h1_row is not None and _decision_positive(h1_row.get("decision", "")) and "合并" not in h1_row.get("gate", ""))
    )
    merged_done = (
        bool(rec.merged_main_sha)
        or rec.status in ("merged", "closed")
        or (merge_row is not None and _decision_positive(merge_row.get("decision", "")))
    )
    terminated = rec.status == "terminated" or rec.termination is not None or any(t.endswith("-terminated") for t in tags)
    superseded = rec.status == "superseded" or bool(rec.superseded_by)

    done_map = {
        "workspace": has_run or bool(rec.branch) or bool(rec.worktree),
        "phase0": h0_done,
        "h0": h0_done,
        "phase1": g1_done,
        "g1": g1_done,
        "phase2": g2_done,
        "g2": g2_done,
        "phase3": h1_done,
        "h1": h1_done,
        "merged": merged_done,
    }

    details: dict[str, str] = {}
    details["workspace"] = f"分支 {rec.branch or '—'} · base {rec.base_sha[:10] or '—'}"
    if not has_run:
        details["workspace"] += " · 未找到运行记录"
    details["phase0"] = "需求澄清与 G-H0 人工决策"
    if h0_done:
        details["h0"] = f"已批准 · {_tag_or_sha(rec, 'h0', h0_row)}"
    else:
        details["h0"] = "等待需求基线批准"
    details["phase1"] = "ARC 架构设计 + REV 独立评审"
    if g1_done:
        arch_ver = rec.doc_meta.get("architecture", {}).get("版本 / 状态", "")
        details["g1"] = f"已冻结 · {_tag_or_sha(rec, 'g1', g1_row)}" + (f" · {arch_ver}" if arch_ver else "")
    else:
        details["g1"] = "等待架构冻结"
    details["phase2"] = "DE / DV 并行 + REV 评审（R1–R3）"
    if g2_done:
        details["g2"] = f"候选 C={_short(rec.candidate_sha)} · {_tag_or_sha(rec, 'g2', g2_row)}"
    else:
        details["g2"] = "等待交付就绪"
    details["phase3"] = "验收包汇总与 G-H1 人工决策"
    if h1_done:
        details["h1"] = f"人已接受 C={_short(rec.accepted_code_sha or rec.candidate_sha)} · 记录 D={_short(rec.h1_record_sha)}"
    else:
        details["h1"] = "等待人工验收"
    if merged_done:
        details["merged"] = f"已合入 main · merge={_short(rec.merged_main_sha)}"
    else:
        details["merged"] = "尚未合入 main"

    if terminated:
        reason = ""
        if rec.termination:
            reason = str(rec.termination.get("reason") or rec.termination.get("disposition") or "")
        details["_terminal"] = f"终止于 {rec.phase_gate}" + (f"：{reason}" if reason else "")
    if superseded:
        details["_terminal"] = f"已被 {rec.superseded_by or '新 cycle'} 取代"

    waiting_gate = rec.status in ("waiting_human", "ready_for_integration")
    gate_for_phase = {"phase0": "h0", "phase1": "g1", "phase2": "g2", "phase3": "h1"}
    # 当前活动 phase：第一个尚未完成的阶段键
    active_phase = ""
    for key, _ in STAGE_DEFS:
        if key.startswith("phase") and not done_map.get(key):
            active_phase = key
            break

    stages: list[StageInfo] = []
    current_assigned = False
    for key, label in STAGE_DEFS:
        if done_map.get(key):
            status = "done"
            detail = details.get(key, "")
        elif terminated or superseded:
            if not current_assigned:
                status = "terminated" if terminated else "superseded"
                detail = details.get("_terminal", "")
                current_assigned = True
            else:
                status = "skipped"
                detail = "—"
        elif waiting_gate and key in ("h0", "h1") and gate_for_phase.get(active_phase) == key:
            status = "blocked"
            detail = details.get(key, "")
            if status and "等待" not in detail:
                detail += " · 等待人工决策"
        elif not current_assigned:
            status = "current"
            detail = details.get(key, "")
            if waiting_gate and key == active_phase and "等待人工" in details.get(gate_for_phase.get(key, ""), ""):
                detail += " · 等待人工决策"
            current_assigned = True
        else:
            status = "pending"
            detail = details.get(key, "")
        stages.append(StageInfo(key=key, label=label, status=status, detail=detail))
    return stages


def _short(sha: Optional[str], n: int = 10) -> str:
    if not sha:
        return "—"
    return str(sha)[:n]


def _tag_or_sha(rec: TeamRecord, suffix: str, row: Optional[dict]) -> str:
    tag = f"ic/{rec.team_id}-{suffix}"
    if tag in rec.tags:
        return tag
    if row and row.get("tag"):
        return row["tag"]
    if row and row.get("sha"):
        return _short(row["sha"])
    return "—"


def derive_attention(rec: TeamRecord, hub_root: Path) -> list[AttentionItem]:
    items: list[AttentionItem] = []

    def add(severity: str, category: str, title: str, detail: str = "") -> None:
        items.append(AttentionItem(severity, category, title, detail))

    # 状态类
    if rec.status == "waiting_human":
        add("high", "人工门禁", "等待人工决策",
            f"当前处于 {rec.phase_gate}，需要人的明确决定（批准 / 带条件批准 / 拒绝 / 终止）。")
    elif rec.status == "ready_for_integration":
        add("medium", "人工门禁", "G2 就绪，等待 H1 验收",
            f"候选 C={_short(rec.candidate_sha)}，请汇总验收包并提交 G-H1。")
    elif rec.status == "accepted":
        add("medium", "合并", "H1 已接受，待合入 main",
            f"接受 C={_short(rec.accepted_code_sha or rec.candidate_sha)}；记录 D={_short(rec.h1_record_sha)}，尚未记录合并 SHA。")
    elif rec.status == "terminated":
        reason = ""
        if rec.termination:
            reason = str(rec.termination.get("reason") or "")
        add("info", "终止", "团队已终止",
            f"阶段 {rec.phase_gate}；处置 {rec.termination.get('disposition') if rec.termination else 'archive'}；{reason}".strip("；"))
    elif rec.status == "superseded":
        add("info", "返工", "已被新 cycle 取代",
            f"superseded_by = {rec.superseded_by or '—'}；旧分支/标签/记录保留。")

    # 线程类
    for t in rec.threads:
        tid = t.get("id", "")
        used = int(t.get("rounds_used") or 0)
        maximum = int(t.get("rounds_max") or 3)
        status = (t.get("status") or "").lower()
        if used >= maximum and status not in ("closed", "terminated", "superseded", "done"):
            add("high", "轮次上限", "线程达到 R3 上限",
                f"{tid}（{t.get('subject', '')}）已用 {used}/{maximum} 轮，状态 {t.get('status') or '—'}；无 R4，只能签收 / 升级 / 终止。")
        elif status == "escalated":
            add("high", "升级", "线程已升级",
                f"{tid}（{t.get('subject', '')}）已升级，等待人的决定。")
        elif status == "waiting" and used >= maximum:
            add("medium", "轮次上限", "线程等待中且已用满轮次",
                f"{tid}（{t.get('subject', '')}）已用 {used}/{maximum} 轮。")

    # 升级/到期记录
    for esc in rec.escalations:
        result = (esc.get("result") or "").strip()
        if not result or any(x in result.lower() for x in ("open", "pending", "待", "未")):
            add("medium", "升级记录", "升级/到期记录未关闭",
                f"{esc.get('thread', '—')} {esc.get('round', '')}：{esc.get('reason', '')} → {esc.get('action', '')}（结果：{result or '未填写'}）")

    # CR 进行中
    for cr in rec.cr_rows:
        status = (cr.get("status") or "").lower()
        if status in ("open", "进行中", "pending", "待定") or not status:
            if cr.get("id"):
                add("medium", "变更请求", "变更请求进行中",
                    f"{cr.get('id')}：{cr.get('trigger', '')}；人的决定：{cr.get('decision', '待定')}")

    # Gate 拒绝/待定
    for row in rec.gate_rows:
        decision = (row.get("decision") or "").lower()
        gate = row.get("gate", "Gate")
        if any(x in decision for x in ("reject", "拒绝", "fail", "失败")):
            add("high", "Gate", f"{gate} 被拒绝/失败",
                f"决定：{row.get('decision', '')}；条件/风险：{row.get('conditions', '—')}")
        elif any(x in decision for x in ("deferred", "待定")):
            add("medium", "Gate", f"{gate} 待定",
                f"决定：{row.get('decision', '')}；等待进一步决策。")

    # 评审 verdict
    for rv in rec.review_verdicts:
        verdict = (rv.get("verdict") or "").upper()
        if verdict == "FAIL":
            add("high", "评审", "REV 终审 FAIL",
                f"{rv.get('file')}：verdict = FAIL；Blocker/Major 未关闭，不得进入 G2/H1。")
        elif verdict == "PASS WITH CONDITIONS":
            add("low", "评审", "REV 带条件通过",
                f"{rv.get('file')}：PASS WITH CONDITIONS；请确认条件均有负责人、证据和期限。")

    # 兼容性
    comp = rec.compatibility or {}
    if comp.get("compatible") is False:
        add("high", "集成", "G2 试合并冲突",
            f"main_sha={_short(comp.get('main_sha'))}，candidate_sha={_short(comp.get('candidate_sha'))}；不得进入 H1，需升级人开新 cycle / 变更 / 终止。")

    # 锁（仅展示与本 team 相关的锁，避免把其他团队/全局锁重复挂到所有团队上）
    for lock in scan_locks(hub_root):
        owner = lock.get("owner") or {}
        owner_text = " ".join(str(v) for v in owner.values())
        if rec.team_id not in str(lock.get("name", "")) and rec.team_id not in owner_text:
            continue
        owner_desc = "；".join(f"{k}={v}" for k, v in owner.items()) if owner else "未记录 owner"
        add("medium", "锁", f"锁被占用：{lock.get('name')}",
            f"owner: {owner_desc}；确认是否 stale 后再由 TL/人清理。")

    # Git 脏工作区
    if rec.git.available and rec.git.dirty:
        preview = "、".join(rec.git.dirty[:5])
        more = f" 等 {len(rec.git.dirty)} 项" if len(rec.git.dirty) > 5 else ""
        add("medium", "工作区", "worktree 有未提交改动",
            f"{preview}{more}；需 TL 核对并提交或归档。")
    if not rec.git.available and rec.run_origin == "none":
        add("low", "工作区", "未检测到 Git 仓库/运行记录",
            rec.git.error or "请确认 Hub 根目录、worktree 或主仓库路径。")

    # 本地依赖 dirty
    dirty_deps = []
    for dep in rec.local_deps + rec.manifest_deps:
        name = dep.get("name") or dep.get("依赖名") or ""
        dirty = str(dep.get("dirty") or dep.get("工作区是否 dirty") or "").lower()
        if dirty in ("true", "是", "yes", "1"):
            dirty_deps.append(name or "未命名依赖")
    if dirty_deps:
        add("medium", "依赖", "本地私有依赖为 dirty 快照",
            "、".join(sorted(set(dirty_deps))) + "；同一 cycle 内依赖快照不得变化，需确认 diff 指纹。")

    # 验收条件/未关闭问题
    if rec.conditions:
        preview = "；".join(f"{c.get('id', '')} {c.get('desc', '')}".strip() for c in rec.conditions[:3])
        add("medium", "验收条件", f"未关闭问题/条件 {len(rec.conditions)} 项",
            preview + ("…" if len(rec.conditions) > 3 else ""))
    if rec.acceptance_questions and rec.status != "waiting_human":
        add("low", "验收问题", "验收包有待确认问题",
            f"{len(rec.acceptance_questions)} 个问题待人在 G-H1 明确。")

    if not items:
        add("info", "正常", "无待处理关键事项", "当前未发现需要关注的事项。")

    items.sort(key=lambda a: SEVERITY_ORDER.get(a.severity, 9))
    return items
