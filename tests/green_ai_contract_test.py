"""Tests Fase 1 — contratos de Green AI: v1 intacto + esquema real nuevo.

Regla de versionado (CONTEXT.md): sin breaking changes sin migracion
explicita. Por eso el esquema real de Kaggle entra como contrato NUEVO
(``GreenAiTelemetryRealV1``, clave ``green_ai_telemetry_real``) y
``GreenAiTelemetryV1`` sigue igual, aceptando y rechazando lo mismo que antes.
"""

from __future__ import annotations

import pytest

from core.contracts import (
    CONTRACT_VERSIONS,
    CONTRACTS,
    GreenAiTelemetryRealV1,
    GreenAiTelemetryV1,
)
from ml_engine.loaders import load_green_ai_telemetry

#: Payload v1 (telemetria con clima exterior): el que ya existia en Fase 0.
V1_PAYLOAD = {
    "timestamp": "2026-12-22T14:00:00",
    "pue": 1.45,
    "it_load_kw": 420.0,
    "cooling_power_kw": 95.0,
    "total_power_kw": 640.0,
    "outdoor_temp_c": 31.2,
    "humidity_pct": 44.0,
}

#: Payload real del archivo de Kaggle (15 columnas, sin clima exterior).
REAL_PAYLOAD = {
    "server_type": "Compute",
    "cooling_type": "Air",
    "datacenter_region": "NA",
    "time_of_day": "Peak",
    "workload_intensity": 0.369,
    "cpu_utilization": 31.054,
    "memory_utilization": 60.041,
    "network_throughput_gbps": 18.391,
    "inlet_temperature_c": 24.524,
    "cooling_efficiency": 0.883,
    "power_consumption_kw": 58.524,
    "carbon_emission_kg": 34.783,
    "compute_cost_usd": 3.788,
    "pue": 1.594,
    "energy_efficiency_class": "Low",
}


def test_registry_has_both_green_ai_contracts_at_v1():
    """Las dos claves coexisten en CONTRACTS/CONTRACT_VERSIONS, ambas en v1."""
    assert CONTRACTS["green_ai_telemetry"] is GreenAiTelemetryV1
    assert CONTRACTS["green_ai_telemetry_real"] is GreenAiTelemetryRealV1
    assert CONTRACT_VERSIONS["green_ai_telemetry"] == "1"
    assert CONTRACT_VERSIONS["green_ai_telemetry_real"] == "1"
    assert GreenAiTelemetryV1.schema_version == GreenAiTelemetryRealV1.schema_version == "1"


def test_v1_contract_behaviour_is_unchanged():
    """Sin breaking change: v1 sigue aceptando lo suyo y rechazando lo real."""
    v1 = GreenAiTelemetryV1.model_validate(V1_PAYLOAD)
    assert v1.pue == 1.45 and v1.humidity_pct == 44.0
    with pytest.raises(Exception):
        GreenAiTelemetryV1.model_validate(REAL_PAYLOAD)  # campos que no conoce
    with pytest.raises(Exception):
        GreenAiTelemetryV1.model_validate({**V1_PAYLOAD, "campo_inesperado": 1})
    # valores invalidos siguen rechazados
    with pytest.raises(Exception):
        GreenAiTelemetryV1.model_validate({**V1_PAYLOAD, "pue": 0.9})


def test_real_contract_accepts_real_payload_and_rejects_v1():
    """El contrato real acepta el esquema de Kaggle y no acepta el v1."""
    model = GreenAiTelemetryRealV1.model_validate(REAL_PAYLOAD)
    assert model.datacenter_region == "NA"  # region literal, no NaN
    assert model.model_dump()  # serializa limpio
    with pytest.raises(Exception):
        GreenAiTelemetryRealV1.model_validate(V1_PAYLOAD)
    with pytest.raises(Exception):
        GreenAiTelemetryRealV1.model_validate(
            {**REAL_PAYLOAD, "campo_inesperado": 1}
        )  # extra="forbid"


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("pue", 0.9),               # PUE < 1 es fisicamente invalido
        ("server_type", "Quantum"),  # categoria inexistente
        ("datacenter_region", "LATAM"),
        ("cpu_utilization", 120.0),  # > 100 %
        ("workload_intensity", 1.5),  # fuera de [0, 1]
        ("inlet_temperature_c", 90.0),
    ],
)
def test_real_contract_rejects_out_of_domain_values(field, bad_value):
    with pytest.raises(Exception):
        GreenAiTelemetryRealV1.model_validate({**REAL_PAYLOAD, field: bad_value})


def test_real_contract_matches_pandera_silver_schema():
    """El contrato Pydantic y el esquema Pandera de Silver describen lo mismo."""
    from ml_engine.schemas import GreenAiTelemetrySilverSchema

    pydantic_fields = set(GreenAiTelemetryRealV1.model_fields)
    pandera_columns = set(GreenAiTelemetrySilverSchema.to_schema().columns)
    assert pydantic_fields == pandera_columns, (
        f"desalineados: solo pydantic={pydantic_fields - pandera_columns}, "
        f" solo pandera={pandera_columns - pydantic_fields}"
    )


def test_real_silver_rows_validate_with_the_contract():
    """Las 10 000 filas reales en data/silver/ pasan el contrato nuevo."""
    df = load_green_ai_telemetry()
    failures: list[str] = []
    for i, row in enumerate(df.to_dict(orient="records")):
        try:
            GreenAiTelemetryRealV1.model_validate(row)
        except Exception as exc:  # noqa: BLE001 - queremos ver todas las filas
            failures.append(f"fila {i}: {exc}")
            if len(failures) > 3:
                break
    assert not failures, failures[:4]
    assert len(df) == 10000
