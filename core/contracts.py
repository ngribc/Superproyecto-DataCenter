"""Contratos de datos versionados de EcoGrid DC Argentina (Fase 0).

Cada fuente externa tiene un modelo Pydantic versionado. Version 1 = esquema
inicial; cualquier cambio que rechace payloads que antes eran validos (o que
elimine/renombre campos) exige una nueva version explicita (V2) y una
migracion documentada, nunca un breaking change silencioso.

Fuentes cubiertas: CAMMESA, SMN, GUMA, SNIH, INA, Green AI Telemetry.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field

__all__ = [
    "CONTRACT_VERSIONS",
    "CONTRACTS",
    "CammresaMatrizEnergeticaV1",
    "ContractV1",
    "GumaDemandaV1",
    "GreenAiTelemetryV1",
    "InaAlertaHidrologicaV1",
    "SmnClimaHorarioV1",
    "SniHEstacionV1",
]


class ContractV1(BaseModel):
    """Base de los contratos v1: estrictos (sin campos extra) y versionados."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    schema_version: ClassVar[str] = "1"


class CammresaMatrizEnergeticaV1(ContractV1):
    """Matriz energetica CAMMESA (datos.gob.ar) - horas de generacion/demanda."""

    fecha: date
    hora: int = Field(ge=0, le=23, description="Hora del dia (0-23)")
    demanda_total_mw: float = Field(ge=0)
    generacion_solar_mw: float = Field(ge=0, default=0)
    generacion_eolica_mw: float = Field(ge=0, default=0)
    generacion_termica_mw: float = Field(ge=0, default=0)
    generacion_hidraulica_mw: float = Field(ge=0, default=0)
    generacion_nuclear_mw: float = Field(ge=0, default=0)
    fuente: str = "datos.gob.ar"


class SmnClimaHorarioV1(ContractV1):
    """Clima horario SMN (datos.gob.ar) - insumo del Motor 2 (free cooling)."""

    fecha_hora: datetime
    estacion: str = Field(min_length=1)
    provincia: str = Field(min_length=1)
    temperatura_c: float
    humedad_relativa_pct: float = Field(ge=0, le=100)
    punto_rocio_c: float | None = None
    presion_hpa: float | None = None
    velocidad_viento_kmh: float | None = Field(default=None, ge=0)
    precipitacion_mm: float | None = Field(default=None, ge=0)
    fuente: str = "smn"


class GumaDemandaV1(ContractV1):
    """Demanda GUMA / Secretaria de Energia (datos.gob.ar) - Motor 1 advisory."""

    fecha: date
    banda_tarifaria: Literal["valle", "medio", "punta"]
    demanda_mw: float = Field(ge=0)
    tarifa_ars_kwh: float | None = Field(default=None, ge=0)
    fuente: str = "guma"


class SniHEstacionV1(ContractV1):
    """Estacion SNIH (snih.hidricosargentina.gob.ar) - dimension agua/WUE."""

    estacion_id: str = Field(min_length=1)
    estacion_nombre: str = Field(min_length=1)
    fecha: date
    caudal_m3_s: float | None = Field(default=None, ge=0)
    nivel_m: float | None = None
    temperatura_agua_c: float | None = None
    calidad_agua: str | None = None
    fuente: str = "snih"


class InaAlertaHidrologicaV1(ContractV1):
    """Alerta hidrologica INA / SIyAH (alerta.ina.gob.ar) - WUE y cuencas."""

    estacion_id: str = Field(min_length=1)
    fecha_hora: datetime
    caudal_m3_s: float | None = Field(default=None, ge=0)
    nivel_m: float | None = None
    estado_alerta: Literal["sin_alerta", "alerta", "sobrepaso", "sin_datos"]
    fuente: str = "ina"


class GreenAiTelemetryV1(ContractV1):
    """Green AI Data Center Telemetry (Kaggle, MIT) - PoC Motor 2 / ML."""

    timestamp: datetime
    pue: float = Field(ge=1.0, le=5.0, description="Power Usage Effectiveness")
    it_load_kw: float = Field(ge=0)
    cooling_power_kw: float = Field(ge=0)
    total_power_kw: float = Field(ge=0)
    outdoor_temp_c: float | None = None
    humidity_pct: float | None = Field(default=None, ge=0, le=100)
    fuente: str = "green_ai_telemetry"


#: Contratos activos por clave de fuente.
CONTRACTS: dict[str, type[ContractV1]] = {
    "cammresa": CammresaMatrizEnergeticaV1,
    "smn": SmnClimaHorarioV1,
    "guma": GumaDemandaV1,
    "snih": SniHEstacionV1,
    "ina": InaAlertaHidrologicaV1,
    "green_ai_telemetry": GreenAiTelemetryV1,
}

#: Version vigente de cada contrato. Solo se incrementa con migracion explicita.
CONTRACT_VERSIONS: dict[str, str] = {
    key: contract.schema_version for key, contract in CONTRACTS.items()
}
