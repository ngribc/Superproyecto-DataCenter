"""Zonas climaticas del PoC Motor 2 (Fase 1).

Tres zonas del plan: Neuquen/Patagonia, Rosario/Litoral y Buenos Aires.
Cada zona aporta parametros climaticos de referencia (para entalpia exterior y
para generar las fixtures sinteticas de tests/) — no son datos productivos.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .physics import enthalpy_kj_kg

__all__ = ["ZONE_IDS", "Zone", "ZONES", "enthalpy_por_zona", "get_zone", "list_zones"]


@dataclass(frozen=True)
class Zone:
    """Zona geografica con parametros climaticos de referencia."""

    id: str
    name: str
    province: str
    lat: float
    lon: float
    #: Temperatura media anual aproximada (C) — referencia, no dato productivo.
    annual_mean_temp_c: float
    #: HR media anual aproximada (%).
    annual_mean_rh_pct: float
    #: Amplitud termica diurna tipica (K).
    diurnal_range_k: float
    #: Desviacion estacional alrededor de la media anual (K).
    seasonal_range_k: float

    @property
    def design_enthalpy_summer_kj_kg(self) -> float:
        """Entalpia de diseno de verano (condiciones medias de enero)."""
        return enthalpy_kj_kg(
            self.annual_mean_temp_c + self.seasonal_range_k,
            min(95.0, self.annual_mean_rh_pct + 10.0),
        )

    @property
    def design_enthalpy_winter_kj_kg(self) -> float:
        """Entalpia de diseno de invierno (condiciones medias de julio)."""
        return enthalpy_kj_kg(
            self.annual_mean_temp_c - self.seasonal_range_k,
            self.annual_mean_rh_pct,
        )


#: Zonas del PoC (orden del plan: Patagonia, Litoral, Buenos Aires).
ZONES: dict[str, Zone] = {
    "neuquen_patagonia": Zone(
        id="neuquen_patagonia",
        name="Neuquen / Patagonia",
        province="Neuquen",
        lat=-38.95,
        lon=-68.06,
        annual_mean_temp_c=14.5,
        annual_mean_rh_pct=55.0,
        diurnal_range_k=12.0,
        seasonal_range_k=9.0,
    ),
    "rosario_litoral": Zone(
        id="rosario_litoral",
        name="Rosario / Litoral",
        province="Santa Fe",
        lat=-32.95,
        lon=-60.64,
        annual_mean_temp_c=18.5,
        annual_mean_rh_pct=74.0,
        diurnal_range_k=9.0,
        seasonal_range_k=6.5,
    ),
    "buenos_aires": Zone(
        id="buenos_aires",
        name="Buenos Aires",
        province="CABA",
        lat=-34.60,
        lon=-58.38,
        annual_mean_temp_c=17.8,
        annual_mean_rh_pct=72.0,
        diurnal_range_k=8.0,
        seasonal_range_k=6.0,
    ),
}

ZONE_IDS: tuple[str, ...] = tuple(ZONES)


def get_zone(zone_id: str) -> Zone:
    """Devuelve la zona o lanza KeyError con las opciones validas."""
    try:
        return ZONES[zone_id]
    except KeyError as exc:
        raise KeyError(f"zona desconocida: {zone_id!r}; opciones={list(ZONE_IDS)}") from exc


def list_zones() -> list[Zone]:
    """Lista de zonas en el orden del plan."""
    return [ZONES[zid] for zid in ZONE_IDS]


def enthalpy_por_zona(zone_id: str, temp_c: float, rh_pct: float) -> float:
    """Entalpia exterior (kJ/kg) de una zona para condiciones dadas."""
    get_zone(zone_id)  # valida la zona
    return enthalpy_kj_kg(temp_c, rh_pct)


def iter_zone_ids(zone_ids: Iterable[str] | None = None) -> list[str]:
    """Normaliza una lista de zonas (None = todas)."""
    ids = list(zone_ids) if zone_ids is not None else list(ZONE_IDS)
    for zid in ids:
        get_zone(zid)
    return ids
