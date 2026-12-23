"""Entrenamiento y validacion temporal del Motor 2 (Fase 1, tarea wt-ml).

Modelo aprendido: corrige el residuo del punto de rocio de Magnus/Tetens
(fisica) con un modelo de scikit-learn. La validacion es **time-series CV con
ventana expansiva y sin shuffle** (nunca se mezclan futuros con pasados) y
reporta el MAE de punto de rocío, que es el gate de Fase 1.

Salida versionada: ml-engine/artifacts/<version>/
    metrics.json   metricas + resumen de ventanas de economizer por zona + gate
    model.joblib   modelo aprendido + metadata
    manifest.json  archivos, hash y atribucion/licencias

Uso:  python -m ml_engine.train            (desde ml-engine/)
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .economizer import evaluate_series, window_summary
from .loaders import REPO_ROOT, load_climate
from .physics import dew_point_magnus_c
from .pue import PUEEstimator
from .zones import ZONE_IDS

__all__ = [
    "FEATURE_COLUMNS",
    "MAE_THRESHOLD_C",
    "TimeSeriesCV",
    "add_features",
    "build_model",
    "evaluate_time_series_cv",
    "export_artifacts",
    "train_and_export",
]

FEATURE_COLUMNS = [
    "temp_c",
    "rh_pct",
    "hour_sin",
    "hour_cos",
    "month_sin",
    "month_cos",
]

#: Umbral de MAE de punto de rocío del gate de Fase 1 (grados Celsius).
#: Se mide contra el ground truth del dataset de validacion; con datos reales
#: (Green AI Telemetry) se re-calibra en el gate definitivo.
MAE_THRESHOLD_C = 0.5

ARTIFACTS_ROOT = REPO_ROOT / "ml-engine" / "artifacts"


@dataclass(frozen=True)
class TimeSeriesCV:
    """Validacion cruzada temporal: ventana expansiva, bloques contiguos, sin shuffle.

    Sobre n muestras ordenadas en el tiempo:

    - el primer ``min_train_frac`` de las muestras entrena siempre;
    - el resto se divide en ``n_splits`` bloques contiguos futuros;
    - cada fold entrena con todo el pasado (expansivo) y testea el bloque
      siguiente, nunca con datos futuros respecto del entrenamiento.
    """

    n_splits: int = 5
    min_train_frac: float = 0.4

    def __post_init__(self) -> None:
        if self.n_splits < 2:
            raise ValueError("n_splits debe ser >= 2")
        if not 0.0 < self.min_train_frac < 1.0:
            raise ValueError("min_train_frac debe estar en (0, 1)")

    def split(self, n_samples: int) -> Iterator[tuple[np.ndarray, np.ndarray]]:
        """Genera (train_idx, test_idx) en orden cronologico."""
        if n_samples < 20:
            raise ValueError(f"serie demasiado corta para CV temporal: {n_samples}")
        train_start = int(n_samples * self.min_train_frac)
        if train_start < 1:
            raise ValueError("min_train_frac deja la ventana de entrenamiento vacia")
        test_size = (n_samples - train_start) // self.n_splits
        if test_size < 1:
            raise ValueError("no alcanzan muestras para los splits pedidos")
        for fold in range(self.n_splits):
            test_start = train_start + fold * test_size
            test_end = (
                n_samples if fold == self.n_splits - 1 else test_start + test_size
            )
            if test_start >= test_end:
                raise ValueError("split vacio: revisa n_samples/n_splits")
            train_idx = np.arange(0, test_start)
            test_idx = np.arange(test_start, test_end)
            yield train_idx, test_idx


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Features temporales ciclicas + clima (orden estable por timestamp)."""
    out = df.sort_values("timestamp", kind="stable").reset_index(drop=True).copy()
    hour = out["timestamp"].dt.hour.to_numpy()
    month = out["timestamp"].dt.month.to_numpy()
    out["hour_sin"] = np.sin(2 * np.pi * hour / 24.0)
    out["hour_cos"] = np.cos(2 * np.pi * hour / 24.0)
    out["month_sin"] = np.sin(2 * np.pi * (month - 1) / 12.0)
    out["month_cos"] = np.cos(2 * np.pi * (month - 1) / 12.0)
    out["dew_point_magnus_c"] = [
        dew_point_magnus_c(t, r) for t, r in zip(out["temp_c"], out["rh_pct"])
    ]
    out["dew_point_residual_c"] = out["dew_point_c"] - out["dew_point_magnus_c"]
    return out


def build_model() -> Pipeline:
    """Pipeline aprendido: escala + GradientBoosting sobre el residuo de Magnus."""
    return Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            (
                "gbt",
                GradientBoostingRegressor(
                    n_estimators=120,
                    max_depth=3,
                    learning_rate=0.08,
                    random_state=0,
                ),
            ),
        ]
    )


def _metrics_from_errors(errors: np.ndarray) -> dict[str, float]:
    return {
        "mae_c": round(float(np.mean(np.abs(errors))), 4),
        "rmse_c": round(float(math.sqrt(np.mean(np.square(errors)))), 4),
        "max_abs_error_c": round(float(np.max(np.abs(errors))), 4),
    }


def evaluate_time_series_cv(
    df: pd.DataFrame,
    *,
    cv: TimeSeriesCV | None = None,
    n_zone_col: str = "zone",
) -> tuple[dict, Pipeline]:
    """Ejecuta la CV temporal y devuelve (metricas, modelo entrenado al final).

    Compara el baseline fisico Magnus/Tetens contra el modelo aprendido de
    residuos; el MAE reportado es el del punto de rocío en grados Celsius.
    """
    cv = cv or TimeSeriesCV()
    data = add_features(df)
    n = len(data)
    zone = data[n_zone_col].to_numpy()
    y_true = data["dew_point_c"].to_numpy()
    y_magnus = data["dew_point_magnus_c"].to_numpy()
    X = data[FEATURE_COLUMNS].to_numpy()

    abs_magnus: list[np.ndarray] = []
    abs_model: list[np.ndarray] = []
    err_model_all: list[np.ndarray] = []
    per_fold: list[dict] = []

    for fold, (train_idx, test_idx) in enumerate(cv.split(n), start=1):
        model = build_model().fit(X[train_idx], data["dew_point_residual_c"].to_numpy()[train_idx])
        pred = y_magnus[test_idx] + model.predict(X[test_idx])

        err_m = y_magnus[test_idx] - y_true[test_idx]
        err_l = pred - y_true[test_idx]
        abs_magnus.append(np.abs(err_m))
        abs_model.append(np.abs(err_l))
        err_model_all.append(err_l)
        per_fold.append(
            {
                "fold": fold,
                "n_train": int(len(train_idx)),
                "n_test": int(len(test_idx)),
                "mae_c": round(float(np.mean(np.abs(err_l))), 4),
                "baseline_mae_c": round(float(np.mean(np.abs(err_m))), 4),
                "test_start": str(data["timestamp"].iloc[test_idx[0]]),
                "test_end": str(data["timestamp"].iloc[test_idx[-1]]),
            }
        )

    abs_magnus_arr = np.concatenate(abs_magnus)
    abs_model_arr = np.concatenate(abs_model)
    err_model_arr = np.concatenate(err_model_all)
    test_zones = np.concatenate([zone[t] for _, t in cv.split(n)])

    def per_zone(errs: np.ndarray) -> dict[str, float]:
        return {
            zid: round(float(np.mean(np.abs(errs[test_zones == zid]))), 4)
            for zid in ZONE_IDS
            if np.any(test_zones == zid)
        }

    metrics = {
        "magnus_baseline": {
            **_metrics_from_errors(abs_magnus_arr),
            "per_zone_mae_c": per_zone(abs_magnus_arr),
        },
        "learned_residual_model": {
            **_metrics_from_errors(err_model_arr),
            "per_zone_mae_c": per_zone(np.abs(err_model_arr)),
            "per_fold": per_fold,
        },
    }

    final_model = build_model().fit(
        X, data["dew_point_residual_c"].to_numpy()
    )
    return metrics, final_model


def _zone_summaries(df: pd.DataFrame) -> tuple[dict, dict]:
    """Ventana de economizer + PUE estimado por zona (reproducible)."""
    pue_estimator = PUEEstimator()
    windows: dict[str, dict] = {}
    pue: dict[str, dict] = {}
    for zid in ZONE_IDS:
        zone_df = df[df["zone"] == zid].sort_values("timestamp", kind="stable")
        if zone_df.empty:
            continue
        framed = evaluate_series(zone_df)
        windows[zid] = window_summary(framed)
        pue[zid] = pue_estimator.summary(
            pue_estimator.estimate_frame(zone_df, it_load_kw=100.0)
        )
    return windows, pue


def train_and_export(
    version: str = "0.1.0",
    *,
    allow_synthetic: bool = True,
    out_dir: Path | None = None,
    cv: TimeSeriesCV | None = None,
) -> dict:
    """Entrena, evalua con CV temporal y exporta artefactos versionados."""
    df = load_climate(allow_synthetic=allow_synthetic)
    data_source = df.attrs.get("data_source", "unknown")
    synthetic = bool(df.attrs.get("synthetic", False))

    cv = cv or TimeSeriesCV()
    metrics, model = evaluate_time_series_cv(df, cv=cv)
    windows, pue = _zone_summaries(df)

    learned_mae = metrics["learned_residual_model"]["mae_c"]
    baseline_mae = metrics["magnus_baseline"]["mae_c"]
    gate_ok = learned_mae <= MAE_THRESHOLD_C

    payload = {
        "model_version": version,
        "task": "dew_point_residual_regression",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data": {
            "source": data_source,
            "synthetic": synthetic,
            "path": df.attrs.get("path"),
            "rows": int(len(df)),
            "zones": sorted(df["zone"].unique().tolist()),
            "time_range": [
                str(df["timestamp"].min()),
                str(df["timestamp"].max()),
            ],
            "attribution": (
                "fixture sintetica generada por ml_engine.synthetic (sin licencia externa)"
                if synthetic
                else "data/silver/ (ver core/licenses.json)"
            ),
        },
        "validation": {
            "strategy": "expanding_window_time_series_cv",
            "shuffle": False,
            "n_splits": cv.n_splits,
            "min_train_frac": cv.min_train_frac,
            "metric": "mae_c",
        },
        "metrics": metrics,
        "economizer_by_zone": windows,
        "pue_by_zone": pue,
        "gate_fase1": {
            "mae_threshold_c": MAE_THRESHOLD_C,
            "learned_mae_c": learned_mae,
            "baseline_mae_c": baseline_mae,
            "passed": bool(gate_ok),
            "status": "provisional_synthetic" if synthetic else "evaluated_on_silver",
            "pending": (
                "Green AI Telemetry (cargado en data/silver/ en Fase 1) no trae "
                "clima observado: medir el MAE real con humedad/temperatura "
                "exterior observadas o punto de rocío observado del SMN "
                "horario en data/silver/ (wt-ingestion / wt-batch)."
            ),
        },
        "confidence": {
            "flag": "low" if synthetic else "medium",
            "domain_shift": True,
            "reasons": [
                "entrenado con fixtures sinteticas, no con telemetria real"
                if synthetic
                else "sin telemetria de DC argentino aun",
                "Green AI Telemetry (EE. UU.) aun no cargado: shift de dominio "
                "respecto de DCs argentinos",
                "sin validacion contra telemetria del design partner (MMP/PMF)",
            ],
        },
    }

    return export_artifacts(payload, model, version=version, out_dir=out_dir)


def export_artifacts(
    payload: dict,
    model: Pipeline,
    *,
    version: str,
    out_dir: Path | None = None,
) -> dict:
    """Escribe metrics.json + model.joblib + manifest.json en artifacts/<version>/."""
    target = (out_dir or ARTIFACTS_ROOT) / version
    target.mkdir(parents=True, exist_ok=True)

    metrics_path = target / "metrics.json"
    metrics_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    bundle = {
        "pipeline": model,
        "features": FEATURE_COLUMNS,
        "model_version": version,
        "trained_at": payload["created_at"],
        "data_source": payload["data"]["source"],
        "synthetic": payload["data"]["synthetic"],
        "mae_c": payload["metrics"]["learned_residual_model"]["mae_c"],
        "confidence_flag": payload["confidence"]["flag"],
    }
    model_path = target / "model.joblib"
    joblib.dump(bundle, model_path)

    def sha256(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    manifest = {
        "model_version": version,
        "files": {
            "metrics.json": sha256(metrics_path),
            "model.joblib": sha256(model_path),
        },
        "license_notes": (
            "Codigo: ver repositorio. Datos de entrenamiento actuales: fixtures "
            "sinteticas. Dataset productivo previsto: Green AI Data Center "
            "Telemetry (MIT) — incluir copyright/licencia MIT en el producto; "
            "clima SMN (CC BY 4.0) — atribucion obligatoria."
        ),
        "reproduce": "cd ml-engine && python -m ml_engine.train",
    }
    (target / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    try:
        payload["artifacts_dir"] = str(target.relative_to(REPO_ROOT))
    except ValueError:  # directorio fuera del repo (tmp_path en tests)
        payload["artifacts_dir"] = str(target)
    return payload


def main() -> None:  # pragma: no cover - CLI
    payload = train_and_export()
    gate = payload["gate_fase1"]
    print(f"MAE aprendido: {gate['learned_mae_c']} C (baseline Magnus: {gate['baseline_mae_c']} C)")
    print(f"Umbral: {gate['mae_threshold_c']} C -> {'PASA' if gate['passed'] else 'NO PASA'} ({gate['status']})")
    print(f"Artefactos: {payload['artifacts_dir']}")


if __name__ == "__main__":  # pragma: no cover
    main()
