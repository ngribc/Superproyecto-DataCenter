"""Tests Fase 1 — dataset real Green AI Data Center Telemetry en Silver.

Cubre: carga validada con Pandera, lineage/atribucion MIT, proteccion de
data/raw/ y el hallazgo que impide cerrar el gate de MAE de punto de rocío con
este dataset (no trae humedad, temperatura exterior ni punto de rocío).
"""

from __future__ import annotations

import json

import pytest

from core.contracts import GreenAiTelemetryV1
from ml_engine.loaders import (
    GREEN_AI_SILVER_PATH,
    RAW_DIR,
    SILVER_DIR,
    _assert_not_raw,
    load_climate,
    load_green_ai_telemetry,
    load_telemetry,
)

RAW_CSV = RAW_DIR / "green_ai_telemetry" / "green_ai_datacenter.csv"
META_PATH = GREEN_AI_SILVER_PATH.with_suffix(".parquet.meta.json")

#: Columnas que el modelo de punto de rocío necesita y este dataset no trae.
DEW_POINT_INPUTS = {"outdoor_temp_c", "humidity_pct", "rh_pct", "dew_point_c", "timestamp"}


@pytest.fixture(scope="module")
def green_ai():
    return load_green_ai_telemetry()


def test_silver_table_is_validated_and_complete(green_ai):
    """La tabla Silver existe, valida contra el esquema Pandera y trae 10k filas."""
    assert GREEN_AI_SILVER_PATH.exists()
    assert GREEN_AI_SILVER_PATH.parent == SILVER_DIR
    assert len(green_ai) == 10000
    assert green_ai.attrs["data_source"] == "silver"
    assert green_ai.attrs["synthetic"] is False
    assert green_ai.attrs["license"] == "MIT"
    assert green_ai.attrs["attribution_required"] is True
    assert green_ai.isna().sum().sum() == 0


def test_region_na_is_not_lost_as_nan(green_ai):
    """'NA' (North America) no se pierde como NaN al leer el CSV bronze."""
    regions = green_ai["datacenter_region"].value_counts().to_dict()
    assert regions["NA"] == 3990
    assert set(regions) == {"NA", "EU", "APAC", "ME"}


def test_silver_loader_never_touches_raw():
    """Gobernanza: la ruta validada vive en data/silver/ y el bronze se rechaza."""
    assert GREEN_AI_SILVER_PATH.is_relative_to(SILVER_DIR)
    with pytest.raises(PermissionError):
        _assert_not_raw(RAW_CSV)
    # El loader falla accionable si falta la tabla Silver (no cae al bronze).
    if not GREEN_AI_SILVER_PATH.exists():
        with pytest.raises(Exception) as exc:
            load_green_ai_telemetry()
        assert "silverize_green_ai" in str(exc.value)


def test_lineage_sidecar_carries_mit_attribution():
    """Tags de lineage: source, license, attribution_required, ingested_at."""
    assert META_PATH.exists()
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    assert meta["license"] == "MIT"
    assert meta["attribution_required"] is True
    assert "kaggle" in meta["source"] and "green-ai-data-center-telemetry" in meta["source_url"]
    assert "MIT" in meta["attribution_text"] and "Copyright" in meta["attribution_text"]
    assert meta["validated_with"] == "GreenAiTelemetrySilverSchema"
    assert meta["rows"] == 10000 and meta["ingested_at"]
    assert meta["lineage"] and meta["lineage"][0].startswith("data/raw/")


def test_other_loaders_do_not_absorb_the_green_ai_table():
    """La tabla Green AI no se cuela en load_climate/load_telemetry de producto."""
    with pytest.raises(Exception):
        load_climate(allow_synthetic=False)  # sigue sin clima real en silver
    with pytest.raises(Exception):
        load_telemetry(allow_synthetic=False)  # ni telemetria de producto


def test_real_dataset_has_no_dew_point_inputs(green_ai):
    """Hallazgo documentado: el dataset no permite calcular el MAE de rocío.

    El gate de Fase 1 pide MAE de punto de rocío con este dataset, pero las
    columnas reales no incluyen humedad, temperatura exterior ni punto de rocío
    (ver ml-engine/PHASE1_REPORT.md). Este test fija el hallazgo para que un
    cambio de dataset lo señale.
    """
    assert DEW_POINT_INPUTS.isdisjoint(set(green_ai.columns))
    # Si algun dia el dataset trae esos campos, este test fallara y habra que
    # reactivar el gate de MAE contra estos datos.
    assert "inlet_temperature_c" in green_ai.columns  # temperatura interior, no exterior


def test_core_contract_v1_does_not_match_real_dataset(green_ai):
    """Hallazgo documentado: GreenAiTelemetryV1 de Fase 0 no describe el real.

    Cubierto ahora por el contrato nuevo GreenAiTelemetryRealV1 (ver
    tests/green_ai_contract_test.py); v1 se mantiene intacto para la fuente
    con clima exterior que espera el Motor 2.
    """
    from core.contracts import GreenAiTelemetryRealV1

    row = green_ai.iloc[0].to_dict()
    with pytest.raises(Exception):
        GreenAiTelemetryV1.model_validate(row)  # extra="forbid" -> campos distintos
    # El contrato nuevo si acepta el esquema real.
    GreenAiTelemetryRealV1.model_validate(row)
    # El contrato si acepta la forma supuesta en Fase 0 (documentada en README).
    GreenAiTelemetryV1.model_validate(
        {
            "timestamp": "2026-01-01T00:00:00",
            "pue": 1.4,
            "it_load_kw": 100.0,
            "cooling_power_kw": 40.0,
            "total_power_kw": 140.0,
        }
    )
