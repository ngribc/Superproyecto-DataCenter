"""Tests de Fase 0: contratos Pydantic versionados + gobernanza de licencias.

Gate del plan (.kilo/plans/1797978537939-ecogrid-pmf-mmp-trl.md, Fase 0):
- core/ importa;
- los contratos estan versionados en v1 por fuente;
- core/licenses.json existe, parsea y cubre el 100% de los datasets del README
  (y la matriz completa del plan, incluida la cuarentena en data/experimental/).
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pytest

from core.contracts import (
    CONTRACT_VERSIONS,
    CONTRACTS,
    CammresaMatrizEnergeticaV1,
    GumaDemandaV1,
    GreenAiTelemetryRealV1,
    GreenAiTelemetryV1,
    InaAlertaHidrologicaV1,
    SmnClimaHorarioV1,
    SniHEstacionV1,
)

ROOT = Path(__file__).resolve().parents[1]
LICENSES_PATH = ROOT / "core" / "licenses.json"
README_PATH = ROOT / "README.md"
DATASETS_MD_PATH = ROOT / "DataCenterDatasets.MD"

#: Los 11 datasets de la matriz de licencias del plan (Fase 0, seccion 6).
PLAN_DATASET_IDS = {
    "cammresa_matriz_energetica",
    "smn_clima_horario",
    "guma_demanda",
    "green_ai_telemetry",
    "global_dc_energy_footprints",
    "snih",
    "ina_alerta_hidrologica",
    "disponibilidad_agua",
    "binas",
    "cooling_tower_optimization",
    "data_center_cold_source_control",
}

QUARANTINE_IDS = {"cooling_tower_optimization", "data_center_cold_source_control"}

#: Marcadores de cada dataset en README.md (o DataCenterDatasets.MD para los
#: datasets que solo se listan ahi). Normalizados con _norm() antes de comparar.
README_MARKERS = {
    "cammresa_matriz_energetica": ("cammesa",),
    "smn_clima_horario": ("smn", "servicio meteorologico nacional"),
    "guma_demanda": ("guma",),
    "green_ai_telemetry": ("green ai telemetry", "green ai data center telemetry"),
    "snih": ("snih", "sistema nacional de informacion hidrica"),
    "ina_alerta_hidrologica": ("siyah", "alerta hidrologico ina"),
    "disponibilidad_agua": ("disponibilidad de agua",),
    "binas": ("binas",),
}

#: Datasets que no aparecen en README.md pero si en DataCenterDatasets.MD.
DATASETS_MD_MARKERS = {
    "global_dc_energy_footprints": ("global data centre energy footprints",),
    "cooling_tower_optimization": ("cooling tower optimization",),
    "data_center_cold_source_control": ("data center cold source control",),
}

VALID_SAMPLES: dict[str, dict] = {
    "cammresa": {
        "fecha": "2026-12-22",
        "hora": 14,
        "demanda_total_mw": 38500.0,
        "generacion_solar_mw": 4200.0,
        "generacion_eolica_mw": 1800.0,
        "generacion_termica_mw": 21000.0,
        "generacion_hidraulica_mw": 9500.0,
        "generacion_nuclear_mw": 2000.0,
    },
    "smn": {
        "fecha_hora": "2026-12-22T14:00:00",
        "estacion": "AERO. ORDOÑEZ",
        "provincia": "Neuquén",
        "temperatura_c": 28.4,
        "humedad_relativa_pct": 31.0,
        "punto_rocio_c": 9.1,
        "velocidad_viento_kmh": 14.0,
        "precipitacion_mm": 0.0,
    },
    "guma": {
        "fecha": "2026-12-22",
        "banda_tarifaria": "valle",
        "demanda_mw": 120.5,
        "tarifa_ars_kwh": 45.0,
    },
    "snih": {
        "estacion_id": "12001",
        "estacion_nombre": "Paraná - Puerto",
        "fecha": "2026-12-22",
        "caudal_m3_s": 15400.0,
        "nivel_m": 2.3,
        "temperatura_agua_c": 24.7,
    },
    "ina": {
        "estacion_id": "1705401",
        "fecha_hora": "2026-12-22T14:00:00",
        "caudal_m3_s": 16100.0,
        "nivel_m": 3.1,
        "estado_alerta": "sin_alerta",
    },
    "green_ai_telemetry": {
        "timestamp": "2026-12-22T14:00:00",
        "pue": 1.45,
        "it_load_kw": 420.0,
        "cooling_power_kw": 95.0,
        "total_power_kw": 640.0,
        "outdoor_temp_c": 31.2,
        "humidity_pct": 44.0,
    },
    # Esquema REAL del archivo de Kaggle (contrato nuevo de Fase 1).
    "green_ai_telemetry_real": {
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
    },
}


def _norm(text: str) -> str:
    """Minusculas sin acentos ni signos: para comparar textos en espanol."""
    text = unicodedata.normalize("NFKD", text).lower()
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _load_licenses() -> dict:
    assert LICENSES_PATH.exists(), (
        f"{LICENSES_PATH} no existe: el registro de licencias es requisito "
        "previo a que ingestion-api baje datos."
    )
    data = json.loads(LICENSES_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict) and "datasets" in data
    return data


# ---------------------------------------------------------------- core import


def test_core_package_imports():
    """Gate Fase 0: core/ compila e importa y registra los contratos v1."""
    import core  # noqa: F401

    assert set(CONTRACTS) == set(VALID_SAMPLES)
    assert all(v == "1" for v in CONTRACT_VERSIONS.values())


# ------------------------------------------------------------ licencias json


def test_licenses_json_exists_and_parses():
    data = _load_licenses()
    ids = {entry["id"] for entry in data["datasets"]}
    assert len(ids) == len(data["datasets"]), "ids duplicados en licenses.json"
    assert PLAN_DATASET_IDS <= ids, (
        f"faltan datasets de la matriz del plan: {PLAN_DATASET_IDS - ids}"
    )


def test_licenses_entries_have_required_fields():
    required = {
        "id",
        "dataset",
        "origen",
        "licencia",
        "uso_comercial",
        "atribucion_requerida",
        "gate",
        "capa_destino",
    }
    for entry in _load_licenses()["datasets"]:
        missing = required - set(entry)
        assert not missing, f"{entry.get('id', entry)} sin campos: {sorted(missing)}"
        assert entry["gate"] in {"productivo", "cuarentena-experimental"}


def test_licenses_covers_every_dataset_named_in_readme():
    """El 100% de los datasets citados en README.md esta en licenses.json."""
    assert README_PATH.exists(), (
        "README.md no encontrado en la raiz del repo. Los docs base "
        "(README.md, DataCenterDatasets.MD, prompt.md, VariablesProjectManagent.md) "
        "estan sin commitear en el commit inicial: copiarlos desde el checkout "
        "principal o commitearlos en master antes de correr este gate."
    )
    readme = _norm(README_PATH.read_text(encoding="utf-8"))
    datasets_md = (
        _norm(DATASETS_MD_PATH.read_text(encoding="utf-8"))
        if DATASETS_MD_PATH.exists()
        else ""
    )
    ids = {entry["id"] for entry in _load_licenses()["datasets"]}

    checked = 0
    for dataset_id, markers in {**README_MARKERS, **DATASETS_MD_MARKERS}.items():
        corpus = readme if dataset_id in README_MARKERS else datasets_md
        for marker in markers:
            if _norm(marker) in corpus:
                checked += 1
                assert dataset_id in ids, (
                    f"README.md/DataCenterDatasets.MD cita '{dataset_id}' "
                    "pero core/licenses.json no lo cubre"
                )
                break
        else:
            pytest.fail(f"marcador no encontrado para {dataset_id}")

    assert checked == len(README_MARKERS) + len(DATASETS_MD_MARKERS)


def test_quarantine_datasets_are_confined_to_experimental():
    data = _load_licenses()
    by_id = {entry["id"]: entry for entry in data["datasets"]}
    assert set(data.get("quarantine_ids", [])) == QUARANTINE_IDS
    for dataset_id in QUARANTINE_IDS:
        entry = by_id[dataset_id]
        assert entry["gate"] == "cuarentena-experimental", dataset_id
        assert entry["uso_comercial"] is False, dataset_id
        assert "experimental" in entry["capa_destino"], dataset_id
        assert "no especificada" in entry["licencia"].lower(), dataset_id


def test_attribution_and_commercial_flags_match_plan():
    by_id = {e["id"]: e for e in _load_licenses()["datasets"]}
    for dataset_id, entry in by_id.items():
        if dataset_id == "global_dc_energy_footprints":
            assert entry["atribucion_requerida"] is False
        else:
            assert entry["atribucion_requerida"] is True, dataset_id
        if entry["gate"] == "productivo":
            assert entry["uso_comercial"] is True, dataset_id


# ------------------------------------------------------------------ contratos


@pytest.mark.parametrize("source", sorted(CONTRACTS))
def test_contracts_are_versioned_v1(source):
    contract = CONTRACTS[source]
    assert contract.schema_version == "1"
    assert CONTRACT_VERSIONS[source] == "1"


@pytest.mark.parametrize("source", sorted(VALID_SAMPLES))
def test_valid_samples_parse(source):
    contract = CONTRACTS[source]
    model = contract.model_validate(VALID_SAMPLES[source])
    assert model.schema_version == "1"
    assert model.model_dump(by_alias=True)  # serializa limpio


@pytest.mark.parametrize(
    ("source", "bad_field"),
    [
        ("cammresa", "hora"),      # fuera de 0-23
        ("smn", "humedad_relativa_pct"),  # > 100
        ("guma", "banda_tarifaria"),  # banda inexistente
        ("green_ai_telemetry", "pue"),  # PUE < 1 es fisicamente invalido
    ],
)
def test_invalid_values_rejected(source, bad_field):
    payload = dict(VALID_SAMPLES[source])
    payload[bad_field] = {
        "hora": 24,
        "humedad_relativa_pct": 120.0,
        "banda_tarifaria": "super_punta",
        "pue": 0.9,
    }[bad_field]
    with pytest.raises(ValueError):
        CONTRACTS[source].model_validate(payload)


@pytest.mark.parametrize("source", sorted(VALID_SAMPLES))
def test_extra_fields_rejected(source):
    """Sin extra='forbid' un cambio de esquema pasaria inadvertido."""
    payload = dict(VALID_SAMPLES[source])
    payload["campo_inesperado"] = 1
    with pytest.raises(ValueError):
        CONTRACTS[source].model_validate(payload)


def test_all_plan_sources_have_a_contract():
    """Las 6 fuentes del plan + el esquema real de Green AI tienen contrato v1."""
    assert set(CONTRACTS) == {
        "cammresa",
        "smn",
        "guma",
        "snih",
        "ina",
        "green_ai_telemetry",
        "green_ai_telemetry_real",
    }
    assert CammresaMatrizEnergeticaV1.schema_version == "1"
    assert SmnClimaHorarioV1.schema_version == "1"
    assert GumaDemandaV1.schema_version == "1"
    assert SniHEstacionV1.schema_version == "1"
    assert InaAlertaHidrologicaV1.schema_version == "1"
    assert GreenAiTelemetryV1.schema_version == "1"
    assert GreenAiTelemetryRealV1.schema_version == "1"
    # Contrato nuevo sin breaking change: las dos claves de Green AI coexisten.
    assert CONTRACTS["green_ai_telemetry"] is GreenAiTelemetryV1
    assert CONTRACTS["green_ai_telemetry_real"] is GreenAiTelemetryRealV1
