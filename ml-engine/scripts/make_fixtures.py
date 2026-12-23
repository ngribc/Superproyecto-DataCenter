"""Regenera las fixtures sinteticas de tests/fixtures/ (semilla fija).

Desde la raiz del repo:

    python ml-engine/scripts/make_fixtures.py

Solo escribe en tests/fixtures/ (desarrollo); no toca data/.
"""

from __future__ import annotations

import sys
from pathlib import Path

ML_ENGINE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = ML_ENGINE_DIR.parent
sys.path.insert(0, str(ML_ENGINE_DIR))

from ml_engine.synthetic import build_climate_fixture, build_telemetry_fixture  # noqa: E402

FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    climate = build_climate_fixture()
    telemetry = build_telemetry_fixture(climate)

    climate_path = FIXTURES_DIR / "synthetic_climate_3zones.csv"
    telemetry_path = FIXTURES_DIR / "synthetic_dc_telemetry.csv"
    climate.to_csv(climate_path, index=False)
    telemetry.to_csv(telemetry_path, index=False)
    print(f"escrito: {climate_path.relative_to(REPO_ROOT)} ({len(climate)} filas)")
    print(f"escrito: {telemetry_path.relative_to(REPO_ROOT)} ({len(telemetry)} filas)")


if __name__ == "__main__":
    main()
