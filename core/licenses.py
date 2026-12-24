"""Consulta al registro de gobernanza de licencias (core/licenses.json).

Provee funciones para decidir si un dataset puede entrar a rutas productivas
(data/raw, data/silver, data/gold) o debe quedar confinado en
data/experimental/ (cuarentena), y para extraer los tags de lineage que cada
tabla Gold debe llevar: source, license, attribution_required, ingested_at.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

LICENSES_PATH = Path("core/licenses.json")


@lru_cache(maxsize=1)
def load_licenses() -> dict:
    """Carga y devuelve el contenido de core/licenses.json (con cache)."""
    if not LICENSES_PATH.exists():
        raise FileNotFoundError(
            f"{LICENSES_PATH} no existe: el registro de licencias es requisito "
            "previo a cualquier ingesta de datos."
        )
    return json.loads(LICENSES_PATH.read_text(encoding="utf-8"))


def _by_id(licenses: dict) -> dict[str, dict]:
    return {entry["id"]: entry for entry in licenses.get("datasets", [])}


def dataset_gate(licenses: dict | None, source: str) -> str:
    """Devuelve el gate de una fuente: 'productivo' o 'cuarentena-experimental'."""
    if licenses is None:
        licenses = load_licenses()
    entry = _by_id(licenses).get(source)
    if entry is None:
        raise KeyError(f"Fuente '{source}' no registrada en core/licenses.json")
    return entry.get("gate", "cuarentena-experimental")


def is_quarantined(licenses: dict | None, source: str) -> bool:
    """True si la fuente esta en cuarentena (solo data/experimental/)."""
    return dataset_gate(licenses, source) == "cuarentena-experimental"


def lineage_tags(licenses: dict | None, source: str) -> dict:
    """Devuelve los tags de lineage de una fuente para las tablas Gold.

    Campos: source, license, attribution_required, ingested_at (sin valor,
    se rellena al escribir la tabla), capa_destino, origen, uso_comercial.
    """
    if licenses is None:
        licenses = load_licenses()
    entry = _by_id(licenses).get(source)
    if entry is None:
        raise KeyError(f"Fuente '{source}' no registrada en core/licenses.json")
    return {
        "source": entry.get("origen", source),
        "license": entry.get("licencia"),
        "attribution_required": bool(entry.get("atribucion_requerida", False)),
        "ingested_at": None,  # se rellena al escribir la tabla Gold
        "capa_destino": entry.get("capa_destino"),
        "origen_url": entry.get("origen_url", ""),
        "uso_comercial": bool(entry.get("uso_comercial", False)),
        "atribucion_texto": entry.get("atribucion_texto", ""),
    }


def quarantine_ids(licenses: dict | None = None) -> set[str]:
    """Devuelve los ids de datasets en cuarentena."""
    if licenses is None:
        licenses = load_licenses()
    return set(licenses.get("quarantine_ids", []))


#: Mapeo de clave de contrato (core/contracts.py) -> id de dataset en licenses.json.
CONTRACT_TO_LICENSE_ID: dict[str, str] = {
    "cammresa": "cammresa_matriz_energetica",
    "smn": "smn_clima_horario",
    "guma": "guma_demanda",
    "green_ai_telemetry": "green_ai_telemetry",
    "snih": "snih",
    "ina": "ina_alerta_hidrologica",
}


def license_id_for_source(source: str) -> str:
    """Devuelve el id de dataset en licenses.json para una clave de contrato."""
    if source in CONTRACT_TO_LICENSE_ID:
        return CONTRACT_TO_LICENSE_ID[source]
    return source
