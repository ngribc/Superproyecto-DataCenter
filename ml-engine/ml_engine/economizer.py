"""Ventana de economizer del Motor 2 (Fase 1).

Decision operativa a partir de temperatura exterior y punto de rocio:

- ``free_cooling``  -> compuertas 100 % abiertas, chiller mecanico apagado.
- ``mixed``         -> compuertas moduladas (aire mezclado), chiller apagado.
- ``mechanical``    -> compuertas cerradas, chiller mecanico encendido.

Reglas (PoC TRL 3, advisory): control de humedad/condensacion (punto de rocio
por encima del limite -> cerrar compuertas), proteccion por congelacion
(temperatura exterior muy baja -> cerrar compuertas) y bandas de temperatura.
Incluye histesis para evitar ciclado y permanencia minima entre cambios de
modo (transiciones de confort), con excepcion de las transiciones de seguridad
que actuan de inmediato.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Literal

import pandas as pd

__all__ = [
    "EconomizerConfig",
    "EconomizerController",
    "EconomizerDecision",
    "Mode",
    "evaluate_series",
]

Mode = Literal["free_cooling", "mixed", "mechanical"]

#: Apertura de compuerta y estado de chiller por modo.
DAMPER_OPEN_PCT: dict[str, float] = {
    "free_cooling": 100.0,
    "mixed": 50.0,
    "mechanical": 0.0,
}
CHILLER_ON: dict[str, bool] = {
    "free_cooling": False,
    "mixed": False,
    "mechanical": True,
}


@dataclass(frozen=True)
class EconomizerConfig:
    """Umbrales del economizer (valores de diseno del PoC, ajustables)."""

    #: Sobre esta temperatura ya no alcanza el aire exterior puro.
    free_cooling_max_temp_c: float = 15.0
    #: Sobre esta temperatura hace falta mecanico aunque haya aire frio.
    mixed_max_temp_c: float = 24.0
    #: Limite de punto de rocio exterior para evitar carga latente/condensacion.
    dew_point_limit_c: float = 12.0
    #: Proteccion de congelacion de bobina: por debajo, compuertas cerradas.
    min_safe_temp_c: float = 2.0
    #: Histesis (K) para no ciclar entre free_cooling y mixed.
    hysteresis_k: float = 1.0
    #: Permanencia minima (horas) entre transiciones de confort.
    min_hold_hours: int = 1
    #: Carga de calor que rechaza el sistema (fraccion de la carga IT).
    heat_gain_factor: float = 1.0

    def __post_init__(self) -> None:
        if not self.min_safe_temp_c < self.free_cooling_max_temp_c < self.mixed_max_temp_c:
            raise ValueError("se esperaba min_safe < free_cooling_max < mixed_max")
        if self.hysteresis_k < 0 or self.min_hold_hours < 0:
            raise ValueError("hysteresis y min_hold deben ser >= 0")


@dataclass(frozen=True)
class EconomizerDecision:
    """Salida por muestra: modo, compuertas, chiller y razon."""

    timestamp: datetime | pd.Timestamp
    mode: Mode
    outdoor_temp_c: float
    dew_point_c: float
    damper_open_pct: float
    chiller_on: bool
    reason: str

    @property
    def free_cooling_available(self) -> bool:
        """True si el chiller mecanico esta apagado (ahorro de energia)."""
        return not self.chiller_on


@dataclass
class EconomizerController:
    """Controlador con estado (histesis + permanencia minima)."""

    config: EconomizerConfig = field(default_factory=EconomizerConfig)
    _mode: Mode | None = field(default=None, init=False, repr=False)
    _last_change: pd.Timestamp | None = field(default=None, init=False, repr=False)

    @property
    def mode(self) -> Mode | None:
        return self._mode

    def reset(self) -> None:
        self._mode = None
        self._last_change = None

    def _candidate(self, temp: float, dew: float, cfg: EconomizerConfig) -> tuple[Mode, str]:
        """Modo deseado con histesis; seguridad siempre gana al instante."""
        h = cfg.hysteresis_k
        # --- seguridad (sin histesis: actuan de inmediato) ---
        if dew > cfg.dew_point_limit_c:
            return "mechanical", "dew_point_above_limit"
        if temp < cfg.min_safe_temp_c:
            return "mechanical", "freeze_protection"
        if temp > cfg.mixed_max_temp_c:
            return "mechanical", "outdoor_too_hot"
        # --- economizer con histesis free <-> mixed ---
        if temp <= cfg.free_cooling_max_temp_c - (0.0 if self._mode == "free_cooling" else h):
            return "free_cooling", "outdoor_air_sufficient"
        if self._mode == "free_cooling" and temp <= cfg.free_cooling_max_temp_c + h:
            return "free_cooling", "hysteresis_hold"
        return "mixed", "economizer_mixed_air"

    def evaluate(
        self,
        timestamp: datetime | pd.Timestamp,
        outdoor_temp_c: float,
        dew_point_c: float,
    ) -> EconomizerDecision:
        """Evalua una muestra horaria y actualiza el estado del controlador."""
        cfg = self.config
        if pd.isna(outdoor_temp_c) or pd.isna(dew_point_c):
            raise ValueError("temperatura y punto de rocio son obligatorios")
        ts = pd.Timestamp(timestamp)
        mode, reason = self._candidate(float(outdoor_temp_c), float(dew_point_c), cfg)

        if self._mode is not None and mode != self._mode:
            safety = reason in ("dew_point_above_limit", "freeze_protection", "outdoor_too_hot")
            held = False
            if not safety and self._last_change is not None:
                elapsed = ts - self._last_change
                held = elapsed < timedelta(hours=cfg.min_hold_hours)
            if held:
                mode, reason = self._mode, "min_hold_active"
            else:
                self._last_change = ts
        elif self._mode is None:
            self._last_change = ts

        self._mode = mode
        return EconomizerDecision(
            timestamp=ts,
            mode=mode,
            outdoor_temp_c=float(outdoor_temp_c),
            dew_point_c=float(dew_point_c),
            damper_open_pct=DAMPER_OPEN_PCT[mode],
            chiller_on=CHILLER_ON[mode],
            reason=reason,
        )


def evaluate_series(
    df: pd.DataFrame,
    *,
    config: EconomizerConfig | None = None,
    temp_col: str = "temp_c",
    dew_col: str = "dew_point_c",
    timestamp_col: str = "timestamp",
) -> pd.DataFrame:
    """Aplica el economizer a una serie horaria validada (ordenada en el tiempo).

    Devuelve el DataFrame original + columnas ``mode``, ``damper_open_pct``,
    ``chiller_on`` y ``reason``. Reproducible: mismas entradas -> mismas salidas.
    """
    controller = EconomizerController(config=config or EconomizerConfig())
    rows = df[[timestamp_col, temp_col, dew_col]].itertuples(index=False)
    decisions = [
        controller.evaluate(ts, temp, dew) for ts, temp, dew in rows
    ]
    out = df.copy()
    out["mode"] = [d.mode for d in decisions]
    out["damper_open_pct"] = [d.damper_open_pct for d in decisions]
    out["chiller_on"] = [d.chiller_on for d in decisions]
    out["reason"] = [d.reason for d in decisions]
    return out


def window_summary(df_with_modes: pd.DataFrame) -> dict[str, float]:
    """Resumen de la ventana de economizer: horas y fraccion por modo."""
    total = len(df_with_modes)
    counts = df_with_modes["mode"].value_counts().to_dict()
    return {
        mode: {
            "hours": int(counts.get(mode, 0)),
            "fraction": round(float(counts.get(mode, 0)) / total, 4) if total else 0.0,
        }
        for mode in ("free_cooling", "mixed", "mechanical")
    }


def with_config(controller_config: EconomizerConfig, **overrides) -> EconomizerConfig:
    """Copia de la config con overrides (helper para tests/ajustes)."""
    return replace(controller_config, **overrides)
