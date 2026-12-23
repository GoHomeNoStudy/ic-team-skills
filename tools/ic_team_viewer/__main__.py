"""命令行入口：python -m tools.ic_team_viewer [hub] [--demo]。"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .demo import default_demo_hub, ensure_demo_hub
from .model import resolve_hub


def looks_like_hub(path: Path) -> bool:
    if not path.is_dir():
        return False
    markers = (
        path / ".ic-hub",
        path / "worktrees",
        path / "main-repo",
        path / "ic-team" / "runs",
        path / ".git",
    )
    return any(p.exists() for p in markers)


def detect_default_hub() -> Path | None:
    env = os.environ.get("IC_HUB_ROOT")
    if env:
        p = Path(env).expanduser()
        if p.exists():
            return p
    cwd = Path.cwd()
    if cwd.parent.name == "worktrees":
        hub, _main = resolve_hub(cwd)
        if hub.is_dir():
            return hub
    project_root = Path(__file__).resolve().parents[2]
    for cand in (cwd, project_root):
        if looks_like_hub(cand):
            return cand
    return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ic-team-viewer",
        description="IC Team Viewer：只读查看每个 ic-team 的工作流、产出、轮次台账、关键事项与 Git 快照。",
    )
    parser.add_argument(
        "hub_positional",
        nargs="?",
        metavar="HUB",
        help="Hub 根目录（包含 .ic-hub/、worktrees/、main-repo/ 的那一层）。省略时尝试从当前目录/项目根目录自动探测，或读取 IC_HUB_ROOT 环境变量。",
    )
    parser.add_argument("-H", "--hub", dest="hub_option", metavar="DIR", help="同位置参数 HUB，显式指定 Hub 根目录")
    parser.add_argument("--demo", action="store_true", help="先生成演示 Hub（真实 Git 仓库 + worktree + 运行记录）再打开")
    parser.add_argument("--demo-dir", metavar="DIR", help="演示 Hub 输出目录（默认：系统临时目录下的 ic_team_viewer_demo_hub）")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    hub: Path | None = None
    if args.demo:
        target = Path(args.demo_dir).expanduser() if args.demo_dir else default_demo_hub()
        print(f"正在生成演示 Hub：{target}")
        try:
            hub = ensure_demo_hub(target)
        except Exception as exc:  # pragma: no cover - 依赖本机 git
            print(f"生成演示 Hub 失败：{exc}", file=sys.stderr)
            return 1
        print(f"演示 Hub 已就绪：{hub}")

    explicit = args.hub_option or args.hub_positional
    if explicit:
        hub = Path(explicit).expanduser()
    elif hub is None:
        hub = detect_default_hub()

    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
        except Exception:
            pass

    from .app import ICViewerApp

    app = ICViewerApp(hub_path=hub)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
