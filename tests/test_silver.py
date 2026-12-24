"""Tests de la capa Silver: validacion Pandera, cuarentena de filas, lineage."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from batch_pipelines.bronze import ingest_bronze, read_bronze
from batch_pipelines.silver import process_silver, read_silver
from tests.fixtures.synthetic import fixture


def _clean_data() -> None:
    import shutil

    for p in (Path("data/raw"), Path("data/silver"), Path("data/quarantine")):
        if p.exists():
            shutil.rmtree(p)


def test_silver_valida_y_cuarentena_filas_invalidas():
    _clean_data()
    ingest_bronze("smn", fixture("smn"))
    res = process_silver("smn", read_bronze("smn"))

    # smn tiene 4 filas: 3 validas + 1 invalida (humedad 120)
    assert res["n_bronze"] == 4
    assert res["n_silver"] == 3
    assert res["n_quarantined"] == 1
    assert res["gate"] == "productivo"
    assert res["silver_path"].startswith("data/silver/smn/")
    assert res["quarantine_path"].startswith("data/quarantine/smn/")
    assert Path(res["silver_path"]).exists()
    assert Path(res["quarantine_path"]).exists()
    assert Path(res["lineage_path"]).exists()
    _clean_data()


def test_silver_sidecar_lineage_tags():
    _clean_data()
    ingest_bronze("smn", fixture("smn")[:2])
    res = process_silver("smn", read_bronze("smn"))

    import json

    tags = json.loads(Path(res["lineage_path"]).read_text(encoding="utf-8"))
    assert tags["source"] == "datos.gob.ar / Servicio Meteorologico Nacional"
    assert tags["license"] == "CC BY 4.0"
    assert tags["attribution_required"] is True
    assert tags["ingested_at"] is not None
    assert tags["gate"] == "productivo"
    assert tags["experimental"] is False
    _clean_data()


def test_silver_green_ai_telemetry_cuarentena_fila_pue_invalido():
    _clean_data()
    ingest_bronze("green_ai_telemetry", fixture("green_ai_telemetry"))
    res = process_silver("green_ai_telemetry", read_bronze("green_ai_telemetry"))

    # 3 filas: 2 validas + 1 invalida (pue 0.9)
    assert res["n_bronze"] == 3
    assert res["n_silver"] == 2
    assert res["n_quarantined"] == 1
    _clean_data()


def test_silver_deduplicacion():
    _clean_data()
    rows = fixture("cammresa")[:1] * 2  # duplicada
    ingest_bronze("cammresa", rows)
    res = process_silver("cammresa", read_bronze("cammresa"))
    assert res["n_silver"] == 1  # deduplicada a 1
    _clean_data()


def test_silver_lectura_roundtrip():
    _clean_data()
    ingest_bronze("smn", fixture("smn")[:2])
    process_silver("smn", read_bronze("smn"))
    df = read_silver("smn")
    assert len(df) == 2
    assert "temperatura_c" in df.columns
    _clean_data()
