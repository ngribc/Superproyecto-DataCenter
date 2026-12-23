"""Contratos de datos versionados de EcoGrid DC Argentina (Fase 0).

Cada fuente externa tiene un modelo Pydantic versionado. Version 1 = esquema
inicial; cualquier cambio que rechace payloads que antes eran validos (o que
elimine/renombre campos) exige una nueva version explicita (V2) y una
migracion documentada, nunca un breaking change silencioso.

Fuentes cubiertas: CAMMESA, SMN, GUMA, SNIH, INA, Green AI Telemetry (v1) y
el esquema real publicado en Kaggle del mismo dataset (contrato nuevo
GreenAiTelemetryRealV1, Fase 1).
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
    "GreenAiTelemetryRealV1",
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
    """Green AI Data Center Telemetry (Kaggle, MIT) - PoC Motor 2 / ML.

    Esquema esperado de una telemetria de DC con clima exterior (lo que el
    Motor 2 necesita en MMP/PMF). Se mantiene intacto: no se rompe payloads
    validos. Para el archivo real publicado en Kaggle ver
    ``GreenAiTelemetryRealV1``.
    """

    timestamp: datetime
    pue: float = Field(ge=1.0, le=5.0, description="Power Usage Effectiveness")
    it_load_kw: float = Field(ge=0)
    cooling_power_kw: float = Field(ge=0)
    total_power_kw: float = Field(ge=0)
    outdoor_temp_c: float | None = None
    humidity_pct: float | None = Field(default=None, ge=0, le=100)
    fuente: str = "green_ai_telemetry"


class GreenAiTelemetryRealV1(ContractV1):
    """Esquema REAL del dataset Green AI Data Center Telemetry (Fase 1).

    Medido sobre el archivo descargado de Kaggle (DeepLumiere, MIT):
    10 000 filas x 15 columnas, sin timestamp, humedad, temperatura exterior ni
    punto de rocío (ver ml-engine/PHASE1_REPORT.md). Contrato NUEVO y no V2:
    GreenAiTelemetryV1 sigue vigente para la fuente con clima exterior, y las
    dos claves coexisten en CONTRACTS sin breaking change.

    Nota: ``datacenter_region`` incluye el valor literal "NA" (North America);
    al leer el CSV hay que usar ``keep_default_na=False``.
    """

    server_type: Literal["Compute", "Storage", "GPU", "Edge"]
    cooling_type: Literal["Air", "Liquid", "Hybrid"]
    datacenter_region: Literal["NA", "EU", "APAC", "ME"]
    time_of_day: Literal["Peak", "Off-Peak", "Night"]
    workload_intensity: float = Field(ge=0, le=1)
    cpu_utilization: float = Field(ge=0, le=100)
    memory_utilization: float = Field(ge=0, le=100)
    network_throughput_gbps: float = Field(ge=0)
    inlet_temperature_c: float = Field(
        ge=0, le=60, description="Temperatura de aire de entrada al rack"
    )
    cooling_efficiency: float = Field(ge=0, le=1)
    power_consumption_kw: float = Field(ge=0)
    carbon_emission_kg: float = Field(ge=0)
    compute_cost_usd: float = Field(ge=0)
    pue: float = Field(ge=1.0, le=5.0, description="Power Usage Effectiveness")
    energy_efficiency_class: Literal["High", "Medium", "Low"]


#: Contratos activos por clave de fuente.
CONTRACTS: dict[str, type[ContractV1]] = {
    "cammresa": CammresaMatrizEnergeticaV1,
    "smn": SmnClimaHorarioV1,
    "guma": GumaDemandaV1,
    "snih": SniHEstacionV1,
    "ina": InaAlertaHidrologicaV1,
    "green_ai_telemetry": GreenAiTelemetryV1,
    #: Esquema real del archivo de Kaggle (contrato nuevo, Fase 1).
    "green_ai_telemetry_real": GreenAiTelemetryRealV1,
}

#: Version vigente de cada contrato. Solo se incrementa con migracion explicita.
CONTRACT_VERSIONS: dict[str, str] = {
    key: contract.schema_version for key, contract in CONTRACTS.items()
}
