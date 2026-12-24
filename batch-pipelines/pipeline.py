"""Orquestacion del pipeline medallion Bronze -> Silver -> Gold.

Dado que el directorio se llama `batch-pipelines` (con guion, no un identificador
Python valido), los modulos hermanos se cargan por ruta de archivo con importlib
en lugar de import por nombre de paquete.
"""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

_HERE = Path(__file__).resolve().parent


def _load_module(name: str, file_name: str):
    spec = importlib.util.spec_from_file_location(name, _HERE / file_name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


bronze = _load_module("batch_pipelines_bronze", "bronze.py")
silver = _load_module("batch_pipelines_silver", "silver.py")
gold = _load_module("batch_pipelines_gold", "gold.py")

ingest_bronze = bronze.ingest_bronze
read_bronze = bronze.read_bronze
list_bronze_sources = bronze.list_bronze_sources
process_silver = silver.process_silver
read_silver = silver.read_silver
run_gold = gold.run_gold


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_full_pipeline(source: str, bronze_rows: Iterable[dict]) -> dict:
    """Ejecuta Bronze -> Silver -> Gold para una fuente y un lote de filas.

    Returns un resumen completo de la corrida.
    """
    bronze_rows = list(bronze_rows)

    # --- Bronze: ingesta idempotente de delta ---
    bronze_result = ingest_bronze(source, bronze_rows)

    # --- Silver: lee todo lo acumulado en Bronze para la fuente y valida ---
    bronze_df = read_bronze(source)
    silver_result = process_silver(source, bronze_df)

    # --- Gold: features de negocio (solo fuentes productivas) ---
    gold_results = []
    try:
        gold_results = run_gold()
    except Exception as exc:  # noqa: BLE001
        gold_results = [{"error": str(exc)}]

    return {
        "source": source,
        "ingested_at": _now_utc(),
        "bronze": bronze_result,
        "silver": silver_result,
        "gold": gold_results,
    }


def run_gold_only() -> list[dict]:
    """Ejecuta solo la capa Gold sobre lo ya validado en Silver."""
    return run_gold()


def pipeline_summary() -> dict:
    """Estado actual de las capas medallion."""
    return {
        "bronze_sources": list_bronze_sources(),
        "licenses": json.loads(Path("core/licenses.json").read_text(encoding="utf-8")),
    }
