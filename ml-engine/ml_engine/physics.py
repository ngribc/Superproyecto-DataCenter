"""Punto de rocio y entalpia exterior — formula de Magnus/Tetens.

Modelo fisico (baseline) del Motor 2. Corresponde a la Fase 1 del plan
(.kilo/plans/1797978537939-ecogrid-pmf-mmp-trl.md): punto de rocio y entalpia
exterior por zona para decidir ventanas de economizer.

Referencias: Magnus (1882) / Tetens (1930), ajuste Alduchov & Eskridge (1996)
para vapor saturado sobre agua; entalpia h = 1.006*T + W*(2501 + 1.86*T) con
W = 0.621945 * pv / (p - pv) (ASHRAE).

Todo el modulo es deterministico y sin dependencias externas: es el modelo que
el modelo aprendido (ml_engine.train) corrige como residuo.
"""

from __future__ import annotations

import math

__all__ = [
    "MAGNUS_ALPHA",
    "MAGNUS_BETA",
    "dew_point_magnus_c",
    "enthalpy_kj_kg",
    "humidity_ratio_kg_kg",
    "saturation_vapor_pressure_hpa",
    "vapor_pressure_hpa",
]

#: Constantes del ajuste de Magnus sobre agua (Alduchov & Eskridge, 1996).
MAGNUS_ALPHA = 17.62
MAGNUS_BETA = 243.12

#: Presion atmosferica estandar de referencia (hPa).
STANDARD_PRESSURE_HPA = 1013.25


def _check_temp(temp_c: float) -> float:
    if not -90.0 <= temp_c <= 70.0:
        raise ValueError(f"temperatura fuera de rango valido: {temp_c}")
    return float(temp_c)


def _check_rh(rh_pct: float) -> float:
    if not 0.0 < rh_pct <= 100.0:
        raise ValueError(f"humedad relativa fuera de rango (0, 100]: {rh_pct}")
    return float(rh_pct)


def saturation_vapor_pressure_hpa(temp_c: float) -> float:
    """Presion de vapor saturado (hPa) a temperatura de bulbo seco."""
    t = _check_temp(temp_c)
    return 6.112 * math.exp(MAGNUS_ALPHA * t / (MAGNUS_BETA + t))


def vapor_pressure_hpa(temp_c: float, rh_pct: float) -> float:
    """Presion de vapor real (hPa) a partir de temperatura y HR."""
    return saturation_vapor_pressure_hpa(temp_c) * _check_rh(rh_pct) / 100.0


def dew_point_magnus_c(temp_c: float, rh_pct: float) -> float:
    """Punto de rocio (C) con Magnus/Tetens.

    gamma = ln(HR/100) + alpha*T/(beta+T);  Td = beta*gamma/(alpha-gamma)
    """
    t = _check_temp(temp_c)
    rh = _check_rh(rh_pct)
    gamma = math.log(rh / 100.0) + MAGNUS_ALPHA * t / (MAGNUS_BETA + t)
    return MAGNUS_BETA * gamma / (MAGNUS_ALPHA - gamma)


def humidity_ratio_kg_kg(
    temp_c: float, rh_pct: float, pressure_hpa: float = STANDARD_PRESSURE_HPA
) -> float:
    """Razon de humedad W (kg agua / kg aire seco)."""
    if pressure_hpa <= 0:
        raise ValueError(f"presion invalida: {pressure_hpa}")
    pv = vapor_pressure_hpa(temp_c, rh_pct)
    if pv >= pressure_hpa:
        raise ValueError("vapor parcial >= presion total: condicion no fisica")
    return 0.621945 * pv / (pressure_hpa - pv)


def enthalpy_kj_kg(
    temp_c: float, rh_pct: float, pressure_hpa: float = STANDARD_PRESSURE_HPA
) -> float:
    """Entalpia del aire exterior (kJ/kg seco), modelo ASHRAE."""
    t = _check_temp(temp_c)
    w = humidity_ratio_kg_kg(t, rh_pct, pressure_hpa)
    return 1.006 * t + w * (2501.0 + 1.86 * t)
