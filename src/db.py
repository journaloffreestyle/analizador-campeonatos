"""Esquema SQLite y operaciones de escritura del pipeline."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from . import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS temporadas (
    anio        INTEGER PRIMARY KEY,
    nombre      TEXT,
    actualizada TEXT
);

CREATE TABLE IF NOT EXISTS equipos (
    id           TEXT PRIMARY KEY,
    nombre       TEXT NOT NULL,
    nombre_corto TEXT,
    abreviatura  TEXT,
    color        TEXT,
    color_alt    TEXT,
    logo         TEXT
);

CREATE TABLE IF NOT EXISTS partidos (
    id              TEXT PRIMARY KEY,
    anio            INTEGER NOT NULL,
    fecha           TEXT,
    estado          TEXT,
    local_id        TEXT,
    visita_id       TEXT,
    goles_local     INTEGER,
    goles_visita    INTEGER,
    estadio         TEXT,
    asistencia      INTEGER,
    detalle_cargado INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_partidos_anio ON partidos(anio);
CREATE INDEX IF NOT EXISTS idx_partidos_local ON partidos(local_id);
CREATE INDEX IF NOT EXISTS idx_partidos_visita ON partidos(visita_id);

CREATE TABLE IF NOT EXISTS estadisticas_equipo (
    partido_id  TEXT NOT NULL,
    equipo_id   TEXT NOT NULL,
    condicion   TEXT NOT NULL,
    estadistica TEXT NOT NULL,
    valor       REAL,
    PRIMARY KEY (partido_id, equipo_id, estadistica)
);

CREATE INDEX IF NOT EXISTS idx_stats_equipo_equipo ON estadisticas_equipo(equipo_id);

CREATE TABLE IF NOT EXISTS eventos (
    partido_id  TEXT NOT NULL,
    indice      INTEGER NOT NULL,
    minuto      REAL,
    periodo     INTEGER,
    tipo        TEXT,
    equipo_id   TEXT,
    jugador_id  TEXT,
    jugador     TEXT,
    descripcion TEXT,
    es_gol      INTEGER NOT NULL DEFAULT 0,
    es_penal    INTEGER NOT NULL DEFAULT 0,
    es_autogol  INTEGER NOT NULL DEFAULT 0,
    es_amarilla INTEGER NOT NULL DEFAULT 0,
    es_roja     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (partido_id, indice)
);

CREATE TABLE IF NOT EXISTS jugadores (
    id           TEXT PRIMARY KEY,
    nombre       TEXT,
    nombre_corto TEXT,
    posicion     TEXT
);

CREATE TABLE IF NOT EXISTS estadisticas_jugador (
    partido_id  TEXT NOT NULL,
    jugador_id  TEXT NOT NULL,
    equipo_id   TEXT NOT NULL,
    estadistica TEXT NOT NULL,
    valor       REAL,
    PRIMARY KEY (partido_id, jugador_id, estadistica)
);

CREATE INDEX IF NOT EXISTS idx_stats_jugador_jugador ON estadisticas_jugador(jugador_id);
CREATE INDEX IF NOT EXISTS idx_stats_jugador_equipo ON estadisticas_jugador(equipo_id);

CREATE TABLE IF NOT EXISTS posiciones (
    anio         INTEGER NOT NULL,
    equipo_id    TEXT NOT NULL,
    posicion     INTEGER,
    jugados      INTEGER,
    ganados      INTEGER,
    empatados    INTEGER,
    perdidos     INTEGER,
    goles_favor  INTEGER,
    goles_contra INTEGER,
    puntos       INTEGER,
    forma        TEXT,
    PRIMARY KEY (anio, equipo_id)
);
"""


def conectar(ruta: Path | str | None = None) -> sqlite3.Connection:
    ruta = Path(ruta or config.DB)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def crear_esquema(con: sqlite3.Connection) -> None:
    con.executescript(ESQUEMA)
    con.commit()


def upsert_equipo(con: sqlite3.Connection, equipo: dict) -> None:
    logo = equipo.get("logo")
    if not logo:
        logos = equipo.get("logos") or []
        logo = logos[0].get("href") if logos else None
    con.execute(
        """
        INSERT INTO equipos (id, nombre, nombre_corto, abreviatura, color, color_alt, logo)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            nombre=excluded.nombre,
            nombre_corto=excluded.nombre_corto,
            abreviatura=excluded.abreviatura,
            color=excluded.color,
            color_alt=excluded.color_alt,
            logo=excluded.logo
        """,
        (
            str(equipo.get("id")),
            equipo.get("displayName") or equipo.get("name") or "",
            equipo.get("shortDisplayName"),
            equipo.get("abbreviation"),
            equipo.get("color"),
            equipo.get("alternateColor"),
            logo,
        ),
    )


def upsert_partido(con: sqlite3.Connection, partido: dict) -> None:
    con.execute(
        """
        INSERT INTO partidos (id, anio, fecha, estado, local_id, visita_id,
                              goles_local, goles_visita, estadio, asistencia, detalle_cargado)
        VALUES (:id, :anio, :fecha, :estado, :local_id, :visita_id,
                :goles_local, :goles_visita, :estadio, :asistencia, :detalle_cargado)
        ON CONFLICT(id) DO UPDATE SET
            anio=excluded.anio,
            fecha=excluded.fecha,
            estado=excluded.estado,
            local_id=excluded.local_id,
            visita_id=excluded.visita_id,
            goles_local=excluded.goles_local,
            goles_visita=excluded.goles_visita,
            estadio=excluded.estadio,
            asistencia=excluded.asistencia
        """,
        partido,
    )


def marcar_detalle(con: sqlite3.Connection, partido_id: str) -> None:
    con.execute("UPDATE partidos SET detalle_cargado = 1 WHERE id = ?", (partido_id,))


def reemplazar_stats_equipo(
    con: sqlite3.Connection, partido_id: str, equipo_id: str, condicion: str, stats: dict
) -> None:
    con.execute(
        "DELETE FROM estadisticas_equipo WHERE partido_id = ? AND equipo_id = ?",
        (partido_id, equipo_id),
    )
    con.executemany(
        """
        INSERT INTO estadisticas_equipo (partido_id, equipo_id, condicion, estadistica, valor)
        VALUES (?, ?, ?, ?, ?)
        """,
        [(partido_id, equipo_id, condicion, nombre, valor) for nombre, valor in stats.items()],
    )


def reemplazar_eventos(con: sqlite3.Connection, partido_id: str, eventos: list[dict]) -> None:
    con.execute("DELETE FROM eventos WHERE partido_id = ?", (partido_id,))
    con.executemany(
        """
        INSERT INTO eventos (partido_id, indice, minuto, periodo, tipo, equipo_id,
                             jugador_id, jugador, descripcion, es_gol, es_penal, es_autogol,
                             es_amarilla, es_roja)
        VALUES (:partido_id, :indice, :minuto, :periodo, :tipo, :equipo_id,
                :jugador_id, :jugador, :descripcion, :es_gol, :es_penal, :es_autogol,
                :es_amarilla, :es_roja)
        """,
        eventos,
    )


def upsert_jugador(con: sqlite3.Connection, jugador: dict) -> None:
    posicion = jugador.get("posicion")
    if posicion and posicion.upper() in {"SUB", "SUBSTITUTE"}:
        posicion = None
    con.execute(
        """
        INSERT INTO jugadores (id, nombre, nombre_corto, posicion)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            nombre=excluded.nombre,
            nombre_corto=excluded.nombre_corto,
            posicion=COALESCE(excluded.posicion, jugadores.posicion)
        """,
        (
            str(jugador.get("id")),
            jugador.get("nombre") or jugador.get("displayName") or jugador.get("fullName") or "",
            jugador.get("nombre_corto") or jugador.get("shortName"),
            posicion,
        ),
    )


def reemplazar_stats_jugador(
    con: sqlite3.Connection, partido_id: str, equipo_id: str, jugador_id: str, stats: dict
) -> None:
    con.execute(
        "DELETE FROM estadisticas_jugador WHERE partido_id = ? AND jugador_id = ?",
        (partido_id, jugador_id),
    )
    con.executemany(
        """
        INSERT INTO estadisticas_jugador (partido_id, jugador_id, equipo_id, estadistica, valor)
        VALUES (?, ?, ?, ?, ?)
        """,
        [(partido_id, jugador_id, equipo_id, nombre, valor) for nombre, valor in stats.items()],
    )


def reemplazar_posiciones(con: sqlite3.Connection, anio: int, filas: list[dict]) -> None:
    con.execute("DELETE FROM posiciones WHERE anio = ?", (anio,))
    con.executemany(
        """
        INSERT INTO posiciones (anio, equipo_id, posicion, jugados, ganados, empatados,
                                perdidos, goles_favor, goles_contra, puntos, forma)
        VALUES (:anio, :equipo_id, :posicion, :jugados, :ganados, :empatados,
                :perdidos, :goles_favor, :goles_contra, :puntos, :forma)
        """,
        filas,
    )


def limpiar_temporada(con: sqlite3.Connection, anio: int) -> None:
    partidos = [r["id"] for r in con.execute("SELECT id FROM partidos WHERE anio = ?", (anio,))]
    for partido_id in partidos:
        con.execute("DELETE FROM estadisticas_equipo WHERE partido_id = ?", (partido_id,))
        con.execute("DELETE FROM eventos WHERE partido_id = ?", (partido_id,))
        con.execute("DELETE FROM estadisticas_jugador WHERE partido_id = ?", (partido_id,))
        con.execute("DELETE FROM partidos WHERE id = ?", (partido_id,))
    con.execute("DELETE FROM posiciones WHERE anio = ?", (anio,))
