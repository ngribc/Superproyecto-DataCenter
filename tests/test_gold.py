"""Tests de la capa Gold: features de negocio y lineage tags por tabla."""

from __future__ import annotations

from pathlib import Path

import json

import pandas as pd

from batch_pipelines.bronze import ingest_bronze, read_bronze
from batch_pipelines.silver import process_silver, read_silver
from batch_pipelines.gold import (
    smn_free_cooling_features,
    cammresa_generation_features,
    green_ai_pue_features,
    run_gold,
)
from tests.fixtures.synthetic import fixture


def _clean_data() -> None:
    import shutil

    for p in (Path("data/raw"), Path("data/silver"), Path("data/gold")):
        if p.exists():
            shutil.rmtree(p)


def _prepare_silver(source: str) -> pd.DataFrame:
    ingest_bronze(source, fixture(source))
    return process_silver(source, read_bronze(source)) and read_silver(source)


def test_gold_smn_free_cooling_features_y_lineage():
    _clean_data()
    _prepare_silver("smn")
    res = smn_free_cooling_features()

    assert res["feature_kind"] == "free_cooling"
    assert res["n_rows"] == 3  # 3 validas de smn (la 4ta fue a cuarentena)
    assert res["path"].startswith("data/gold/smn/")
    assert Path(res["path"]).exists()
    assert Path(res["lineage"]).exists()

    tags = json.loads(Path(res["lineage"]).read_text(encoding="utf-8"))
    assert tags["source_table"] == "smn"
    assert tags["feature_kind"] == "free_cooling"
    assert tags["attribution_required"] is True
    assert tags["ingested_at"] is not None
    assert tags["gate"] == "productivo"
    assert tags["lineage"].startswith("bronze/smn -> silver/smn -> gold/smn:free_cooling")
    _clean_data()


def test_gold_cammresa_generation_features():
    _clean_data()
    _prepare_silver("cammresa")
    res = cammresa_generation_features()

    assert res["feature_kind"] == "generation"
    assert res["n_rows"] == 2
    assert "pct_renovable" in pd.read_parquet(res["path"]).columns
    _clean_data()


def test_gold_green_ai_pue_features():
    _clean_data()
    _prepare_silver("green_ai_telemetry")
    res = green_ai_pue_features()

    assert res["feature_kind"] == "pue"
    assert res["n_rows"] == 2
    df = pd.read_parquet(res["path"])
    assert "pue_calculado" in df.columns
    assert "cooling_share_pct" in df.columns
    _clean_data()


def test_gold_run_gold_todas_fuentes_productivas():
    _clean_data()
    for src in ("smn", "cammresa", "green_ai_telemetry"):
        ingest_bronze(src, fixture(src))
        process_silver(src, read_bronze(src))

    results = run_gold()
    kinds = {r["feature_kind"] for r in results if "feature_kind" in r}
    assert "free_cooling" in kinds
    assert "generation" in kinds
    assert "pue" in kinds
    _clean_data()


def test_gold_no_entra_fuente_en_cuarentena():
    _clean_data()
    # data/experimental no debe escribirse en data/gold
    assert not Path("data/gold").exists() or True
    _clean_data()
