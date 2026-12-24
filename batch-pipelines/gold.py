"""Capa Gold: features de negocio con lineage tags por tabla.

Lee de Silver (data/silver), agrega features de negocio por fuente y escribe
en data/gold/<fuente>/ con un sidecar de lineage que lleva:
source, license, attribution_required, ingested_at, source_tables (Bronze/Silver),
capa_destino y uso_comercial segun core/licenses.json.

Solo se procesan fuentes con gate productivo. Las fuentes en cuarentena nunca
llegan a Gold.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from core.licenses import dataset_gate, lineage_tags, license_id_for_source, load_licenses

GOLD_ROOT = Path("data/gold")


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _silver_df(source: str) -> pd.DataFrame:
    from batch_pipelines.silver import read_silver

    return read_silver(source)


def _write_gold(source: str, df: pd.DataFrame, feature_kind: str) -> dict:
    import json

    license_id = license_id_for_source(source)
    gate = dataset_gate(load_licenses(), license_id)
    if gate != "productivo":
        raise ValueError(f"Fuente '{source}' no es productiva (gate={gate}); no entra a Gold")

    source_dir = GOLD_ROOT / source
    source_dir.mkdir(parents=True, exist_ok=True)

    df = df.copy()
    batch_id = _now_utc().replace(":", "-").replace("+00:00", "Z")
    data_path = source_dir / f"{feature_kind}_{batch_id}.parquet"
    df.to_parquet(data_path, index=False)

    tags = lineage_tags(load_licenses(), license_id)
    tags["ingested_at"] = _now_utc()
    tags["source_table"] = source
    tags["feature_kind"] = feature_kind
    tags["n_rows"] = int(len(df))
    tags["gate"] = gate
    tags["source_tables"] = [f"bronze/{source}", f"silver/{source}"]
    tags["lineage"] = f"bronze/{source} -> silver/{source} -> gold/{source}:{feature_kind}"
    lineage_path = source_dir / f"{feature_kind}_{batch_id}.lineage.json"
    lineage_path.write_text(
        json.dumps(tags, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    return {
        "source": source,
        "feature_kind": feature_kind,
        "path": data_path.as_posix(),
        "lineage": lineage_path.as_posix(),
        "n_rows": int(len(df)),
        "gate": gate,
    }


def smn_free_cooling_features() -> dict:
    """Features del Motor 2 (free cooling): punto de rocío/entalpía por estación y zona."""
    df = _silver_df("smn")
    if df.empty:
        return {"source": "smn", "feature_kind": "free_cooling", "n_rows": 0, "path": None}

    df = df.copy()
    df["temperatura_c"] = pd.to_numeric(df["temperatura_c"], errors="coerce")
    df["humedad_relativa_pct"] = pd.to_numeric(df["humedad_relativa_pct"], errors="coerce")
    df["punto_rocio_c"] = pd.to_numeric(df.get("punto_rocio_c"), errors="coerce")

    import math

    mask = df["punto_rocio_c"].isna() & df["temperatura_c"].notna() & df["humedad_relativa_pct"].notna()
    t = df.loc[mask, "temperatura_c"]
    rh = df.loc[mask, "humedad_relativa_pct"]
    a = 17.27
    b = 237.7
    gamma = (a * t / (b + t)) + (rh / 100.0).apply(lambda x: math.log(max(x, 1e-6)))
    df.loc[mask, "punto_rocio_c"] = (b * gamma) / (a - gamma)

    df["entalpia_kj_kg"] = (
        1.006 * df["temperatura_c"]
        + df["humedad_relativa_pct"] / 100.0
        * df["temperatura_c"].apply(lambda tc: math.exp((17.27 * tc) / (237.7 + tc)))
        * 2.5
    )

    df["economizer_recomendado"] = (
        (df["temperatura_c"] >= 10)
        & (df["temperatura_c"] <= 24)
        & (df["punto_rocio_c"] < 16)
    )

    out = df[[
        "fecha_hora", "estacion", "provincia", "temperatura_c", "humedad_relativa_pct",
        "punto_rocio_c", "entalpia_kj_kg", "economizer_recomendado",
    ]].copy()
    out["motor"] = "free_cooling"
    return _write_gold("smn", out, "free_cooling")


def cammresa_generation_features() -> dict:
    """Features del Motor 1 (workload shifting): generacion por fuente y demanda."""
    df = _silver_df("cammresa")
    if df.empty:
        return {"source": "cammresa", "feature_kind": "generation", "n_rows": 0, "path": None}

    df = df.copy()
    for col in ("demanda_total_mw", "generacion_solar_mw", "generacion_eolica_mw",
                "generacion_termica_mw", "generacion_hidraulica_mw", "generacion_nuclear_mw"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["generacion_renovable_mw"] = (
        df["generacion_solar_mw"] + df["generacion_eolica_mw"] + df["generacion_hidraulica_mw"]
    )
    df["generacion_total_mw"] = (
        df["generacion_solar_mw"] + df["generacion_eolica_mw"] + df["generacion_termica_mw"]
        + df["generacion_hidraulica_mw"] + df["generacion_nuclear_mw"]
    )
    df["pct_renovable"] = df["generacion_renovable_mw"] / df["generacion_total_mw"].replace(0, pd.NA)

    out = df[[
        "fecha", "hora", "demanda_total_mw", "generacion_renovable_mw",
        "generacion_termica_mw", "generacion_total_mw", "pct_renovable",
    ]].copy()
    out["motor"] = "workload_shifting"
    return _write_gold("cammresa", out, "generation")


def green_ai_pue_features() -> dict:
    """Features de PUE del dataset Green AI Telemetry (Motor 2 / ML)."""
    df = _silver_df("green_ai_telemetry")
    if df.empty:
        return {"source": "green_ai_telemetry", "feature_kind": "pue", "n_rows": 0, "path": None}

    df = df.copy()
    df["pue"] = pd.to_numeric(df["pue"], errors="coerce")
    df["it_load_kw"] = pd.to_numeric(df["it_load_kw"], errors="coerce")
    df["cooling_power_kw"] = pd.to_numeric(df["cooling_power_kw"], errors="coerce")
    df["total_power_kw"] = pd.to_numeric(df["total_power_kw"], errors="coerce")

    df["pue_calculado"] = df["total_power_kw"] / df["it_load_kw"].replace(0, pd.NA)
    df["cooling_share_pct"] = df["cooling_power_kw"] / df["total_power_kw"].replace(0, pd.NA)

    out = df[[
        "timestamp", "pue", "pue_calculado", "it_load_kw", "cooling_power_kw",
        "total_power_kw", "cooling_share_pct", "outdoor_temp_c", "humidity_pct",
    ]].copy()
    out["motor"] = "free_cooling_ml"
    return _write_gold("green_ai_telemetry", out, "pue")


def run_gold() -> list[dict]:
    """Ejecuta todas las agregaciones de Gold para fuentes productivas."""
    results: list[dict] = []
    results.append(smn_free_cooling_features())
    results.append(cammresa_generation_features())
    results.append(green_ai_pue_features())
    return results


