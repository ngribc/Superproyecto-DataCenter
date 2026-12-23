"""Esquemas Pandera de las tablas validadas (Silver) que consume ml-engine.

Regla del proyecto: ml-engine solo lee datos validados (data/silver/). Mientras
no haya datos reales, las fixtures sinteticas de tests/fixtures/ pasan por el
mismo esquema para que el cambio a datos reales sea solo de origen.
"""

from __future__ import annotations

import pandas as pd
from pandera.pandas import DataFrameModel, Field
from pandera.typing import Series

__all__ = ["ClimateSilverSchema", "GreenAiTelemetrySilverSchema", "TelemetrySilverSchema"]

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


class GreenAiTelemetrySilverSchema(DataFrameModel):
    """Green AI Data Center Telemetry real (Kaggle/DeepLumiere, MIT) en Silver.

    Esquema medido sobre el dataset descargado en Fase 1 (10 000 filas, 15
    columnas), NO sobre la suposicion del contrato GreenAiTelemetryV1 de Fase 0:
    el archivo real no trae timestamp, humedad, temperatura exterior ni punto de
    rocío (ver hallazgo en ml-engine/PHASE1_REPORT.md).

    Nota de lectura: ``datacenter_region`` incluye el valor literal "NA"
    (North America), que pandas interpreta como NaN por defecto; el loader usa
    ``keep_default_na=False`` para no perder esa region.
    """

    server_type: str = Field(isin=["Compute", "Storage", "GPU", "Edge"])
    cooling_type: str = Field(isin=["Air", "Liquid", "Hybrid"])
    datacenter_region: str = Field(isin=["NA", "EU", "APAC", "ME"])
    time_of_day: str = Field(isin=["Peak", "Off-Peak", "Night"])
    workload_intensity: float = Field(ge=0.0, le=1.0)
    cpu_utilization: float = Field(ge=0.0, le=100.0)
    memory_utilization: float = Field(ge=0.0, le=100.0)
    network_throughput_gbps: float = Field(ge=0.0)
    inlet_temperature_c: float = Field(ge=0.0, le=60.0)
    cooling_efficiency: float = Field(ge=0.0, le=1.0)
    power_consumption_kw: float = Field(ge=0.0)
    carbon_emission_kg: float = Field(ge=0.0)
    compute_cost_usd: float = Field(ge=0.0)
    pue: float = Field(ge=1.0, le=5.0)
    energy_efficiency_class: str = Field(isin=["High", "Medium", "Low"])

    class Config:
        strict = True
        ordered = True
