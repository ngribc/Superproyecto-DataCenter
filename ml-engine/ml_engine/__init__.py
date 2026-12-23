"""ml-engine — Motor 2 (Free Cooling Predictivo) de EcoGrid DC Argentina.

Fase 1 (PoC, TRL 3): punto de rocío y entalpía exterior por zona, ventana de
economizer y PUE estimado, con validación temporal y artefactos versionados.

Reglas (CONTEXT.md): solo se leen datos validados de ``data/silver/``; nunca
``data/raw/``. Mientras no haya datos reales se usan fixtures sintéticas de
``tests/fixtures/`` (marcadas), con la misma interfaz de carga.
"""

from __future__ import annotations

from .economizer import (
    EconomizerConfig,
    EconomizerController,
    EconomizerDecision,
    evaluate_series,
    window_summary,
)
from .loaders import NoValidatedDataError, load_climate, load_fixture, load_telemetry
from .physics import dew_point_magnus_c, enthalpy_kj_kg
from .pue import PUEConfig, PUEEstimator
from .zones import ZONE_IDS, ZONES, Zone, enthalpy_por_zona, get_zone, list_zones

#: ml_engine.train se importa de forma perezosa para que
#: ``python -m ml_engine.train`` no duplique el modulo.
_LAZY_TRAIN = {
    "MAE_THRESHOLD_C",
    "TimeSeriesCV",
    "evaluate_time_series_cv",
    "train_and_export",
}


def __getattr__(name: str):
    if name in _LAZY_TRAIN:
        from . import train

        return getattr(train, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "EconomizerConfig",
    "EconomizerController",
    "EconomizerDecision",
    "MAE_THRESHOLD_C",
    "NoValidatedDataError",
    "PUEConfig",
    "PUEEstimator",
    "TimeSeriesCV",
    "ZONE_IDS",
    "ZONES",
    "Zone",
    "dew_point_magnus_c",
    "enthalpy_kj_kg",
    "enthalpy_por_zona",
    "evaluate_series",
    "evaluate_time_series_cv",
    "get_zone",
    "list_zones",
    "load_climate",
    "load_fixture",
    "load_telemetry",
    "train_and_export",
    "window_summary",
]
