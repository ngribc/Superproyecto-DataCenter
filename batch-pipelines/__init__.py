"""batch-pipelines: capa medallion Bronze -> Silver -> Gold de EcoGrid DC Argentina.

Orquesta la ingesta idempotente (solo deltas), la validacion con Pandera apoyada en
los contratos versionados de core/contracts.py, la cuarentena de filas/tablas cuando
el esquema falla y el registro de lineage en las tablas Gold segun core/licenses.json.
"""

__all__ = [
    "bronze",
    "silver",
    "gold",
    "quarantine",
    "lineage",
    "idempotency",
    "pipeline",
]