"""Agregados por temporada, club y jugador para el dashboard."""

from __future__ import annotations

import sqlite3
from collections import defaultdict

from . import config

# Estadisticas de ESPN que se suman en la temporada.
SUMAS = {
    "amarillas": "yellowCards",
    "rojas": "redCards",
    "faltas": "foulsCommitted",
    "corners": "wonCorners",
    "offsides": "offsides",
    "tiros": "totalShots",
    "tiros_arco": "shotsOnTarget",
    "paradas": "saves",
    "pases": "totalPasses",
    "pases_precisos": "accuratePasses",
    "centros": "totalCrosses",
    "centros_precisos": "accurateCrosses",
    "entradas": "totalTackles",
    "entradas_efectivas": "effectiveTackles",
    "intercepciones": "interceptions",
    "despejes": "effectiveClearance",
    "bloqueos": "blockedShots",
    "pases_largos": "totalLongBalls",
    "pases_largos_precisos": "accurateLongBalls",
}

POSICIONES_ES = {
    "G": "POR",
    "GK": "POR",
    "CD": "DFC",
    "CD-L": "DFC-I",
    "CD-R": "DFC-D",
    "LB": "LI",
    "RB": "LD",
    "LWB": "CAI",
    "RWB": "CAD",
    "DM": "MCD",
    "CM": "MC",
    "M": "MED",
    "AM": "MCO",
    "LM": "MI",
    "RM": "MD",
    "CM-L": "MC-I",
    "CM-R": "MC-D",
    "AM-L": "MCO-I",
    "AM-R": "MCO-D",
    "LW": "EI",
    "RW": "ED",
    "LF": "EI",
    "RF": "ED",
    "F": "DEL",
    "CF": "DC",
    "CF-L": "DC-I",
    "CF-R": "DC-D",
    "RCF": "DC-D",
    "ST": "DC",
    "SW": "LIB",
    "SUB": "SUP",
}


def _equipo_vacio(equipo: dict) -> dict:
    return {
        "id": equipo["id"],
        "nombre": equipo["nombre"],
        "abreviatura": equipo.get("abreviatura") or equipo["nombre"][:3].upper(),
        "color": equipo.get("color") or "1f2937",
        "escudo": equipo.get("escudo") or equipo.get("logo") or "",
        "pj": 0,
        "g": 0,
        "e": 0,
        "p": 0,
        "gf": 0,
        "gc": 0,
        "dg": 0,
        "pts": 0,
        "ppj": 0.0,
        "local": {"pj": 0, "g": 0, "e": 0, "p": 0, "gf": 0, "gc": 0, "pts": 0,
                  "amarillas": 0, "rojas": 0, "penales_gol": 0},
        "visita": {"pj": 0, "g": 0, "e": 0, "p": 0, "gf": 0, "gc": 0, "pts": 0,
                   "amarillas": 0, "rojas": 0, "penales_gol": 0},
        # sumas
        "amarillas": 0,
        "rojas": 0,
        "faltas": 0,
        "corners": 0,
        "offsides": 0,
        "tiros": 0,
        "tiros_arco": 0,
        "paradas": 0,
        "penales_gol": 0,
        "penales_tiros": 0,
        "pases": 0,
        "pases_precisos": 0,
        "centros": 0,
        "centros_precisos": 0,
        "entradas": 0,
        "entradas_efectivas": 0,
        "intercepciones": 0,
        "despejes": 0,
        "bloqueos": 0,
        "pases_largos": 0,
        "pases_largos_precisos": 0,
        # promedios
        "posesion": 0.0,
        "posesion_n": 0,
        # derivadas
        "precision_tiros": 0.0,
        "precision_pases": 0.0,
        "precision_centros": 0.0,
        "efectividad_entradas": 0.0,
        # contexto
        "limpias": 0,
        "sin_goles": 0,
        "btts": 0,
        "over25": 0,
        "goles_franjas": [0, 0, 0, 0, 0, 0],
        "forma": "",
        "racha_max_ganados": 0,
        "racha_max_invicto": 0,
        "evolucion": [],
        "puntos_fecha": [],
        "posicion_fecha": [],
    }


def _franja(minuto: float | None) -> int | None:
    if minuto is None:
        return None
    if minuto <= 15:
        return 0
    if minuto <= 30:
        return 1
    if minuto <= 45:
        return 2
    if minuto <= 60:
        return 3
    if minuto <= 75:
        return 4
    return 5


def _rival(partido: dict, equipo_id: str) -> str:
    return partido["visita_id"] if partido["local_id"] == equipo_id else partido["local_id"]


def _resultado(gf: int, gc: int) -> str:
    return "G" if gf > gc else ("E" if gf == gc else "P")


def _calcular_rachas(resultados: list[str]) -> tuple[int, int]:
    max_ganados = actual_ganados = 0
    max_invicto = actual_invicto = 0
    for resultado in resultados:
        if resultado == "G":
            actual_ganados += 1
            actual_invicto += 1
        else:
            actual_ganados = 0
            actual_invicto = actual_invicto + 1 if resultado == "E" else 0
        max_ganados = max(max_ganados, actual_ganados)
        max_invicto = max(max_invicto, actual_invicto)
    return max_ganados, max_invicto


def _forma(resultados: list[str], cantidad: int = 5) -> str:
    return "".join(resultados[-cantidad:])


def cargar_temporada(con: sqlite3.Connection, anio: int) -> dict | None:
    fila_temporada = con.execute(
        "SELECT anio, nombre, actualizada FROM temporadas WHERE anio = ?", (anio,)
    ).fetchone()
    if not fila_temporada:
        return None

    equipos = {r["id"]: dict(r) for r in con.execute("SELECT * FROM equipos")}
    for equipo in equipos.values():
        ruta_escudo = config.ASSETS / "escudos" / f"{equipo['id']}.png"
        equipo["escudo"] = (
            f"assets/escudos/{equipo['id']}.png" if ruta_escudo.exists() else (equipo.get("logo") or "")
        )
    partidos = [dict(r) for r in con.execute(
        "SELECT * FROM partidos WHERE anio = ? ORDER BY fecha", (anio,)
    )]
    if not partidos:
        return None

    stats = defaultdict(dict)
    stats_por_partido = defaultdict(dict)
    for fila in con.execute(
        """
        SELECT se.partido_id, se.equipo_id, se.condicion, se.estadistica, se.valor
        FROM estadisticas_equipo se
        JOIN partidos p ON p.id = se.partido_id
        WHERE p.anio = ?
        """,
        (anio,),
    ):
        stats[(fila["partido_id"], fila["equipo_id"])][fila["estadistica"]] = fila["valor"]
        stats_por_partido[fila["partido_id"]][fila["equipo_id"]] = fila["condicion"]

    eventos = [dict(r) for r in con.execute(
        """
        SELECT ev.partido_id, ev.equipo_id, ev.minuto, ev.es_gol, ev.es_penal, ev.es_autogol
        FROM eventos ev
        JOIN partidos p ON p.id = ev.partido_id
        WHERE p.anio = ? AND ev.es_gol = 1
        """,
        (anio,),
    )]

    # Resumen por equipo.
    equipos_resumen: dict[str, dict] = {}
    resultados: dict[str, list[str]] = defaultdict(list)
    puntos_acumulados: dict[str, int] = defaultdict(int)
    for partido in partidos:
        if partido["goles_local"] is None or partido["goles_visita"] is None:
            continue
        for lado, equipo_id, gf, gc, condicion in (
            ("local", partido["local_id"], partido["goles_local"], partido["goles_visita"], "local"),
            ("visita", partido["visita_id"], partido["goles_visita"], partido["goles_local"], "visita"),
        ):
            if not equipo_id or equipo_id not in equipos:
                continue
            resumen = equipos_resumen.get(equipo_id)
            if resumen is None:
                resumen = _equipo_vacio(equipos[equipo_id])
                equipos_resumen[equipo_id] = resumen
            resumen["pj"] += 1
            resumen["gf"] += gf
            resumen["gc"] += gc
            if gf > gc:
                resumen["g"] += 1
                resumen["pts"] += 3
                resumen[lado]["g"] += 1
                resumen[lado]["pts"] += 3
            elif gf == gc:
                resumen["e"] += 1
                resumen["pts"] += 1
                resumen[lado]["e"] += 1
                resumen[lado]["pts"] += 1
            else:
                resumen["p"] += 1
                resumen[lado]["p"] += 1
            resumen[lado]["pj"] += 1
            resumen[lado]["gf"] += gf
            resumen[lado]["gc"] += gc
            if gc == 0:
                resumen["limpias"] += 1
            if gf == 0:
                resumen["sin_goles"] += 1
            if gf > 0 and gc > 0:
                resumen["btts"] += 1
            if gf + gc > 2.5:
                resumen["over25"] += 1

            resultados[equipo_id].append(_resultado(gf, gc))
            puntos_acumulados[equipo_id] += (
                3 if gf > gc else (1 if gf == gc else 0)
            )
            resumen["evolucion"].append(
                {"fecha": (partido["fecha"] or "")[:10], "pts": puntos_acumulados[equipo_id]}
            )

            datos = stats.get((partido["id"], equipo_id), {})
            for clave, nombre_espn in SUMAS.items():
                valor = datos.get(nombre_espn)
                if valor is not None:
                    resumen[clave] += valor
                    if clave in ("amarillas", "rojas"):
                        resumen[lado][clave] += valor
            posesion = datos.get("possessionPct")
            if posesion is not None:
                resumen["posesion"] += posesion
                resumen["posesion_n"] += 1

    # Goles por franja de 15 minutos (los autogoles se acreditan al rival).
    partidos_por_id = {p["id"]: p for p in partidos}
    penales_partido = defaultdict(lambda: [0, 0])
    for evento in eventos:
        partido = partidos_por_id.get(evento["partido_id"])
        if not partido:
            continue
        benefactor = evento["equipo_id"]
        if evento["es_autogol"] and evento["equipo_id"]:
            benefactor = _rival(partido, evento["equipo_id"])
        if benefactor in equipos_resumen:
            resumen = equipos_resumen[benefactor]
            indice = _franja(evento["minuto"])
            if indice is not None:
                resumen["goles_franjas"][indice] += 1
            if evento["es_penal"]:
                resumen["penales_gol"] += 1
                lado_penal = "local" if benefactor == partido["local_id"] else "visita"
                resumen[lado_penal]["penales_gol"] += 1
        if evento["es_penal"] and evento["equipo_id"] == partido["local_id"]:
            penales_partido[partido["id"]][0] += 1
        elif evento["es_penal"] and evento["equipo_id"] == partido["visita_id"]:
            penales_partido[partido["id"]][1] += 1

    # Puntos y posicion por numero de partido (1..N), reconstruyendo la tabla
    # con todos los resultados hasta la fecha de cada partido.
    equipos_temporada = {
        equipo_id
        for partido in partidos
        if partido["goles_local"] is not None
        for equipo_id in (partido["local_id"], partido["visita_id"])
        if equipo_id in equipos
    }
    partidos_validos = sorted(
        (p for p in partidos if p["goles_local"] is not None),
        key=lambda p: (p["fecha"] or "", p["id"]),
    )
    # Numero de fecha (jornada) reconstruido: cada partido va a la primera
    # jornada con cupo (8 partidos) donde ninguno de los dos equipos repite.
    rondas_conteo = defaultdict(int)
    rondas_equipos = defaultdict(set)
    fecha_numero_partido = {}
    for partido in partidos_validos:
        ronda = 1
        while ronda <= 50 and (
            rondas_conteo[ronda] >= 8
            or partido["local_id"] in rondas_equipos[ronda]
            or partido["visita_id"] in rondas_equipos[ronda]
        ):
            ronda += 1
        fecha_numero_partido[partido["id"]] = ronda if ronda <= 50 else None
        rondas_conteo[ronda] += 1
        rondas_equipos[ronda].update((partido["local_id"], partido["visita_id"]))
    fechas = sorted({(p["fecha"] or "")[:10] for p in partidos_validos})
    tabla = {equipo_id: {"pts": 0, "gf": 0, "gc": 0} for equipo_id in equipos_temporada}
    snapshots = {}
    indice_partido = 0
    for fecha in fechas:
        while (
            indice_partido < len(partidos_validos)
            and (partidos_validos[indice_partido]["fecha"] or "")[:10] <= fecha
        ):
            partido = partidos_validos[indice_partido]
            for equipo_id, gf, gc in (
                (partido["local_id"], partido["goles_local"], partido["goles_visita"]),
                (partido["visita_id"], partido["goles_visita"], partido["goles_local"]),
            ):
                if equipo_id not in tabla:
                    continue
                tabla[equipo_id]["gf"] += gf
                tabla[equipo_id]["gc"] += gc
                tabla[equipo_id]["pts"] += 3 if gf > gc else (1 if gf == gc else 0)
            indice_partido += 1
        orden = sorted(
            tabla,
            key=lambda equipo_id: (
                -tabla[equipo_id]["pts"],
                -(tabla[equipo_id]["gf"] - tabla[equipo_id]["gc"]),
                -tabla[equipo_id]["gf"],
                equipos[equipo_id]["nombre"],
            ),
        )
        snapshots[fecha] = {equipo_id: posicion for posicion, equipo_id in enumerate(orden, start=1)}

    for equipo_id, resumen in equipos_resumen.items():
        partidos_equipo = sorted(
            (p for p in partidos_validos if p["local_id"] == equipo_id or p["visita_id"] == equipo_id),
            key=lambda p: (p["fecha"] or "", p["id"]),
        )
        puntos = 0
        for partido in partidos_equipo:
            gf = partido["goles_local"] if partido["local_id"] == equipo_id else partido["goles_visita"]
            gc = partido["goles_visita"] if partido["local_id"] == equipo_id else partido["goles_local"]
            puntos += 3 if gf > gc else (1 if gf == gc else 0)
            resumen["puntos_fecha"].append(puntos)
            resumen["posicion_fecha"].append(
                snapshots.get((partido["fecha"] or "")[:10], {}).get(equipo_id)
            )

    # Derivadas y rachas.
    for equipo_id, resumen in equipos_resumen.items():
        if resumen["pj"]:
            resumen["dg"] = resumen["gf"] - resumen["gc"]
            resumen["ppj"] = round(resumen["pts"] / resumen["pj"], 2)
            resumen["posesion"] = round(resumen["posesion"] / resumen["posesion_n"], 1) if resumen["posesion_n"] else 0.0
            resumen["precision_tiros"] = round(resumen["tiros_arco"] / resumen["tiros"], 3) if resumen["tiros"] else 0.0
            resumen["precision_pases"] = round(resumen["pases_precisos"] / resumen["pases"], 3) if resumen["pases"] else 0.0
            resumen["precision_centros"] = round(resumen["centros_precisos"] / resumen["centros"], 3) if resumen["centros"] else 0.0
            resumen["efectividad_entradas"] = round(resumen["entradas_efectivas"] / resumen["entradas"], 3) if resumen["entradas"] else 0.0
        for clave in SUMAS:
            resumen[clave] = int(resumen[clave])
        for lado in ("local", "visita"):
            for clave in ("pj", "g", "e", "p", "gf", "gc", "pts", "amarillas", "rojas", "penales_gol"):
                resumen[lado][clave] = int(resumen[lado][clave])
        resumen["forma"] = _forma(resultados[equipo_id])
        resumen["racha_max_ganados"], resumen["racha_max_invicto"] = _calcular_rachas(
            resultados[equipo_id]
        )

    # Tabla: se prefiere la oficial de ESPN; si falta, se calcula.
    oficiales = [dict(r) for r in con.execute(
        "SELECT * FROM posiciones WHERE anio = ? ORDER BY posicion", (anio,)
    )]
    if oficiales:
        posiciones = []
        for fila in oficiales:
            equipo = equipos_resumen.get(fila["equipo_id"], {})
            posiciones.append(
                {
                    "equipo_id": fila["equipo_id"],
                    "equipo": equipos.get(fila["equipo_id"], {}).get("nombre", "?"),
                    "abreviatura": equipos.get(fila["equipo_id"], {}).get("abreviatura") or "",
                    "color": equipos.get(fila["equipo_id"], {}).get("color") or "1f2937",
                    "escudo": equipos.get(fila["equipo_id"], {}).get("escudo") or "",
                    "posicion": fila["posicion"],
                    "pj": fila["jugados"],
                    "g": fila["ganados"],
                    "e": fila["empatados"],
                    "p": fila["perdidos"],
                    "gf": fila["goles_favor"],
                    "gc": fila["goles_contra"],
                    "dg": (fila["goles_favor"] or 0) - (fila["goles_contra"] or 0),
                    "pts": fila["puntos"],
                    "forma": equipo.get("forma", ""),
                }
            )
    else:
        posiciones = sorted(
            (
                {
                    "equipo_id": e["id"],
                    "equipo": e["nombre"],
                    "abreviatura": e["abreviatura"],
                    "color": e["color"],
                    "posicion": None,
                    "pj": e["pj"],
                    "g": e["g"],
                    "e": e["e"],
                    "p": e["p"],
                    "gf": e["gf"],
                    "gc": e["gc"],
                    "dg": e["dg"],
                    "pts": e["pts"],
                    "forma": e["forma"],
                }
                for e in equipos_resumen.values()
            ),
            key=lambda x: (-x["pts"], -x["dg"], -x["gf"]),
        )
        for indice, fila in enumerate(posiciones, start=1):
            fila["posicion"] = indice

    # Partidos para graficos y listados.
    partidos_payload = []
    for partido in partidos:
        if partido["goles_local"] is None:
            continue
        local_stats = stats.get((partido["id"], partido["local_id"]), {})
        visita_stats = stats.get((partido["id"], partido["visita_id"]), {})
        partidos_payload.append(
            {
                "fecha": (partido["fecha"] or "")[:10],
                "local": partido["local_id"],
                "visita": partido["visita_id"],
                "fecha_numero": fecha_numero_partido.get(partido["id"]),
                "gl": partido["goles_local"],
                "gv": partido["goles_visita"],
                "amarillas_local": int(local_stats.get("yellowCards") or 0),
                "amarillas_visita": int(visita_stats.get("yellowCards") or 0),
                "rojas_local": int(local_stats.get("redCards") or 0),
                "rojas_visita": int(visita_stats.get("redCards") or 0),
                "penales_local": penales_partido[partido["id"]][0],
                "penales_visita": penales_partido[partido["id"]][1],
            }
        )

    # Jugadores: se agregan por jugador y equipo (puede cambiar de club en la temporada).
    detalle_goles = defaultdict(list)
    for fila in con.execute(
        """
        SELECT ej.jugador_id, ej.equipo_id, p.id AS partido_id, p.fecha, p.local_id, p.visita_id, ej.valor
        FROM estadisticas_jugador ej
        JOIN partidos p ON p.id = ej.partido_id AND p.anio = ?
        WHERE ej.estadistica = 'totalGoals' AND ej.valor > 0
        ORDER BY p.fecha
        """,
        (anio,),
    ):
        es_local = fila["local_id"] == fila["equipo_id"]
        detalle_goles[(fila["jugador_id"], fila["equipo_id"])].append(
            {
                "fecha": (fila["fecha"] or "")[:10],
                "fecha_numero": fecha_numero_partido.get(fila["partido_id"]),
                "rival": fila["visita_id"] if es_local else fila["local_id"],
                "cond": "L" if es_local else "V",
                "goles": int(fila["valor"] or 0),
            }
        )

    jugadores = []
    for fila in con.execute(
        """
        SELECT ej.jugador_id                                  AS id,
               j.nombre                                      AS nombre,
               j.posicion                                    AS posicion,
               ej.equipo_id                                  AS equipo_id,
               COALESCE(eq.nombre, '')                       AS equipo,
               SUM(COALESCE(CASE WHEN ej.estadistica='appearances' THEN ej.valor END, 0))   AS pj,
               SUM(COALESCE(CASE WHEN ej.estadistica='totalGoals' THEN ej.valor END, 0))    AS goles,
               SUM(COALESCE(CASE WHEN ej.estadistica='goalAssists' THEN ej.valor END, 0))   AS asistencias,
               SUM(COALESCE(CASE WHEN ej.estadistica='totalShots' THEN ej.valor END, 0))    AS tiros,
               SUM(COALESCE(CASE WHEN ej.estadistica='shotsOnTarget' THEN ej.valor END, 0)) AS tiros_arco,
               SUM(COALESCE(CASE WHEN ej.estadistica='yellowCards' THEN ej.valor END, 0))   AS amarillas,
               SUM(COALESCE(CASE WHEN ej.estadistica='redCards' THEN ej.valor END, 0))      AS rojas,
               SUM(COALESCE(CASE WHEN ej.estadistica='saves' THEN ej.valor END, 0))         AS paradas,
               SUM(COALESCE(CASE WHEN ej.estadistica='goalsConceded' THEN ej.valor END, 0)) AS goles_contra,
               SUM(COALESCE(CASE WHEN ej.estadistica='ownGoals' THEN ej.valor END, 0))      AS autogoles,
               SUM(COALESCE(CASE WHEN ej.estadistica='foulsCommitted' THEN ej.valor END, 0))AS faltas,
               SUM(COALESCE(CASE WHEN ej.estadistica='foulsSuffered' THEN ej.valor END, 0)) AS faltas_recibidas
        FROM estadisticas_jugador ej
        JOIN partidos p ON p.id = ej.partido_id AND p.anio = ?
        JOIN jugadores j ON j.id = ej.jugador_id
        LEFT JOIN equipos eq ON eq.id = ej.equipo_id
        GROUP BY ej.jugador_id, ej.equipo_id
        HAVING pj > 0
        """,
        (anio,),
    ):
        jugador = dict(fila)
        for clave in (
            "pj",
            "goles",
            "asistencias",
            "tiros",
            "tiros_arco",
            "amarillas",
            "rojas",
            "paradas",
            "goles_contra",
            "autogoles",
            "faltas",
            "faltas_recibidas",
        ):
            jugador[clave] = int(jugador[clave] or 0)
        jugador["posicion"] = POSICIONES_ES.get(
            (jugador.get("posicion") or "").upper(), jugador.get("posicion") or "N/D"
        )
        pj = jugador["pj"] or 0
        jugador["goles_pj"] = round(jugador["goles"] / pj, 2) if pj else 0.0
        jugador["asist_pj"] = round(jugador["asistencias"] / pj, 2) if pj else 0.0
        jugador["goles_detalle"] = detalle_goles.get((jugador["id"], jugador["equipo_id"]), [])
        jugadores.append(jugador)

    # Maximos de la liga, usados para normalizar el radar.
    maximos = {
        "posesion": max((e["posesion"] for e in equipos_resumen.values()), default=0),
        "precision_pases": max((e["precision_pases"] for e in equipos_resumen.values()), default=0),
    }
    for clave in ("tiros", "tiros_arco", "pases", "corners", "entradas_efectivas", "paradas"):
        valores = [(e[clave] / e["pj"]) if e["pj"] else 0 for e in equipos_resumen.values()]
        maximos[clave] = round(max(valores), 2) if valores else 0

    # Control de calidad: tabla oficial vs partidos.
    diferencias = 0
    for fila in posiciones:
        equipo = equipos_resumen.get(fila["equipo_id"])
        if not equipo:
            continue
        if (
            equipo["pts"] != fila["pts"]
            or equipo["gf"] != fila["gf"]
            or equipo["gc"] != fila["gc"]
        ):
            diferencias += 1

    detalle = con.execute(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN detalle_cargado = 1 THEN 1 ELSE 0 END) AS con_detalle
        FROM partidos WHERE anio = ?
        """,
        (anio,),
    ).fetchone()
    sin_stats = con.execute(
        """
        SELECT COUNT(*) AS n FROM partidos p
        WHERE p.anio = ? AND NOT EXISTS (
            SELECT 1 FROM estadisticas_equipo se WHERE se.partido_id = p.id
        )
        """,
        (anio,),
    ).fetchone()["n"]
    goles_eventos = defaultdict(int)
    for evento in eventos:
        goles_eventos[evento["partido_id"]] += 1
    discrepancias = sum(
        1
        for partido in partidos
        if partido["goles_local"] is not None
        and (partido["goles_local"] + partido["goles_visita"]) != goles_eventos.get(partido["id"], 0)
    )

    return {
        "anio": anio,
        "nombre": fila_temporada["nombre"],
        "actualizada": fila_temporada["actualizada"],
        "posiciones": posiciones,
        "equipos": equipos_resumen,
        "partidos": partidos_payload,
        "jugadores": jugadores,
        "maximos": maximos,
        "cobertura": {
            "partidos": detalle["total"],
            "con_detalle": detalle["con_detalle"] or 0,
            "sin_estadisticas": sin_stats,
            "jugadores": len(jugadores),
            "diferencias_tabla": diferencias,
            "partidos_con_eventos_discrepantes": discrepancias,
        },
    }
