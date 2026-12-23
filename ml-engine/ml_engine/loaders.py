"""Carga de datos validados para ml-engine.

Contrato de carga (Fase 1, tarea wt-ml):

- Fuente productiva: ``data/silver/`` (Parquet/CSV ya validados por el batch de
  wt-batch). Nunca se lee ``data/raw/``: si alguien lo pide, falla.
- Fuente de desarrollo: ``tests/fixtures/*.csv`` sinteticas, claramente marcadas
  (col ``synthetic`` / README en tests/fixtures/). Solo se usan cuando
  ``allow_synthetic=True`` y se refleja en ``DataFrame.attrs["data_source"]``.

La interfaz es estable: cuando exista data real en ``data/silver/``, basta con
que wt-batch deje los archivos ahi; ``load_climate()`` y ``load_telemetry()``
los validan con Pandera y el resto del pipeline no cambia.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .schemas import (
    ClimateSilverSchema,
    GreenAiTelemetrySilverSchema,
    TelemetrySilverSchema,
)

__all__ = [
    "DATA_ROOT",
    "FIXTURES_DIR",
    "GREEN_AI_SILVER_PATH",
    "NoValidatedDataError",
    "load_climate",
    "load_fixture",
    "load_green_ai_telemetry",
    "load_telemetry",
]

#: Raiz del repo (dos niveles arriba de ml-engine/ml_engine/).
REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = REPO_ROOT / "data"
SILVER_DIR = DATA_ROOT / "silver"
RAW_DIR = DATA_ROOT / "raw"
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"

#: Tabla Silver del dataset Green AI real (ver scripts/silverize_green_ai.py).
GREEN_AI_SILVER_PATH = SILVER_DIR / "green_ai_dc_energy_efficiency.parquet"

#: Sufijos/fragmentos que identifican tablas de clima y telemetria en silver.
_CLIMATE_HINTS = ("clima", "climate", "weather", "smn")
#: Solo la telemetria de producto (esquema TelemetrySilverSchema). El dataset
#: Green AI real tiene su propio esquema y su propio loader.
_TELEMETRY_HINTS = ("telemetry", "telemetria")


class NoValidatedDataError(RuntimeError):
    """No hay datos validados disponibles y no se permitio usar fixtures."""


def _assert_not_raw(path: Path) -> None:
    """Defensa de gobernanza: ml-engine jamas lee data/raw/."""
    resolved = path.resolve()
    if RAW_DIR.resolve() in resolved.parents or resolved == RAW_DIR.resolve():
        raise PermissionError(
            "ml-engine no lee data/raw/ (bronze sin validar): usa data/silver/"
        )


def _silver_files(hints: tuple[str, ...]) -> list[Path]:
    if not SILVER_DIR.exists():
        return []
    files: list[Path] = []
    for pattern in ("*.parquet", "*.csv", "*.duckdb"):
        for path in sorted(SILVER_DIR.glob(pattern)):
            _assert_not_raw(path)
            if any(h in path.stem.lower() for h in hints):
                files.append(path)
    return files


def _read_table(path: Path) -> pd.DataFrame:
    _assert_not_raw(path)
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        return pd.read_parquet(path)
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix == ".duckdb":
        import duckdb  # import diferido: solo si hay .duckdb en silver

        con = duckdb.connect(str(path), read_only=True)
        try:
            table = con.execute("SHOW TABLES").fetchone()[0]
            return con.execute(f'SELECT * FROM "{table}"').df()
        finally:
            con.close()
    raise ValueError(f"formato no soportado en silver: {path}")


def load_fixture(name: str) -> pd.DataFrame:
    """Carga una fixture sintetica de tests/fixtures/ (marcada como tal)."""
    path = FIXTURES_DIR / name
    _assert_not_raw(path)
    if not path.exists():
        raise FileNotFoundError(f"fixture no encontrada: {path}")
    df = pd.read_csv(path, parse_dates=["timestamp"])
    df.attrs["data_source"] = "synthetic_fixture"
    df.attrs["synthetic"] = True
    df.attrs["path"] = str(path.relative_to(REPO_ROOT))
    return df


def _finalize(df: pd.DataFrame, schema, source: str, path: Path | None) -> pd.DataFrame:
    validated = schema.validate(df)
    validated.attrs["data_source"] = source
    validated.attrs["synthetic"] = source == "synthetic_fixture"
    if path is not None:
        validated.attrs["path"] = str(path.relative_to(REPO_ROOT))
    return validated


def load_climate(*, allow_synthetic: bool = False) -> pd.DataFrame:
    """Clima horario validado por zona.

    Orden de preferencia: data/silver/ (productivo) -> fixture sintetica solo si
    ``allow_synthetic=True``. Si no hay nada, lanza ``NoValidatedDataError``.
    """
    files = _silver_files(_CLIMATE_HINTS)
    if files:
        df = pd.concat([_read_table(p) for p in files], ignore_index=True)
        return _finalize(df, ClimateSilverSchema, "silver", files[0])

    if not allow_synthetic:
        raise NoValidatedDataError(
            "No hay tablas de clima en data/silver/. Ejecuta el batch de wt-batch "
            "o pasa allow_synthetic=True para usar fixtures de desarrollo."
        )
    df = load_fixture("synthetic_climate_3zones.csv")
    return _finalize(df, ClimateSilverSchema, "synthetic_fixture", None)


def load_telemetry(*, allow_synthetic: bool = False) -> pd.DataFrame:
    """Telemetria DC validada (misma politica de fuentes que load_climate)."""
    files = _silver_files(_TELEMETRY_HINTS)
    if files:
        df = pd.concat([_read_table(p) for p in files], ignore_index=True)
        return _finalize(df, TelemetrySilverSchema, "silver", files[0])

    if not allow_synthetic:
        raise NoValidatedDataError(
            "No hay telemetria en data/silver/. Ejecuta el batch de wt-batch "
            "o pasa allow_synthetic=True para usar fixtures de desarrollo."
        )
    df = load_fixture("synthetic_dc_telemetry.csv")
    return _finalize(df, TelemetrySilverSchema, "synthetic_fixture", None)


def load_green_ai_telemetry() -> pd.DataFrame:
    """Green AI Data Center Telemetry real (Kaggle/DeepLumiere, MIT) desde Silver.

    Solo datos validados: el CSV de ``data/raw/`` pasa por el esquema Pandera en
    ``scripts/silverize_green_ai.py`` antes de llegar a ``data/silver/``; este
    loader nunca toca ``data/raw/``.
    """
    if not GREEN_AI_SILVER_PATH.exists():
        raise NoValidatedDataError(
            "Falta data/silver/green_ai_dc_energy_efficiency.parquet. "
            "Generalo con: python ml-engine/scripts/silverize_green_ai.py"
        )
    df = _read_table(GREEN_AI_SILVER_PATH)
    validated = _finalize(
        df, GreenAiTelemetrySilverSchema, "silver", GREEN_AI_SILVER_PATH
    )
    validated.attrs["dataset"] = "green_ai_telemetry"
    validated.attrs["license"] = "MIT"
    validated.attrs["attribution_required"] = True
    return validated
