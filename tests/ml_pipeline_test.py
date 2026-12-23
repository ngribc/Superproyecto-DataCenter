"""Tests Fase 1 — pipeline de ML: fuentes de datos, CV temporal y artefactos.

Cubre el gate de Fase 1 del plan: MAE de punto de rocío dentro de umbral (con
validacion cruzada temporal, sin shuffle) y metricas/modelo versionados en
ml-engine/artifacts/<version>/.
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pytest

from ml_engine.loaders import (
    FIXTURES_DIR,
    RAW_DIR,
    SILVER_DIR,
    NoValidatedDataError,
    _assert_not_raw,
    load_climate,
    load_telemetry,
)
from ml_engine.physics import dew_point_magnus_c
from ml_engine.train import (
    ARTIFACTS_ROOT,
    MAE_THRESHOLD_C,
    TimeSeriesCV,
    evaluate_time_series_cv,
    train_and_export,
)

ARTIFACT_DIR = ARTIFACTS_ROOT / "0.1.0"


def _silver_has_tables(hints: tuple[str, ...]) -> bool:
    if not SILVER_DIR.exists():
        return False
    return any(
        any(h in p.stem.lower() for h in hints)
        for p in list(SILVER_DIR.glob("*.parquet"))
        + list(SILVER_DIR.glob("*.csv"))
        + list(SILVER_DIR.glob("*.duckdb"))
    )


# --------------------------------------------------------------------------
# Fuentes de datos (regla: solo datos validados, jamas data/raw/)
# --------------------------------------------------------------------------


def test_ml_engine_never_reads_raw():
    """Gobernanza: cualquier intento de leer data/raw/ falla con PermissionError."""
    with pytest.raises(PermissionError):
        _assert_not_raw(RAW_DIR / "clima_smn.csv")
    with pytest.raises(PermissionError):
        _assert_not_raw(RAW_DIR / "subdir" / "clima_smn.parquet")


@pytest.mark.skipif(
    _silver_has_tables(("clima", "climate", "weather", "smn")),
    reason="ya existe data/silver/ real de clima",
)
def test_missing_silver_raises_actionable_error():
    """Sin silver y sin flag, no se entrena con nada no validado."""
    with pytest.raises(NoValidatedDataError) as exc:
        load_climate(allow_synthetic=False)
    assert "data/silver" in str(exc.value)


def test_fixture_source_is_explicit_and_schema_validated():
    """Las fixtures sinteticas pasan el esquema Pandera y quedan marcadas."""
    climate = load_climate(allow_synthetic=True)
    assert climate.attrs["synthetic"] is True
    assert climate.attrs["data_source"] == "synthetic_fixture"
    assert "tests" in climate.attrs["path"] and "fixtures" in climate.attrs["path"]
    assert set(climate["zone"]) == {
        "neuquen_patagonia",
        "rosario_litoral",
        "buenos_aires",
    }
    assert len(climate) == 26280
    assert (FIXTURES_DIR / "README.md").exists()

    telemetry = load_telemetry(allow_synthetic=True)
    assert telemetry.attrs["synthetic"] is True
    assert (telemetry["cooling_power_kw"] >= 0).all()


def test_silver_loader_rejects_invalid_rows():
    """El esquema Pandera rechaza filas fuera de contrato (calidad de datos)."""
    from ml_engine.schemas import ClimateSilverSchema

    good = load_climate(allow_synthetic=True).head(5)
    with pytest.raises(Exception):
        ClimateSilverSchema.validate(good.assign(temp_c=999.0))
    with pytest.raises(Exception):
        ClimateSilverSchema.validate(good.assign(zone="otra_zona"))


# --------------------------------------------------------------------------
# Validacion cruzada temporal
# --------------------------------------------------------------------------


@pytest.fixture(scope="module")
def cv_result():
    """Corre la CV temporal una sola vez para todos los tests del modulo."""
    df = load_climate(allow_synthetic=True)
    metrics, model = evaluate_time_series_cv(df)
    return df, metrics, model


def test_time_series_cv_is_chronological_and_shuffle_free(cv_result):
    """Sin shuffle: cada train termina antes de empezar cada test (pasado->futuro)."""
    df, _, _ = cv_result
    n = len(df.sort_values("timestamp", kind="stable"))
    cv = TimeSeriesCV(n_splits=5)
    folds = list(cv.split(n))

    previous_test_end: int | None = None
    train_start = int(n * cv.min_train_frac)
    for train_idx, test_idx in folds:
        assert train_idx.max() < test_idx.min(), "el test usa datos futuros del train"
        assert train_idx.min() == 0, "ventana expansiva: el train arranca en cero"
        assert np.all(np.diff(train_idx) == 1) and np.all(np.diff(test_idx) == 1)
        if previous_test_end is None:
            assert test_idx.min() == train_start, "el primer test empieza tras la ventana inicial"
        else:
            assert test_idx.min() == previous_test_end + 1, "los bloques de test son contiguos"
        previous_test_end = int(test_idx.max())
    assert len(folds) == 5
    assert folds[0][0].size < folds[-1][0].size  # el train crece
    assert previous_test_end == n - 1  # todo el futuro queda en test


def test_dew_point_mae_within_fase1_threshold(cv_result):
    """Gate Fase 1: MAE de punto de rocío dentro del umbral por CV temporal."""
    _, metrics, _ = cv_result
    learned = metrics["learned_residual_model"]
    baseline = metrics["magnus_baseline"]

    assert learned["mae_c"] <= MAE_THRESHOLD_C
    assert baseline["mae_c"] <= MAE_THRESHOLD_C
    assert len(learned["per_fold"]) == 5
    assert all(f["mae_c"] <= MAE_THRESHOLD_C for f in learned["per_fold"])
    # El modelo aprendido no puede ser peor que la fisica por un margen grande.
    assert learned["mae_c"] <= baseline["mae_c"] + 0.1
    # MAE por zona reportado para las 3 zonas.
    assert set(learned["per_zone_mae_c"]) == {
        "neuquen_patagonia",
        "rosario_litoral",
        "buenos_aires",
    }


def test_evaluation_is_deterministic():
    """Mismas entradas -> mismas metricas (reproducibilidad del PoC)."""
    df = load_climate(allow_synthetic=True).head(4000)
    first, _ = evaluate_time_series_cv(df, cv=TimeSeriesCV(n_splits=3))
    second, _ = evaluate_time_series_cv(df, cv=TimeSeriesCV(n_splits=3))
    assert first == second


# --------------------------------------------------------------------------
# Artefactos versionados
# --------------------------------------------------------------------------


def test_committed_artifacts_exist_and_pass_gate(cv_result):
    """ml-engine/artifacts/0.1.0/ tiene metricas + modelo + manifest versionados."""
    _, recomputed, _ = cv_result
    metrics_path = ARTIFACT_DIR / "metrics.json"
    model_path = ARTIFACT_DIR / "model.joblib"
    manifest_path = ARTIFACT_DIR / "manifest.json"
    assert metrics_path.exists() and model_path.exists() and manifest_path.exists()

    payload = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert payload["model_version"] == "0.1.0"
    assert payload["validation"]["shuffle"] is False
    assert payload["validation"]["strategy"] == "expanding_window_time_series_cv"
    assert payload["gate_fase1"]["passed"] is True
    assert payload["gate_fase1"]["learned_mae_c"] <= MAE_THRESHOLD_C
    assert payload["data"]["synthetic"] is True  # confianza acotada, no data real
    assert payload["confidence"]["domain_shift"] is True
    assert payload["confidence"]["flag"] == "low"
    # Ventana de economizer reproducible para las 3 zonas.
    assert set(payload["economizer_by_zone"]) == set(payload["pue_by_zone"]) == {
        "neuquen_patagonia",
        "rosario_litoral",
        "buenos_aires",
    }
    # Las metricas versionadas coinciden con la corrida actual (deterministica).
    assert (
        payload["metrics"]["learned_residual_model"]["mae_c"]
        == recomputed["learned_residual_model"]["mae_c"]
    )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert set(manifest["files"]) == {"metrics.json", "model.joblib"}
    assert "MIT" in manifest["license_notes"]


def test_model_artifact_loads_and_predicts(cv_result):
    """El modelo versionado carga y produce un punto de rocío fisicamente valido."""
    _, _, model = cv_result
    bundle = joblib.load(ARTIFACT_DIR / "model.joblib")
    assert bundle["features"] == ["temp_c", "rh_pct", "hour_sin", "hour_cos", "month_sin", "month_cos"]
    assert bundle["confidence_flag"] == "low"

    temp, rh = 25.0, 60.0
    hour_sin, hour_cos = np.sin(0.0), np.cos(0.0)
    month_sin, month_cos = np.sin(0.0), np.cos(0.0)
    features = np.array([[temp, rh, hour_sin, hour_cos, month_sin, month_cos]])
    predicted = dew_point_magnus_c(temp, rh) + bundle["pipeline"].predict(features)[0]
    assert -90.0 <= predicted <= 70.0
    assert predicted == pytest.approx(dew_point_magnus_c(temp, rh), abs=2.0)


def test_export_writes_versioned_artifacts_in_tmp(tmp_path: Path):
    """train_and_export escribe metrics + modelo + manifest en el directorio pedido."""
    payload = train_and_export(
        version="9.9.9-test", out_dir=tmp_path, cv=TimeSeriesCV(n_splits=2)
    )
    target = tmp_path / "9.9.9-test"
    assert payload["artifacts_dir"].endswith("9.9.9-test")
    for name in ("metrics.json", "model.joblib", "manifest.json"):
        assert (target / name).exists(), name
    metrics = json.loads((target / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["gate_fase1"]["passed"] is True
    assert metrics["validation"]["shuffle"] is False
