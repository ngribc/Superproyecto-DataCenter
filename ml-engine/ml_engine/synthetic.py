"""Generador deterministico de fixtures sinteticas (solo desarrollo/tests).

Nada de esto es data productiva: son series horarias sinteticas con la firma
climatica aproximada de las 3 zonas del plan, generadas con semilla fija para
que sean reproducibles. Se escriben en tests/fixtures/ (marcadas en su README y
con la columna ``synthetic``).

Uso: python ml-engine/scripts/make_fixtures.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .physics import dew_point_magnus_c
from .zones import ZONES

__all__ = ["SEED", "build_climate_fixture", "build_telemetry_fixture"]

SEED = 20261223

#: Media mensual de temperatura (C) y HR (%) por zona (enero..diciembre),
#: valores tipicos de referencia para sintetizar, no datos observados.
_CLIMATE_NORMS: dict[str, tuple[list[float], list[float]]] = {
    "neuquen_patagonia": (
        [22.0, 21.0, 18.0, 13.0, 9.0, 6.0, 5.5, 7.5, 11.0, 15.0, 18.5, 21.5],
        [50, 52, 55, 58, 62, 65, 64, 60, 55, 52, 50, 50],
    ),
    "rosario_litoral": (
        [25.0, 24.5, 22.0, 18.0, 15.0, 12.0, 11.5, 13.0, 15.0, 18.0, 21.5, 24.5],
        [72, 74, 76, 78, 80, 82, 80, 78, 76, 74, 72, 72],
    ),
    "buenos_aires": (
        [25.5, 24.8, 22.5, 18.5, 15.5, 12.5, 12.0, 13.5, 15.5, 18.5, 21.8, 24.5],
        [70, 72, 74, 76, 79, 81, 79, 77, 75, 73, 71, 70],
    ),
}

#: Ruido observado del "instrumento sintetico" en el punto de rocio (C).
DEW_POINT_NOISE_K = 0.15


def build_climate_fixture(
    start: str = "2025-01-01", end: str = "2025-12-31 23:00:00", seed: int = SEED
) -> pd.DataFrame:
    """Serie horaria sintetica (temp, HR, punto de rocio) para las 3 zonas."""
    rng = np.random.default_rng(seed)
    index = pd.date_range(start, end, freq="h")
    frames: list[pd.DataFrame] = []

    for zone_id in ZONES:
        zone = ZONES[zone_id]
        temps_norm, rh_norm = _CLIMATE_NORMS[zone_id]
        month = index.month.to_numpy() - 1
        hour = index.hour.to_numpy()

        base_t = np.array(temps_norm)[month]
        diurnal = (zone.diurnal_range_k / 2.0) * np.cos(2 * np.pi * (hour - 15.0) / 24.0)
        temp = base_t + diurnal + rng.normal(0.0, 1.2, size=len(index))

        base_rh = np.array(rh_norm, dtype=float)[month]
        rh = base_rh - 0.9 * (temp - base_t) + rng.normal(0.0, 4.0, size=len(index))
        rh = np.clip(rh, 10.0, 98.0)

        dew = np.array(
            [dew_point_magnus_c(t, r) for t, r in zip(temp, rh)]
        ) + rng.normal(0.0, DEW_POINT_NOISE_K, size=len(index))

        frames.append(
            pd.DataFrame(
                {
                    "timestamp": index,
                    "zone": zone_id,
                    "temp_c": np.round(temp, 2),
                    "rh_pct": np.round(rh, 1),
                    "dew_point_c": np.round(dew, 3),
                    "synthetic": True,
                }
            )
        )

    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values(["timestamp", "zone"], kind="stable").reset_index(drop=True)
    df.attrs.update(
        {
            "data_source": "synthetic_fixture",
            "synthetic": True,
            "generator": "ml_engine.synthetic.build_climate_fixture",
            "seed": seed,
        }
    )
    return df


def build_telemetry_fixture(
    climate: pd.DataFrame | None = None,
    *,
    zone: str = "buenos_aires",
    it_load_kw: float = 100.0,
    seed: int = SEED,
    start: str = "2025-01-01",
    end: str = "2025-03-31 23:00:00",
) -> pd.DataFrame:
    """Telemetria DC sintetica (alineada con GreenAiTelemetryV1) para 1 zona.

    Genera el modo de economizer con el mismo controlador del producto y la
    potencia de refrigeracion con PUEEstimator + ruido, de modo que los tests
    pueden comparar la estimacion contra la "medida" sintetica.
    """
    from .economizer import evaluate_series
    from .pue import PUEEstimator

    rng = np.random.default_rng(seed + 1)
    if climate is None:
        climate = build_climate_fixture(seed=seed)
    window = climate[
        (climate["zone"] == zone)
        & (climate["timestamp"] >= start)
        & (climate["timestamp"] <= end)
    ].copy()
    if window.empty:
        raise ValueError("ventana vacia para la telemetria sintetica")

    framed = evaluate_series(window)
    estimator = PUEEstimator()
    cooling = np.array(
        [
            estimator.cooling_power_kw(mode, it_load_kw, temp)
            for mode, temp in zip(framed["mode"], framed["temp_c"])
        ]
    )
    cooling = cooling * (1.0 + rng.normal(0.0, 0.03, size=len(cooling)))

    out = pd.DataFrame(
        {
            "timestamp": framed["timestamp"].to_numpy(),
            "zone": zone,
            "it_load_kw": it_load_kw,
            "cooling_power_kw": np.round(np.clip(cooling, 0.0, None), 3),
            "outdoor_temp_c": framed["temp_c"].to_numpy(),
            "rh_pct": framed["rh_pct"].to_numpy(),
            "dew_point_c": framed["dew_point_c"].to_numpy(),
            "synthetic": True,
        }
    )
    out.attrs.update(
        {
            "data_source": "synthetic_fixture",
            "synthetic": True,
            "generator": "ml_engine.synthetic.build_telemetry_fixture",
            "seed": seed,
        }
    )
    return out
