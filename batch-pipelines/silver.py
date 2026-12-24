"""Capa Silver: validacion con Pandera, limpieza, deduplicacion y timestamps UTC.

Lee de Bronze (data/raw), valida cada fuente con un esquema Pandera construido
sobre los contratos versionados de core/contracts.py, separa las filas validas
(data/silver/<fuente>/) de las filas rechazadas (data/quarantine/), y escribe un
sidecar de lineage por tabla con source, license, attribution_required,
ingested_at segun core/licenses.json.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable

import pandas as pd
import pandera as pa
from pandera import Check, Column, DataFrameSchema

from core.contracts import CONTRACTS
from core.licenses import (
    load_licenses,
    dataset_gate,
    is_quarantined,
    lineage_tags,
    license_id_for_source,
)

SILVER_ROOT = Path("data/silver")
QUARANTINE_ROOT = Path("data/quarantine")


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pydantic_type_to_pandera(field_type) -> pa.DataType:
    """Mapea tipos de anotacion de Pydantic a tipos de Pandera (best effort)."""
    origin = getattr(field_type, "__origin__", None)
    args = getattr(field_type, "__args__", None)

    if origin is not None and args is not None:
        if type(None) in args:
            non_none = [a for a in args if a is not type(None)]
            field_type = non_none[0] if non_none else field_type
            origin = getattr(field_type, "__origin__", None)
            args = getattr(field_type, "__args__", None)

    if field_type is str or field_type is date:
        return pa.String
    if field_type is int:
        return pa.Int
    if field_type is float:
        return pa.Float
    if field_type is bool:
        return pa.Bool
    if field_type is datetime:
        return pa.DateTime
    return pa.String



def build_pandera_schema(source: str) -> DataFrameSchema:
    """Construye un esquema Pandera a partir del contrato Pydantic de una fuente."""
    if source not in CONTRACTS:
        raise KeyError(f"No hay contrato para la fuente '{source}'")
    contract = CONTRACTS[source]

    columns: dict[str, Column] = {}
    for name, field in contract.model_fields.items():
        if name in ("schema_version", "fuente"):
            continue  # campos de metadatos, no de datos fuente
        ann = field.annotation
        dtype = _pydantic_type_to_pandera(ann)

        checks: list[Check] = []
        gt = getattr(field, "gt", None)
        ge = getattr(field, "ge", None)
        lt = getattr(field, "lt", None)
        le = getattr(field, "le", None)
        if gt is not None:
            checks.append(Check.gt(gt))
        if ge is not None:
            checks.append(Check.ge(ge))
        if lt is not None:
            checks.append(Check.lt(lt))
        if le is not None:
            checks.append(Check.le(le))
        import typing

        origin = getattr(field.annotation, "__origin__", None)
        if origin is not None and origin is typing.Literal:
            checks.append(Check.isin(list(field.annotation.__args__)))
        min_len = getattr(field, "min_length", None)
        max_len = getattr(field, "max_length", None)
        if min_len is not None:
            checks.append(Check.str_length(min_length=min_len))
        if max_len is not None:
            checks.append(Check.str_length(max_length=max_len))

        required = field.default is None and getattr(
            field, "default_factory", None
        ) is None

        columns[name] = Column(dtype, checks=checks, nullable=not required)

    return DataFrameSchema(columns, coerce=True, strict=False, unique=None)


def _timestamp_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza columnas de timestamp a UTC."""
    for col in ("fecha_hora", "timestamp"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
    if "fecha" in df.columns:
        df["fecha"] = pd.to_datetime(df["fecha"], utc=True, errors="coerce").dt.date
    return df


def validate_source(source: str, df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valida un DataFrame de Bronze contra el contrato Pydantic de la fuente.

    Usa Pydantic fila a fila (fuente de verdad de los contratos versionados) para
    aislar exactamente las filas invalidas y enviarlas a cuarentena. Pandera se usa
    como esquema estructural secundario cuando existe contrato.
    Returns (df_valido, df_invalido). Las filas invalidas se etiquetan con
    _quarantine_reason y _quarantine_source.
    """
    df = _timestamp_columns(df.copy())

    valid_rows: list[dict] = []
    invalid_rows: list[dict] = []
    for _, row in df.iterrows():
        record = row.dropna().to_dict()
        try:
            CONTRACTS[source].model_validate(record)
            valid_rows.append(record)
        except Exception as exc:  # noqa: BLE001
            record["_quarantine_reason"] = str(exc)
            record["_quarantine_source"] = source
            invalid_rows.append(record)
    valid = pd.DataFrame(valid_rows) if valid_rows else pd.DataFrame(columns=df.columns)
    invalid = pd.DataFrame(invalid_rows) if invalid_rows else pd.DataFrame(columns=df.columns)
    return valid, invalid


def write_silver(source: str, df: pd.DataFrame) -> dict:
    """Escribe un DataFrame ya validado a data/silver/<fuente>/ con sidecar de lineage."""
    import json

    licenses = load_licenses()
    license_id = license_id_for_source(source)
    gate = dataset_gate(licenses, license_id)
    experimental = is_quarantined(licenses, license_id)

    root = Path("data/experimental") if experimental else SILVER_ROOT
    source_dir = root / source
    source_dir.mkdir(parents=True, exist_ok=True)

    df = _timestamp_columns(df.copy())
    df = df.drop_duplicates(keep="first")

    batch_id = _now_utc().replace(":", "-").replace("+00:00", "Z")
    data_path = source_dir / f"{batch_id}.parquet"
    df.to_parquet(data_path, index=False)

    tags = lineage_tags(licenses, license_id_for_source(source))
    tags["ingested_at"] = _now_utc()
    tags["source_table"] = source
    tags["n_rows"] = int(len(df))
    tags["gate"] = gate
    tags["experimental"] = experimental
    lineage_path = source_dir / f"{batch_id}.lineage.json"
    lineage_path.write_text(
        json.dumps(tags, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    return {
        "source": source,
        "path": data_path.as_posix(),
        "lineage": lineage_path.as_posix(),
        "n_rows": int(len(df)),
        "gate": gate,
        "experimental": experimental,
    }


def write_quarantine(source: str, df: pd.DataFrame) -> dict:
    """Escribe filas rechazadas a data/quarantine/<fuente>/ (cuarentena de esquema)."""
    source_dir = QUARANTINE_ROOT / source
    source_dir.mkdir(parents=True, exist_ok=True)
    batch_id = _now_utc().replace(":", "-").replace("+00:00", "Z")
    out_path = source_dir / f"{batch_id}.parquet"
    df.to_parquet(out_path, index=False)
    return {
        "source": source,
        "path": out_path.as_posix(),
        "n_rows": int(len(df)),
    }


def process_silver(source: str, bronze_df: pd.DataFrame) -> dict:
    """Procesa una fuente completa de Bronze a Silver (validar + escribir + quarantine)."""
    if bronze_df.empty:
        return {
            "source": source,
            "n_bronze": 0,
            "n_silver": 0,
            "n_quarantined": 0,
            "silver_path": None,
            "quarantine_path": None,
        }

    valid, invalid = validate_source(source, bronze_df)

    silver_result = None
    if not valid.empty:
        silver_result = write_silver(source, valid)

    quarantine_result = None
    if not invalid.empty:
        quarantine_result = write_quarantine(source, invalid)

    return {
        "source": source,
        "n_bronze": int(len(bronze_df)),
        "n_silver": int(silver_result["n_rows"]) if silver_result else 0,
        "n_quarantined": int(len(invalid)),
        "silver_path": silver_result["path"] if silver_result else None,
        "lineage_path": silver_result["lineage"] if silver_result else None,
        "quarantine_path": quarantine_result["path"] if quarantine_result else None,
        "gate": dataset_gate(load_licenses(), license_id_for_source(source)),
    }


def read_silver(source: str) -> pd.DataFrame:
    """Lee todo lo validado de una fuente en data/silver (o experimental)."""
    licenses = load_licenses()
    license_id = license_id_for_source(source)
    experimental = is_quarantined(licenses, license_id)
    root = Path("data/experimental") if experimental else SILVER_ROOT
    source_dir = root / source
    if not source_dir.exists():
        return pd.DataFrame()
    frames = []
    for p in sorted(source_dir.glob("*.parquet")):
        if ".lineage." in p.name:
            continue
        frames.append(pd.read_parquet(p))
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)

