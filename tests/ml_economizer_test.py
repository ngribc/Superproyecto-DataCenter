"""Tests Fase 1 — ventana de economizer (cuando apagar el chiller / abrir compuertas)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import pytest

from ml_engine.economizer import (
    EconomizerConfig,
    EconomizerController,
    evaluate_series,
    window_summary,
)
from ml_engine.loaders import load_climate
from ml_engine.physics import dew_point_magnus_c
from ml_engine.zones import ZONE_IDS

DAY = datetime(2025, 7, 1, 12, 0)


def test_free_cooling_when_outdoor_air_is_cold_and_dry():
    """Aire exterior frio y seco -> compuertas 100 % y chiller apagado."""
    decision = EconomizerController().evaluate(DAY, 8.0, dew_point_magnus_c(8.0, 50.0))
    assert decision.mode == "free_cooling"
    assert decision.chiller_on is False
    assert decision.damper_open_pct == 100.0
    assert decision.free_cooling_available is True


def test_mechanical_when_dew_point_above_limit():
    """Punto de rocio exterior alto -> cerrar compuertas (evitar condensacion)."""
    decision = EconomizerController().evaluate(DAY, 20.0, 15.0)
    assert decision.mode == "mechanical"
    assert decision.chiller_on is True
    assert decision.damper_open_pct == 0.0
    assert decision.reason == "dew_point_above_limit"


def test_mechanical_freeze_protection_and_too_hot():
    """Por debajo del minimo seguro o demasiado calor -> chiller mecanico."""
    cold = EconomizerController().evaluate(DAY, -5.0, -8.0)
    assert cold.mode == "mechanical" and cold.reason == "freeze_protection"
    hot = EconomizerController().evaluate(DAY, 30.0, 10.0)
    assert hot.mode == "mechanical" and hot.reason == "outdoor_too_hot"


def test_mixed_band_between_free_and_mechanical_limits():
    """Temperatura intermedia -> aire mezclado, chiller aun apagado."""
    decision = EconomizerController().evaluate(DAY, 20.0, dew_point_magnus_c(20.0, 50.0))
    assert decision.mode == "mixed"
    assert decision.chiller_on is False
    assert 0.0 < decision.damper_open_pct < 100.0


def test_hysteresis_prevents_short_cycling_around_threshold():
    """Oscilar alrededor del umbral no cambia de modo en cada muestra."""
    cfg = EconomizerConfig(hysteresis_k=1.0, min_hold_hours=0)
    controller = EconomizerController(config=cfg)
    dew = dew_point_magnus_c(15.0, 50.0)
    modes = []
    for i in range(6):
        temp = 15.4 if i % 2 == 0 else 14.6  # cruza el umbral de 15 C
        modes.append(controller.evaluate(DAY + timedelta(hours=i), temp, dew).mode)
    # entra en free solo si baja de 14 C; con histesis se queda en mixed
    assert modes[0] == "mixed"
    assert len(set(modes)) == 1, modes


def test_min_hold_delays_comfort_transition_but_not_safety():
    """La permanencia minima frena transiciones de confort, no las de seguridad."""
    cfg = EconomizerConfig(min_hold_hours=2, hysteresis_k=0.0)
    controller = EconomizerController(config=cfg)
    controller.evaluate(DAY, 20.0, 5.0)  # mixed
    held = controller.evaluate(DAY + timedelta(hours=1), 5.0, 0.0)
    assert held.mode == "mixed" and held.reason == "min_hold_active"
    late = controller.evaluate(DAY + timedelta(hours=3), 5.0, 0.0)
    assert late.mode == "free_cooling"
    # seguridad (dew point alto) ignora min_hold
    danger = controller.evaluate(DAY + timedelta(hours=4), 20.0, 16.0)
    assert danger.mode == "mechanical"


def test_config_rejects_incoherent_thresholds():
    with pytest.raises(ValueError):
        EconomizerConfig(free_cooling_max_temp_c=30.0, mixed_max_temp_c=24.0)


def _frame(temp: float, dew: float, hours: int = 4) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "timestamp": pd.date_range(DAY, periods=hours, freq="h"),
            "temp_c": [temp] * hours,
            "dew_point_c": [dew] * hours,
        }
    )


def test_economizer_window_is_reproducible_and_deterministic():
    """Mismas entradas -> misma ventana (requisito de reproducibilidad)."""
    df = _frame(temp=6.0, dew=0.0)
    first = evaluate_series(df)
    second = evaluate_series(df)
    assert first["mode"].tolist() == second["mode"].tolist() == ["free_cooling"] * 4
    summary = window_summary(first)
    assert summary["free_cooling"]["hours"] == 4
    assert summary["mechanical"]["fraction"] == 0.0


def test_economizer_window_reproducible_for_three_zones():
    """Gate Fase 1: ventana reproducible para Neuquen, Rosario y Buenos Aires."""
    climate = load_climate(allow_synthetic=True)
    assert climate.attrs["synthetic"] is True

    for zone_id in ZONE_IDS:
        zone_df = climate[climate["zone"] == zone_id].sort_values("timestamp")
        run_a = evaluate_series(zone_df)
        run_b = evaluate_series(zone_df)
        assert run_a["mode"].tolist() == run_b["mode"].tolist()

        summary = window_summary(run_a)
        assert sum(v["hours"] for v in summary.values()) == len(zone_df)
        # Las 3 zonas usan free cooling en alguna parte del anio.
        assert summary["free_cooling"]["hours"] > 0
        assert summary["mechanical"]["hours"] > 0
