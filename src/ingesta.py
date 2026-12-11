"""Descarga de datos de ESPN y carga en SQLite."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from . import config, db
from .espn import ClienteESPN


def _log(mensaje: str) -> None:
    print(mensaje, flush=True)


def _flotante(valor) -> float | None:
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor).strip().replace("%", "").replace(",", ".")
    if not texto or texto in {"-", "--"}:
        return None
    try:
        return float(texto)
    except ValueError:
        return None


def _entero(valor) -> int | None:
    numero = _flotante(valor)
    return int(numero) if numero is not None else None


def _valor_stat(stat: dict) -> float | None:
    valor = stat.get("value")
    if isinstance(valor, (int, float)):
        return float(valor)
    return _flotante(stat.get("displayValue"))


def _datos_partido(evento: dict, anio: int) -> dict:
    competicion = evento["competitions"][0]
    competidores = {c.get("homeAway"): c for c in competicion.get("competitors", [])}
    local = competidores.get("home") or {}
    visita = competidores.get("away") or {}
    estado = evento.get("status", {}).get("type", {})
    completado = bool(estado.get("completed"))
    estadio = (competicion.get("venue") or {}).get("fullName")
    asistencia = _entero(competicion.get("attendance"))
    return {
        "id": str(evento.get("id")),
        "anio": anio,
        "fecha": evento.get("date"),
        "estado": estado.get("description") or estado.get("name"),
        "local_id": str((local.get("team") or {}).get("id")) if local else None,
        "visita_id": str((visita.get("team") or {}).get("id")) if visita else None,
        "goles_local": _entero(local.get("score")) if completado else None,
        "goles_visita": _entero(visita.get("score")) if completado else None,
        "estadio": estadio,
        "asistencia": asistencia,
        "detalle_cargado": 0,
    }


def _parsear_eventos(competicion: dict) -> list[dict]:
    eventos = []
    for indice, detalle in enumerate(competicion.get("details") or []):
        tipo = ((detalle.get("type") or {}).get("text") or "").strip()
        tipo_lower = tipo.lower()
        reloj = detalle.get("clock") or {}
        minuto = None
        if isinstance(reloj.get("value"), (int, float)):
            minuto = round(reloj["value"] / 60.0, 1)
        atletas = detalle.get("athletesInvolved") or []
        atleta = atletas[0] if atletas else {}
        equipo = detalle.get("team") or {}
        es_autogol = bool(detalle.get("ownGoal")) or "own goal" in tipo_lower
        es_penal = bool(detalle.get("penaltyKick")) or "penalty" in tipo_lower
        es_gol = bool(detalle.get("scoringPlay")) or tipo_lower.startswith(
            ("goal", "penalty - scored", "own goal")
        )
        es_amarilla = bool(detalle.get("yellowCard")) or "yellow card" in tipo_lower
        es_roja = bool(detalle.get("redCard")) or "red card" in tipo_lower
        eventos.append(
            {
                "partido_id": "",
                "indice": indice,
                "minuto": minuto,
                "periodo": ((detalle.get("clock") or {}).get("period")),
                "tipo": tipo,
                "equipo_id": str(equipo.get("id")) if equipo.get("id") else None,
                "jugador_id": str(atleta.get("id")) if atleta.get("id") else None,
                "jugador": atleta.get("displayName"),
                "descripcion": tipo,
                "es_gol": int(es_gol),
                "es_penal": int(es_penal),
                "es_autogol": int(es_autogol),
                "es_amarilla": int(es_amarilla),
                "es_roja": int(es_roja),
            }
        )
    return eventos


def _parsear_posiciones(datos: dict, anio: int) -> list[dict]:
    filas = []
    for hijo in datos.get("children") or []:
        for entrada in (hijo.get("standings") or {}).get("entries") or []:
            stats = {s.get("name"): s.get("displayValue") for s in entrada.get("stats") or []}
            filas.append(
                {
                    "anio": anio,
                    "equipo_id": str((entrada.get("team") or {}).get("id")),
                    "posicion": _entero(stats.get("rank")),
                    "jugados": _entero(stats.get("gamesPlayed")),
                    "ganados": _entero(stats.get("wins")),
                    "empatados": _entero(stats.get("ties")),
                    "perdidos": _entero(stats.get("losses")),
                    "goles_favor": _entero(stats.get("pointsFor")),
                    "goles_contra": _entero(stats.get("pointsAgainst")),
                    "puntos": _entero(stats.get("points")),
                    "forma": stats.get("overall"),
                }
            )
    return filas


def _parsear_resumen(resumen: dict):
    stats_equipos = []
    for bloque in resumen.get("boxscore", {}).get("teams", []):
        equipo_id = str((bloque.get("team") or {}).get("id") or "")
        if not equipo_id:
            continue
        stats = {
            s["name"]: _valor_stat(s)
            for s in bloque.get("statistics") or []
            if s.get("name") and _valor_stat(s) is not None
        }
        stats_equipos.append(
            {"equipo_id": equipo_id, "condicion": bloque.get("homeAway"), "stats": stats}
        )

    jugadores = []
    for bloque in resumen.get("rosters") or []:
        equipo = bloque.get("team") or {}
        equipo_id = str(equipo.get("id") or "")
        if not equipo_id:
            continue
        for entrada in bloque.get("roster") or []:
            atleta = entrada.get("athlete") or {}
            jugador_id = atleta.get("id")
            if not jugador_id:
                continue
            posicion = None
            if isinstance(atleta.get("position"), dict):
                posicion = atleta["position"].get("abbreviation")
            if not posicion and isinstance(entrada.get("position"), dict):
                posicion = entrada["position"].get("abbreviation")
            stats = {
                s["name"]: _valor_stat(s)
                for s in entrada.get("stats") or []
                if s.get("name") and _valor_stat(s) is not None
            }
            jugadores.append(
                {
                    "id": str(jugador_id),
                    "nombre": atleta.get("displayName") or atleta.get("fullName"),
                    "nombre_corto": atleta.get("shortName"),
                    "posicion": posicion,
                    "equipo_id": equipo_id,
                    "stats": stats,
                }
            )
    return stats_equipos, jugadores


def ingerir_temporada(
    con: sqlite3.Connection,
    anio: int,
    cliente: ClienteESPN | None = None,
    forzar: bool = False,
    con_detalle: bool = True,
    progreso=_log,
) -> dict:
    cliente = cliente or ClienteESPN()
    if forzar:
        db.limpiar_temporada(con, anio)
        con.commit()

    scoreboard = cliente.scoreboard(anio, forzar=forzar)
    eventos = scoreboard.get("events") or []
    if not eventos:
        progreso(f"[{anio}] sin partidos en ESPN")
        return {"anio": anio, "partidos": 0, "detalles": 0}

    for evento in eventos:
        competicion = evento["competitions"][0]
        for competidor in competicion.get("competitors", []):
            if competidor.get("team"):
                db.upsert_equipo(con, competidor["team"])
        partido = _datos_partido(evento, anio)
        db.upsert_partido(con, partido)
        eventos_partido = _parsear_eventos(competicion)
        for evento_partido in eventos_partido:
            evento_partido["partido_id"] = partido["id"]
        db.reemplazar_eventos(con, partido["id"], eventos_partido)

    try:
        posiciones = _parsear_posiciones(cliente.posiciones(anio, forzar=forzar), anio)
        if posiciones:
            db.reemplazar_posiciones(con, anio, posiciones)
    except Exception as error:  # la tabla se puede reconstruir desde los partidos
        progreso(f"[{anio}] aviso: no se pudo cargar la tabla oficial ({error})")

    con.execute(
        """
        INSERT INTO temporadas (anio, nombre, actualizada)
        VALUES (?, ?, ?)
        ON CONFLICT(anio) DO UPDATE SET
            nombre=excluded.nombre,
            actualizada=excluded.actualizada
        """,
        (anio, config.NOMBRE_LIGA, datetime.now(timezone.utc).isoformat(timespec="seconds")),
    )
    con.commit()

    detalles = 0
    if con_detalle:
        pendientes = con.execute(
            "SELECT id FROM partidos WHERE anio = ? ORDER BY fecha", (anio,)
        ).fetchall()
        total = len(pendientes)
        for numero, fila in enumerate(pendientes, start=1):
            partido_id = fila["id"]
            ya_cargado = con.execute(
                "SELECT detalle_cargado FROM partidos WHERE id = ?", (partido_id,)
            ).fetchone()["detalle_cargado"]
            if ya_cargado and not forzar:
                continue
            try:
                resumen = cliente.resumen(partido_id, anio, forzar=forzar)
            except Exception as error:
                progreso(f"[{anio}] error en partido {partido_id}: {error}")
                continue
            stats_equipos, jugadores = _parsear_resumen(resumen)
            for bloque in stats_equipos:
                db.reemplazar_stats_equipo(
                    con, partido_id, bloque["equipo_id"], bloque["condicion"] or "", bloque["stats"]
                )
            vistos = set()
            for jugador in jugadores:
                if jugador["id"] in vistos:
                    continue
                vistos.add(jugador["id"])
                db.upsert_jugador(con, jugador)
                db.reemplazar_stats_jugador(
                    con, partido_id, jugador["equipo_id"], jugador["id"], jugador["stats"]
                )
            db.marcar_detalle(con, partido_id)
            detalles += 1
            if numero % 20 == 0 or numero == total:
                con.commit()
                progreso(f"[{anio}] {numero}/{total} partidos con estadisticas")
        con.commit()

    return {"anio": anio, "partidos": len(eventos), "detalles": detalles}
