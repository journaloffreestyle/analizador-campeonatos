"""Cliente HTTP para la API publica de ESPN (sin key) con cache en disco."""

from __future__ import annotations

import gzip
import json
import time
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from . import config


def crear_sesion() -> requests.Session:
    sesion = requests.Session()
    sesion.headers.update({"User-Agent": config.USER_AGENT, "Accept": "application/json"})
    reintentos = Retry(
        total=4,
        connect=4,
        read=4,
        backoff_factor=0.6,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
    )
    sesion.mount("https://", HTTPAdapter(max_retries=reintentos))
    return sesion


class ClienteESPN:
    def __init__(self, cache_dir: Path | None = None, pausa: float | None = None):
        self.sesion = crear_sesion()
        self.cache_dir = Path(cache_dir or config.CACHE)
        self.pausa = config.PAUSA_PARTIDO if pausa is None else pausa

    # -- utilidades de cache -------------------------------------------------
    def _ruta_cache(self, *partes: str) -> Path:
        ruta = self.cache_dir.joinpath(*partes)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        return ruta

    def _leer_cache(self, ruta: Path):
        if ruta.exists():
            if ruta.suffix == ".gz":
                with gzip.open(ruta, "rt", encoding="utf-8") as archivo:
                    return json.load(archivo)
            return json.loads(ruta.read_text(encoding="utf-8"))
        # Compatibilidad con cache antiguo sin comprimir.
        if ruta.suffix == ".gz":
            antigua = ruta.with_suffix("")
            if antigua.exists():
                return json.loads(antigua.read_text(encoding="utf-8"))
        return None

    def _guardar_cache(self, ruta: Path, datos) -> None:
        if ruta.suffix == ".gz":
            with gzip.open(ruta, "wt", encoding="utf-8", compresslevel=6) as archivo:
                json.dump(datos, archivo, ensure_ascii=False)
        else:
            ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")

    def _get(self, url: str, params: dict | None = None, timeout: int = 40):
        respuesta = self.sesion.get(url, params=params, timeout=timeout)
        respuesta.raise_for_status()
        return respuesta.json()

    # -- endpoints -----------------------------------------------------------
    def scoreboard(self, anio: int, forzar: bool = False) -> dict:
        ruta = self._ruta_cache(str(anio), "scoreboard.json.gz")
        if not forzar:
            datos = self._leer_cache(ruta)
            if datos is not None:
                return datos
        datos = self._get(
            f"{config.BASE_SITE}/{config.LIGA}/scoreboard",
            params={"dates": str(anio), "limit": 1000},
        )
        self._guardar_cache(ruta, datos)
        return datos

    def posiciones(self, anio: int, forzar: bool = False) -> dict:
        ruta = self._ruta_cache(str(anio), "posiciones.json.gz")
        if not forzar:
            datos = self._leer_cache(ruta)
            if datos is not None:
                return datos
        datos = self._get(
            f"{config.BASE_V2}/{config.LIGA}/standings",
            params={"season": anio},
        )
        self._guardar_cache(ruta, datos)
        return datos

    def resumen(self, partido_id: str, anio: int, forzar: bool = False) -> dict:
        ruta = self._ruta_cache(str(anio), "partidos", f"{partido_id}.json.gz")
        if not forzar:
            datos = self._leer_cache(ruta)
            if datos is not None:
                return datos
        datos = self._get(
            f"{config.BASE_SITE}/{config.LIGA}/summary",
            params={"event": partido_id},
        )
        self._guardar_cache(ruta, datos)
        if self.pausa:
            time.sleep(self.pausa)
        return datos
