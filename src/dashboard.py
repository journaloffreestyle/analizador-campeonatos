"""Genera el dashboard HTML autocontenido (salvo Chart.js local)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from . import agregados, config, db


def _payload() -> dict:
    con = db.conectar()
    db.crear_esquema(con)
    anios = [r["anio"] for r in con.execute("SELECT anio FROM temporadas ORDER BY anio")]
    if config.TEMPORADAS_VISIBLES:
        anios = [anio for anio in anios if anio in config.TEMPORADAS_VISIBLES]
    temporadas = {}
    for anio in anios:
        datos = agregados.cargar_temporada(con, anio)
        if datos:
            temporadas[str(anio)] = datos
    con.close()

    if not temporadas:
        raise SystemExit("No hay temporadas cargadas. Ejecuta primero: python actualizar.py")

    lista = sorted(int(a) for a in temporadas)
    return {
        "meta": {
            "liga": config.NOMBRE_LIGA,
            "fuente": "ESPN",
            "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
            "temporadas": lista,
            "actual": max(lista),
            "endpoint": f"https://site.api.espn.com/apis/site/v2/sports/soccer/{config.LIGA}",
        },
        "temporadas": temporadas,
    }


def generar() -> Path:
    datos = _payload()
    config.DATOS.mkdir(parents=True, exist_ok=True)
    (config.DATOS / "datos.json").write_text(
        json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )

    plantilla = config.WEB / "plantilla.html"
    if not plantilla.exists():
        raise SystemExit(f"Falta la plantilla {plantilla}")
    if not (config.ASSETS / "chart.umd.min.js").exists():
        raise SystemExit("Falta web/assets/chart.umd.min.js (Chart.js)")

    html = plantilla.read_text(encoding="utf-8")
    html = html.replace("__DATOS__", json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    salida = config.PUBLICO / "index.html"
    salida.write_text(html, encoding="utf-8")
    return salida
