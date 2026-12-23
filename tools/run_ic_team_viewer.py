"""便捷启动器：在任意目录执行 `python tools/run_ic_team_viewer.py`。

也可在项目根目录使用 `python -m tools.ic_team_viewer`。
"""
from __future__ import annotations

import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from ic_team_viewer.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
