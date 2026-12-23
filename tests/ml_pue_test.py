"""Tests Fase 1 — PUE estimado a partir de la ventana de economizer."""

from __future__ import annotations

import pytest

from ml_engine.loaders import load_telemetry
from ml_engine.pue import PUEConfig, PUEEstimator

IT_LOAD_KW = 100.0


def _framed_telemetry() -> tuple[PUEEstimator, "object"]:
    """Telemetria sintetica pasada por el estimador de PUE del producto."""
    telemetry = load_telemetry(allow_synthetic=True)
    estimator = PUEEstimator()
    framed = estimator.estimate_frame(
        telemetry,
        temp_col="outdoor_temp_c",
        dew_col="dew_point_c",
        it_load_kw=IT_LOAD_KW,
    )
    return estimator, framed


def test_cop_degrades_with_hot_outdoor_air():
    cfg = PUEConfig()
    assert cfg.cop(5.0) > cfg.cop(15.0) > cfg.cop(35.0) > cfg.cop(60.0)
    assert cfg.cop(60.0) >= cfg.cop_min
    assert cfg.cop(100.0) == cfg.cop_min  # piso de COP


def test_pue_ordering_free_cooling_beats_mechanical():
    """Free cooling < modo mezclado < chiller mecanico en PUE instantaneo."""
    estimator = PUEEstimator()
    free = estimator.pue("free_cooling", IT_LOAD_KW, 10.0)
    mixed = estimator.pue("mixed", IT_LOAD_KW, 20.0)
    mech_cold = estimator.pue("mechanical", IT_LOAD_KW, 10.0)
    mech_hot = estimator.pue("mechanical", IT_LOAD_KW, 32.0)

    assert 1.0 <= free < mixed < mech_cold < mech_hot
    # Free cooling: 1 + 0.04 (ventiladores) + 0.05 (overhead) = 1.09
    assert free == pytest.approx(1.09, abs=1e-9)


def test_pue_rejects_invalid_inputs():
    estimator = PUEEstimator()
    with pytest.raises(ValueError):
        estimator.pue("free_cooling", -1.0, 10.0)
    with pytest.raises(ValueError):
        estimator.pue("teletransportacion", IT_LOAD_KW, 10.0)


def test_pue_summary_over_synthetic_telemetry():
    """La telemetria sintetica produce un PUE plausible y horas sin chiller."""
    telemetry = load_telemetry(allow_synthetic=True)
    assert telemetry.attrs["synthetic"] is True
    assert set(telemetry["zone"]) == {"buenos_aires"}

    estimator, framed = _framed_telemetry()
    summary = estimator.summary(framed)

    assert summary["samples"] == len(telemetry)
    assert 1.0 < summary["pue_mean"] < 1.6
    assert summary["pue_min"] <= summary["pue_mean"] <= summary["pue_max"]
    assert 0.0 <= summary["free_cooling_fraction"] <= 1.0
    assert (framed["pue_estimated"] >= 1.0).all()
    # El chiller mecanico encendido eleva el PUE de esa muestra.
    assert framed.loc[framed["chiller_on"], "pue_estimated"].mean() > framed.loc[
        ~framed["chiller_on"], "pue_estimated"
    ].mean()


def test_estimated_cooling_matches_synthetic_measurement():
    """La potencia estimada recupera la potencia 'medida' sintetica (~3 % ruido)."""
    _, framed = _framed_telemetry()
    measured = framed["cooling_power_kw"].to_numpy()
    estimated = framed["cooling_power_kw_estimated"].to_numpy()
    mean_rel_error = abs(estimated - measured).mean() / measured.mean()
    assert mean_rel_error < 0.10
