"""Esquemas Pandera de las tablas validadas (Silver) que consume ml-engine.

Regla del proyecto: ml-engine solo lee datos validados (data/silver/). Mientras
no haya datos reales, las fixtures sinteticas de tests/fixtures/ pasan por el
mismo esquema para que el cambio a datos reales sea solo de origen.
"""

from __future__ import annotations

import pandas as pd
from pandera.pandas import DataFrameModel, Field
from pandera.typing import Series

__all__ = ["ClimateSilverSchema", "TelemetrySilverSchema"]

ZONES = ("neuquen_patagonia", "rosario_litoral", "buenos_aires")


class ClimateSilverSchema(DataFrameModel):
    """Clima horario validado (contrato Pandera del Motor 2).

    Columnas alineadas con core.contracts.SmnClimaHorarioV1 (fecha_hora,
    temperatura_c, humedad_relativa_pct) mas la zona del modelo.
    """

    timestamp: Series[pd.Timestamp]
    zone: str = Field(nullable=False, isin=list(ZONES))
    temp_c: float = Field(ge=-90.0, le=70.0)
    rh_pct: float = Field(gt=0.0, le=100.0)
    #: Punto de rocio observado (opcional: si falta, el modelo usa Magnus).
    dew_point_c: Series[float] = Field(nullable=True, required=False, ge=-90.0, le=70.0)
    #: True solo en fixtures sinteticas de desarrollo (nunca en silver real).
    synthetic: Series[bool] = Field(nullable=True, required=False)

    class Config:
        strict = True
        ordered = True


class TelemetrySilverSchema(DataFrameModel):
    """Telemetria DC validada (alineada con core.contracts.GreenAiTelemetryV1)."""

    timestamp: Series[pd.Timestamp]
    zone: str = Field(nullable=False, isin=list(ZONES))
    it_load_kw: float = Field(ge=0.0)
    cooling_power_kw: float = Field(ge=0.0)
    outdoor_temp_c: float = Field(ge=-90.0, le=70.0)
    rh_pct: float = Field(gt=0.0, le=100.0)
    #: Punto de rocio exterior (opcional, alineado con SmnClimaHorarioV1).
    dew_point_c: Series[float] = Field(nullable=True, required=False, ge=-90.0, le=70.0)
    #: True solo en fixtures sinteticas de desarrollo (nunca en silver real).
    synthetic: Series[bool] = Field(nullable=True, required=False)

    class Config:
        strict = True
        ordered = True
