"""Configuracion del proyecto analizador-campeonatos."""

from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
CACHE = DATOS / "cache"
WEB = RAIZ / "web"
PUBLICO = RAIZ
ASSETS = RAIZ / "assets"
DB = DATOS / "campeonatos.db"

# ESPN usa "chi.1" para la Primera Division de Chile.
LIGA = "chi.1"
NOMBRE_LIGA = "Primera Division de Chile"

# Temporadas de formato anual (calendario). Chile juega torneos anuales desde 2018.
# Se extiende solo hasta el ano en curso para que la actualizacion siga funcionando.
TEMPORADAS = list(range(2018, datetime.now().year + 1))

# Fase de prueba: el dashboard muestra solo estas temporadas.
# Dejar en None para mostrar todas las que esten cargadas en la base.
TEMPORADAS_VISIBLES = [2026]

BASE_SITE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
BASE_V2 = "https://site.api.espn.com/apis/v2/sports/soccer"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)

# Pausa entre descargas de resumenes para no golpear la API.
PAUSA_PARTIDO = 0.15
