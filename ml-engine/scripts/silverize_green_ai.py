"""Bronze -> Silver del dataset Green AI Data Center Telemetry (Fase 1).

Único punto de `ml-engine` que toca `data/raw/`: lee el CSV descargado de
Kaggle (DeepLumiere, MIT), lo valida con el esquema Pandera
`GreenAiTelemetrySilverSchema` y lo escribe en `data/silver/` como Parquet mas
un sidecar JSON con los tags de lineage (source, license, attribution_required,
ingested_at). Si la validacion falla, no se escribe nada (cuarentena de datos).

Uso:  python ml-engine/scripts/silverize_green_ai.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ML_ENGINE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = ML_ENGINE_DIR.parent
sys.path.insert(0, str(ML_ENGINE_DIR))

import pandas as pd  # noqa: E402

from ml_engine.loaders import GREEN_AI_SILVER_PATH, SILVER_DIR  # noqa: E402
from ml_engine.schemas import GreenAiTelemetrySilverSchema  # noqa: E402

RAW_CSV = REPO_ROOT / "data" / "raw" / "green_ai_telemetry" / "green_ai_datacenter.csv"
META_PATH = GREEN_AI_SILVER_PATH.with_suffix(".parquet.meta.json")

#: Atribucion requerida por core/licenses.json (gate: productivo, MIT).
ATTRIBUTION = (
    "Fuente: Green AI Data Center Telemetry Dataset, Kaggle (DeepLumiere), "
    "licencia MIT - https://www.kaggle.com/datasets/"
    "deeplumiere/green-ai-data-center-telemetry-dataset. "
    "Copyright del dataset original; incluir aviso de copyright y licencia MIT "
    "en el producto/repositorio. Cambios: limpieza y validacion de esquema "
    "(Bronze -> Silver)."
)


def read_raw(path: Path = RAW_CSV) -> pd.DataFrame:
    """Lee el CSV bronze sin interpretar 'NA' (North America) como NaN."""
    if not path.exists():
        raise FileNotFoundError(
            f"Bronze no encontrado: {path}. Descargalo con: "
            "kaggle datasets download -d deeplumiere/"
            "green-ai-data-center-telemetry-dataset -p data/raw/green_ai_telemetry"
        )
    return pd.read_csv(path, keep_default_na=False, na_values=[""])


def silverize(raw: pd.DataFrame | None = None) -> pd.DataFrame:
    """Valida el bronze y devuelve el DataFrame de Silver (o falla)."""
    df = read_raw() if raw is None else raw
    return GreenAiTelemetrySilverSchema.validate(df)


def main() -> None:
    validated = silverize()
    SILVER_DIR.mkdir(parents=True, exist_ok=True)
    validated.to_parquet(GREEN_AI_SILVER_PATH, index=False)

    meta = {
        "table": GREEN_AI_SILVER_PATH.name,
        "source": "kaggle:deeplumiere/green-ai-data-center-telemetry-dataset",
        "source_url": "https://www.kaggle.com/datasets/deeplumiere/green-ai-data-center-telemetry-dataset",
        "license": "MIT",
        "attribution_required": True,
        "attribution_text": ATTRIBUTION,
        "license_registry": "core/licenses.json -> green_ai_telemetry (gate: productivo)",
        "validated_with": "GreenAiTelemetrySilverSchema",
        "schema_version": "1",
        "rows": int(len(validated)),
        "columns": list(validated.columns),
        "bronze_path": str(RAW_CSV.relative_to(REPO_ROOT)),
        "ingested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "lineage": ["data/raw/green_ai_telemetry/green_ai_datacenter.csv"],
        "notes": (
            "El dataset real no trae timestamp, humedad, temperatura exterior ni "
            "punto de rocío: no sirve por sí solo para el MAE de punto de rocío "
            "del gate de Fase 1 (ver ml-engine/PHASE1_REPORT.md)."
        ),
    }
    META_PATH.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"silver OK: {GREEN_AI_SILVER_PATH.relative_to(REPO_ROOT)} ({len(validated)} filas)")
    print(f"lineage:   {META_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
