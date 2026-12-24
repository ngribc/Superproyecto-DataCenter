"""Capa Bronze: ingesta idempotente de deltas hacia data/raw (Parquet crudo).

Responsabilidades:
- Procesar solo deltas (nunca reprocesar el historico completo).
- Detectar el ultimo checkpoint ingestado por fuente y mantener un registro de
  offsets/timestamps ya consumidos.
- Escribir Parquet crudo por fuente en data/raw/<fuente>/ con solo checks de tipo
  basicos (sin validacion de negocio; esa es responsabilidad de Silver).
- Aislar datasets de licencia desconocida/mixta (gate cuarentena-experimental) en
  data/experimental/ y nunca dejarlos en rutas productivas.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import pandas as pd

from core.contracts import CONTRACTS
from core.licenses import (
    load_licenses,
    dataset_gate,
    is_quarantined,
    license_id_for_source,
)

BRONZE_ROOT = Path("data/raw")
EXPERIMENTAL_ROOT = Path("data/experimental")
CHECKPOINTS_FILE = BRONZE_ROOT / "_checkpoints.json"


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_checkpoints() -> dict:
    if CHECKPOINTS_FILE.exists():
        return json.loads(CHECKPOINTS_FILE.read_text(encoding="utf-8"))
    return {}


def _save_checkpoints(checkpoints: dict) -> None:
    BRONZE_ROOT.mkdir(parents=True, exist_ok=True)
    CHECKPOINTS_FILE.write_text(
        json.dumps(checkpoints, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _delta_rows(rows: Iterable[dict], checkpoint: str | None) -> list[dict]:
    """Filtra solo filas posteriores al ultimo checkpoint (delta horario)."""
    if not checkpoint:
        return list(rows)
    delta_ts = datetime.fromisoformat(checkpoint)
    out: list[dict] = []
    for row in rows:
        ts = row.get("fecha_hora") or row.get("timestamp") or row.get("fecha")
        if ts is None:
            out.append(row)
            continue
        try:
            ts_dt = (
                datetime.fromisoformat(str(ts))
                if isinstance(ts, str)
                else pd.Timestamp(ts).to_pydatetime()
            )
        except Exception:
            out.append(row)
            continue
        if ts_dt.tzinfo is None:
            ts_dt = ts_dt.replace(tzinfo=timezone.utc)
        if ts_dt > delta_ts:
            out.append(row)
    return out


def ingest_bronze(source: str, rows: Iterable[dict]) -> dict:
    """Ingresa un delta de filas para una fuente en la capa Bronze.

    Returns un resumen con: source, n_rows, n_delta, n_quarantined, path,
    checkpoint, experimental.
    """
    rows = list(rows)
    licenses = load_licenses()
    license_id = license_id_for_source(source)
    gate = dataset_gate(licenses, license_id)
    experimental = is_quarantined(licenses, license_id)

    root = EXPERIMENTAL_ROOT if experimental else BRONZE_ROOT
    source_dir = root / source
    source_dir.mkdir(parents=True, exist_ok=True)

    checkpoints = _load_checkpoints()
    checkpoint = checkpoints.get(source)

    delta = _delta_rows(rows, checkpoint)

    if not delta:
        return {
            "source": source,
            "n_rows": len(rows),
            "n_delta": 0,
            "n_quarantined": 0,
            "path": source_dir.as_posix(),
            "checkpoint": checkpoint,
            "experimental": experimental,
            "message": "sin filas nuevas (delta vacio)",
        }

    df = pd.DataFrame(delta)

    # Normalizacion de timestamps a UTC en Bronze (nivel crudo, solo cuando aplica).
    for ts_col in ("fecha_hora", "timestamp", "fecha"):
        if ts_col in df.columns:
            df[ts_col] = pd.to_datetime(df[ts_col], utc=True, errors="coerce")

    # Checkpoint nuevo: max timestamp visto.
    new_checkpoint = checkpoint
    for ts_col in ("fecha_hora", "timestamp", "fecha"):
        if ts_col in df.columns and df[ts_col].notna().any():
            col_max = df[ts_col].max()
            try:
                col_max_iso = pd.Timestamp(col_max).tz_convert("UTC").isoformat()
            except Exception:
                col_max_iso = str(col_max)
            if new_checkpoint is None or col_max_iso > new_checkpoint:
                new_checkpoint = col_max_iso

    # Nombre de archivo particionado por lote de ingesta (idempotente: no se
    # sobreescribe un lote ya ingestado; cada corrida escribe un archivo nuevo).
    batch_id = _now_utc().replace(":", "-").replace("+00:00", "Z")
    out_path = source_dir / f"{batch_id}.parquet"
    df.to_parquet(out_path, index=False)

    if new_checkpoint is not None:
        checkpoints[source] = new_checkpoint
        _save_checkpoints(checkpoints)

    return {
        "source": source,
        "n_rows": len(rows),
        "n_delta": len(delta),
        "n_quarantined": 0,
        "path": out_path.as_posix(),
        "checkpoint": new_checkpoint,
        "experimental": experimental,
        "message": "delta ingestado en Bronze",
    }


def read_bronze(source: str) -> pd.DataFrame:
    """Lee todo el historico crudo de una fuente en data/raw (o experimental)."""
    licenses = load_licenses()
    license_id = license_id_for_source(source)
    experimental = is_quarantined(licenses, license_id)
    root = EXPERIMENTAL_ROOT if experimental else BRONZE_ROOT
    source_dir = root / source
    if not source_dir.exists():
        return pd.DataFrame()
    frames = []
    for p in sorted(source_dir.glob("*.parquet")):
        frames.append(pd.read_parquet(p))
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def list_bronze_sources() -> list[str]:
    """Lista las fuentes que ya tienen datos en Bronze (productivo o experimental)."""
    sources: set[str] = set()
    for root in (BRONZE_ROOT, EXPERIMENTAL_ROOT):
        if root.exists():
            for child in root.iterdir():
                if child.is_dir() and child.name != "_checkpoints.json":
                    sources.add(child.name)
    return sorted(sources)
