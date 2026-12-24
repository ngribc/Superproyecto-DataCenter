"""Shim de paquete Python para batch-pipelines.

El directorio de trabajo se llama `batch-pipelines` (con guion, conforme al plan),
que no es un identificador Python valido. Este paquete `batch_pipelines` (con guion
bajo) carga los modulos reales por ruta de archivo y los registra en sys.modules
para permitir importaciones normales (`from batch_pipelines.bronze import ...`)
desde tests y codigo externo.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_REAL = Path(__file__).resolve().parent.parent / "batch-pipelines"


def _load(name: str, file_name: str):
    full_name = f"batch_pipelines.{name}"
    spec = importlib.util.spec_from_file_location(full_name, _REAL / file_name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[full_name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


bronze = _load("bronze", "bronze.py")
silver = _load("silver", "silver.py")
gold = _load("gold", "gold.py")

ingest_bronze = bronze.ingest_bronze
read_bronze = bronze.read_bronze
list_bronze_sources = bronze.list_bronze_sources
process_silver = silver.process_silver
read_silver = silver.read_silver
run_gold = gold.run_gold

__all__ = [
    "ingest_bronze",
    "read_bronze",
    "list_bronze_sources",
    "process_silver",
    "read_silver",
    "run_gold",
    "bronze",
    "silver",
    "gold",
]
