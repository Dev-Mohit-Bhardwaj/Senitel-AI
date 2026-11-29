"""Script to launch the SENTINEL AI Vite React frontend dev server."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT / "frontend"


def main() -> None:
    npm_cmd = "npm.cmd" if sys.platform.startswith("win") else "npm"
    subprocess.run([npm_cmd, "run", "dev"], cwd=str(FRONTEND_DIR), check=True)


if __name__ == "__main__":
    main()
