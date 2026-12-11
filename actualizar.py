"""Actualiza la base local desde ESPN y regenera el dashboard.

Ejemplos:
    python actualizar.py                    # temporada actual (2026)
    python actualizar.py --temporadas 2018-2026
    python actualizar.py --temporadas 2026 --forzar
    python actualizar.py --solo-dashboard
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src import config, db, ingesta  # noqa: E402
from src.espn import ClienteESPN  # noqa: E402


def _temporadas(texto: str) -> list[int]:
    texto = texto.strip().lower()
    if texto in {"actual", "ultima", "ultima-temporada"}:
        return [max(config.TEMPORADAS)]
    if "-" in texto:
        desde, hasta = texto.split("-", 1)
        return list(range(int(desde), int(hasta) + 1))
    return [int(parte) for parte in texto.split(",") if parte.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Actualiza el analizador de campeonatos")
    parser.add_argument(
        "--temporadas",
        default=str(max(config.TEMPORADAS)),
        help="Temporadas a cargar: '2026', '2018-2026' o 'actual'",
    )
    parser.add_argument("--forzar", action="store_true", help="Vuelve a descargar todo")
    parser.add_argument("--sin-detalle", action="store_true", help="Solo resultados y tabla")
    parser.add_argument("--sin-dashboard", action="store_true", help="No regenera el HTML")
    parser.add_argument("--pausa", type=float, default=config.PAUSA_PARTIDO, help="Pausa entre partidos")
    args = parser.parse_args(argv)

    anios = _temporadas(args.temporadas)
    con = db.conectar()
    db.crear_esquema(con)
    cliente = ClienteESPN(pausa=args.pausa)

    for anio in anios:
        print(f"\n== Temporada {anio} ==", flush=True)
        resultado = ingesta.ingerir_temporada(
            con,
            anio,
            cliente=cliente,
            forzar=args.forzar,
            con_detalle=not args.sin_detalle,
        )
        print(
            f"[{anio}] partidos={resultado['partidos']} "
            f"detalles_nuevos={resultado['detalles']}",
            flush=True,
        )

    con.close()

    if not args.sin_dashboard:
        from src import dashboard

        ruta = dashboard.generar()
        print(f"\nDashboard: {ruta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
