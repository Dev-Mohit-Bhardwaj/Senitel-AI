"""Project environment initialization & dataset verification helper."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import get_settings
from ml_engine.preprocessing.loader import ensure_cicids2017_extracted


def main() -> None:
    settings = get_settings()
    print(f"Configured {settings.APP_NAME} directories under {settings.DATA_DIR}")
    res = ensure_cicids2017_extracted(
        raw_dir=settings.DATA_DIR / "raw" / "cicids2017",
        source_zip_dir=settings.RAW_DATASETS_SOURCE_DIR,
        prefer_traffic_labelling=True,
    )
    print(f"CICIDS2017 status: {res['status']} ({len(res['csv_files'])} CSV files)")


if __name__ == "__main__":
    main()
