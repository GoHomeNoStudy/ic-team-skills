"""生成 IC Team Viewer 演示 Hub（真实 Git 仓库 + worktree + 运行记录）。

用法（在仓库任意位置执行均可）：
    python tools/build_demo.py                 # 默认输出到仓库内 demo/hub/
    python tools/build_demo.py <输出目录>      # 输出到指定目录

说明：
- 生成过程需要本机可用的 `git` 命令。
- 目标目录若已存在会先被删除并重建。
- 生成的 `demo/hub/` 已被 .gitignore 忽略，不要提交进仓库。
"""
from __future__ import annotations

import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from ic_team_viewer.demo import ensure_demo_hub  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] in ("-h", "--help"):
        print("用法: python tools/build_demo.py [输出目录]")
        print("不指定输出目录时，默认生成到仓库内 demo/hub/。")
        return 0
    if len(args) > 1:
        print("参数过多。用法: python tools/build_demo.py [输出目录]", file=sys.stderr)
        return 2
    target = Path(args[0]).expanduser() if args else TOOLS_DIR.parent / "demo" / "hub"
    target = target.resolve()
    print(f"正在生成演示 Hub：{target}")
    try:
        hub = ensure_demo_hub(target)
    except Exception as exc:  # pragma: no cover - 依赖本机 git
        print(f"生成演示 Hub 失败：{exc}", file=sys.stderr)
        return 1
    print(f"演示 Hub 已生成：{hub}")
    print("启动查看器：")
    print(f"  python tools/run_ic_team_viewer.py \"{hub}\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
