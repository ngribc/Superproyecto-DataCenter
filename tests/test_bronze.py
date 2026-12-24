"""Tests de la capa Bronze: ingesta idempotente de deltas y confinamiento experimental."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from batch_pipelines.bronze import ingest_bronze, read_bronze, list_bronze_sources
from tests.fixtures.synthetic import fixture


def _clean_data() -> None:
    """Elimina data/ generado por tests para no dejar basura productiva."""
    import shutil

    for p in (Path("data/raw"), Path("data/experimental")):
        if p.exists():
            shutil.rmtree(p)


def test_bronze_ingest_delta_productivo():
    _clean_data()
    rows = fixture("smn")
    res = ingest_bronze("smn", rows)

    assert res["source"] == "smn"
    assert res["n_delta"] == len(rows)
    assert res["experimental"] is False
    assert res["path"].startswith("data/raw/smn/")
    assert Path(res["path"]).exists()

    # Segunda corrida con las mismas filas: no hay delta nuevo (checkpoint avanza)
    res2 = ingest_bronze("smn", rows)
    assert res2["n_delta"] == 0
    _clean_data()


def test_bronze_experimental_confined_to_data_experimental():
    _clean_data()
    # 'cooling_tower_optimization' esta en cuarentena (gate cuarentena-experimental)
    rows = [{"fecha_hora": "2026-12-22T10:00:00Z", "valor": 1, "fuente": "cooling_tower_optimization"}]
    res = ingest_bronze("cooling_tower_optimization", rows)

    assert res["experimental"] is True
    assert res["path"].startswith("data/experimental/cooling_tower_optimization/")
    assert Path(res["path"]).exists()
    assert "data/raw" not in res["path"]
    _clean_data()


def test_bronze_read_roundtrip():
    _clean_data()
    rows = fixture("cammresa")
    ingest_bronze("cammresa", rows)
    df = read_bronze("cammresa")
    assert len(df) == len(rows)
    assert "hora" in df.columns
    _clean_data()


def test_bronze_list_sources():
    _clean_data()
    ingest_bronze("smn", fixture("smn")[:1])
    ingest_bronze("cammresa", fixture("cammresa")[:1])
    sources = list_bronze_sources()
    assert "smn" in sources
    assert "cammresa" in sources
    _clean_data()
