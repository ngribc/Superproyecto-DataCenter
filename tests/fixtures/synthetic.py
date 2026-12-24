"""Fixtures sinteticos para las fuentes del plan (ninguna dato productivo real).

Todas las filas son inventadas para probar los pipelines Bronze->Silver->Gold sin
depender de data/raw/ ni de descargas de APIs externas.
"""

from __future__ import annotations

SMN_ROWS = [
    {
        "fecha_hora": "2026-12-22T10:00:00-03:00",
        "estacion": "AERO. ORDOÑEZ",
        "provincia": "Neuquén",
        "temperatura_c": 22.0,
        "humedad_relativa_pct": 40.0,
        "punto_rocio_c": 6.0,
        "presion_hpa": 1013.0,
        "velocidad_viento_kmh": 12.0,
        "precipitacion_mm": 0.0,
        "fuente": "smn",
    },
    {
        "fecha_hora": "2026-12-22T11:00:00-03:00",
        "estacion": "AERO. ORDOÑEZ",
        "provincia": "Neuquén",
        "temperatura_c": 24.5,
        "humedad_relativa_pct": 35.0,
        "punto_rocio_c": 8.0,
        "presion_hpa": 1012.0,
        "velocidad_viento_kmh": 15.0,
        "precipitacion_mm": 0.0,
        "fuente": "smn",
    },
    {
        "fecha_hora": "2026-12-22T12:00:00-03:00",
        "estacion": "EZEIZA",
        "provincia": "Buenos Aires",
        "temperatura_c": 28.0,
        "humedad_relativa_pct": 70.0,
        "punto_rocio_c": 22.0,
        "presion_hpa": 1010.0,
        "velocidad_viento_kmh": 10.0,
        "precipitacion_mm": 2.0,
        "fuente": "smn",
    },
    # Fila invalida: humedad > 100 (debe ir a cuarentena en Silver)
    {
        "fecha_hora": "2026-12-22T13:00:00-03:00",
        "estacion": "EZEIZA",
        "provincia": "Buenos Aires",
        "temperatura_c": 27.0,
        "humedad_relativa_pct": 120.0,
        "punto_rocio_c": None,
        "fuente": "smn",
    },
]

CAMMESA_ROWS = [
    {
        "fecha": "2026-12-22",
        "hora": 14,
        "demanda_total_mw": 38500.0,
        "generacion_solar_mw": 4200.0,
        "generacion_eolica_mw": 1800.0,
        "generacion_termica_mw": 21000.0,
        "generacion_hidraulica_mw": 9500.0,
        "generacion_nuclear_mw": 2000.0,
        "fuente": "cammresa",
    },
    {
        "fecha": "2026-12-22",
        "hora": 20,
        "demanda_total_mw": 26000.0,
        "generacion_solar_mw": 0.0,
        "generacion_eolica_mw": 2500.0,
        "generacion_termica_mw": 18000.0,
        "generacion_hidraulica_mw": 4500.0,
        "generacion_nuclear_mw": 2000.0,
        "fuente": "cammresa",
    },
    # Fila invalida: hora fuera de rango 0-23
    {
        "fecha": "2026-12-22",
        "hora": 24,
        "demanda_total_mw": 1000.0,
        "fuente": "cammresa",
    },
]

GREEN_AI_ROWS = [
    {
        "timestamp": "2026-12-22T14:00:00Z",
        "pue": 1.45,
        "it_load_kw": 420.0,
        "cooling_power_kw": 95.0,
        "total_power_kw": 640.0,
        "outdoor_temp_c": 31.2,
        "humidity_pct": 44.0,
        "fuente": "green_ai_telemetry",
    },
    {
        "timestamp": "2026-12-22T15:00:00Z",
        "pue": 1.60,
        "it_load_kw": 500.0,
        "cooling_power_kw": 120.0,
        "total_power_kw": 780.0,
        "outdoor_temp_c": 33.0,
        "humidity_pct": 40.0,
        "fuente": "green_ai_telemetry",
    },
    # Fila invalida: PUE < 1 (fisicamente invalido)
    {
        "timestamp": "2026-12-22T16:00:00Z",
        "pue": 0.9,
        "it_load_kw": 400.0,
        "cooling_power_kw": 50.0,
        "total_power_kw": 500.0,
        "fuente": "green_ai_telemetry",
    },
]

ALL_FIXTURES = {
    "smn": SMN_ROWS,
    "cammresa": CAMMESA_ROWS,
    "green_ai_telemetry": GREEN_AI_ROWS,
}


def fixture(source: str) -> list[dict]:
    """Devuelve las filas sinteticas de una fuente."""
    return list(ALL_FIXTURES[source])
