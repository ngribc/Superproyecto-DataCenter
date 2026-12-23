"""PUE estimado del Motor 2 (Fase 1).

PUE = (IT + refrigeracion + overhead) / IT sobre la carga IT. La refrigeracion
depende del modo del economizer y de la temperatura exterior (el COP del
chiller mecanico degrada con clima calido); en free cooling solo quedan los
ventiladores de compuerta.

Es una estimacion de ingenieria (PoC TRL 3), no una medicion: la validacion
contra telemetria real llega cuando haya data en data/silver/.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .economizer import EconomizerConfig, evaluate_series

__all__ = ["PUEEstimator", "PUEConfig"]


@dataclass(frozen=True)
class PUEConfig:
    #: Overhead fijo (red, UPS, distribucion) como fraccion de la carga IT.
    overhead_frac: float = 0.05
    #: Fraccion de carga IT que consumen los ventiladores en free cooling.
    free_cooling_power_frac: float = 0.04
    #: Fraccion de carga IT en modo economizer mezclado (ventiladores + valvula).
    mixed_power_frac: float = 0.10
    #: COP de referencia del chiller a cop_ref_temp_c.
    cop_ref: float = 4.5
    cop_ref_temp_c: float = 15.0
    #: Degradacion del COP por K por encima de la temperatura de referencia.
    cop_slope_per_k: float = 0.06
    cop_min: float = 1.5
    #: Carga de calor que rechaza el sistema (fraccion de la carga IT).
    heat_gain_factor: float = 1.0
    #: PUE minimo teorico (nunca por debajo de 1 + overhead).
    pue_floor: float = 1.0

    def cop(self, outdoor_temp_c: float) -> float:
        """COP del chiller a temperatura exterior dada (degrada con calor)."""
        cop = self.cop_ref - self.cop_slope_per_k * (outdoor_temp_c - self.cop_ref_temp_c)
        return max(self.cop_min, cop)


class PUEEstimator:
    """Estimador de PUE a partir de modo de economizer + clima exterior."""

    def __init__(self, config: PUEConfig | None = None) -> None:
        self.config = config or PUEConfig()

    def cooling_power_kw(self, mode: str, it_load_kw: float, outdoor_temp_c: float) -> float:
        """Potencia de refrigeracion (kW) para un modo y carga IT."""
        if it_load_kw < 0:
            raise ValueError(f"carga IT invalida: {it_load_kw}")
        cfg = self.config
        if mode == "free_cooling":
            return it_load_kw * cfg.free_cooling_power_frac
        if mode == "mixed":
            return it_load_kw * cfg.mixed_power_frac
        if mode == "mechanical":
            heat = it_load_kw * cfg.heat_gain_factor
            return heat / cfg.cop(outdoor_temp_c)
        raise ValueError(f"modo desconocido: {mode!r}")

    def pue(self, mode: str, it_load_kw: float, outdoor_temp_c: float) -> float:
        """PUE instantaneo estimado (>= 1)."""
        cfg = self.config
        cooling = self.cooling_power_kw(mode, it_load_kw, outdoor_temp_c)
        overhead = it_load_kw * cfg.overhead_frac
        pue = (it_load_kw + cooling + overhead) / it_load_kw
        return max(cfg.pue_floor, pue)

    def estimate_frame(
        self,
        df: pd.DataFrame,
        *,
        config: EconomizerConfig | None = None,
        it_load_kw: float = 100.0,
        temp_col: str = "temp_c",
        dew_col: str = "dew_point_c",
        timestamp_col: str = "timestamp",
    ) -> pd.DataFrame:
        """Serie horaria con modo + PUE estimado por muestra.

        DataFrame de entrada: columnas timestamp/temp_c/dew_point_c (validadas).
        """
        framed = evaluate_series(
            df,
            config=config,
            temp_col=temp_col,
            dew_col=dew_col,
            timestamp_col=timestamp_col,
        )
        framed["pue_estimated"] = [
            self.pue(mode, it_load_kw, temp)
            for mode, temp in zip(framed["mode"], framed[temp_col])
        ]
        framed["cooling_power_kw_estimated"] = [
            self.cooling_power_kw(mode, it_load_kw, temp)
            for mode, temp in zip(framed["mode"], framed[temp_col])
        ]
        framed.attrs.update(df.attrs)
        return framed

    def summary(self, framed: pd.DataFrame) -> dict[str, float]:
        """Metricas agregadas: PUE medio, minimo/maximo y horas sin chiller."""
        pue = framed["pue_estimated"]
        free_hours = int((~framed["chiller_on"]).sum())
        return {
            "pue_mean": round(float(pue.mean()), 4),
            "pue_min": round(float(pue.min()), 4),
            "pue_max": round(float(pue.max()), 4),
            "free_cooling_hours": free_hours,
            "free_cooling_fraction": round(free_hours / len(framed), 4),
            "samples": int(len(framed)),
        }
