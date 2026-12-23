"""Tests Fase 1 — fisica del Motor 2: punto de rocio, entalpia y zonas."""

from __future__ import annotations

import math

import pytest

from ml_engine.physics import (
    dew_point_magnus_c,
    enthalpy_kj_kg,
    humidity_ratio_kg_kg,
    saturation_vapor_pressure_hpa,
)
from ml_engine.zones import ZONE_IDS, enthalpy_por_zona, get_zone, list_zones


def test_dew_point_reference_20c_50rh():
    """Magnus/Tetens: 20 C y 50 % HR -> ~9.3 C de rocio (tabla de referencia)."""
    assert dew_point_magnus_c(20.0, 50.0) == pytest.approx(9.26, abs=0.15)


def test_dew_point_saturated_equals_air_temperature():
    """A 100 % de HR el punto de rocio es la temperatura de bulbo seco."""
    for temp in (-10.0, 0.0, 15.0, 35.0):
        assert dew_point_magnus_c(temp, 100.0) == pytest.approx(temp, abs=1e-9)


def test_dew_point_monotonic_in_humidity_and_temperature():
    """Mas humedad o mas temperatura -> punto de rocio mayor (monotonía)."""
    assert dew_point_magnus_c(25.0, 70.0) > dew_point_magnus_c(25.0, 40.0)
    assert dew_point_magnus_c(30.0, 60.0) > dew_point_magnus_c(10.0, 60.0)


def test_dew_point_rejects_out_of_range_inputs():
    with pytest.raises(ValueError):
        dew_point_magnus_c(25.0, 0.0)
    with pytest.raises(ValueError):
        dew_point_magnus_c(25.0, 120.0)
    with pytest.raises(ValueError):
        dew_point_magnus_c(120.0, 50.0)


def test_enthalpy_reference_and_physical_bounds():
    """25 C / 50 % HR -> ~50 kJ/kg; el aire frio y seco tiene entalpia baja."""
    assert enthalpy_kj_kg(25.0, 50.0) == pytest.approx(50.25, abs=0.5)
    assert enthalpy_kj_kg(35.0, 80.0) > enthalpy_kj_kg(5.0, 30.0)
    assert humidity_ratio_kg_kg(25.0, 50.0) == pytest.approx(0.0099, abs=0.001)


def test_saturation_vapor_pressure_reference():
    """6.112 hPa a 0 C (definicion del ajuste de Magnus)."""
    assert saturation_vapor_pressure_hpa(0.0) == pytest.approx(6.112, abs=1e-6)
    # ~62.3 hPa a 37 C (tabla de vapor saturado sobre agua).
    assert saturation_vapor_pressure_hpa(37.0) == pytest.approx(62.3, abs=1.5)


def test_zones_cover_plan_and_expose_design_enthalpy():
    """Las 3 zonas del plan existen y sus entalpias de diseno son coherentes."""
    assert ZONE_IDS == ("neuquen_patagonia", "rosario_litoral", "buenos_aires")
    for zone in list_zones():
        assert zone.design_enthalpy_summer_kj_kg > zone.design_enthalpy_winter_kj_kg
        assert -40.0 < zone.annual_mean_temp_c < 30.0
    # Patagonia (mas seca) debe tener entalpia de verano menor que el Litoral (humedo).
    assert (
        get_zone("neuquen_patagonia").design_enthalpy_summer_kj_kg
        < get_zone("rosario_litoral").design_enthalpy_summer_kj_kg
    )


def test_enthalpy_por_zona_validates_zone():
    value = enthalpy_por_zona("buenos_aires", 25.0, 60.0)
    assert math.isfinite(value)
    with pytest.raises(KeyError):
        enthalpy_por_zona("cuyo", 25.0, 60.0)
