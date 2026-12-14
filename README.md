# analizador-campeonatos

Analizador de la Primera División del fútbol chileno: ingesta de datos desde ESPN,
base local SQLite y dashboard HTML con tema aurinegro y marca "Journal of Freestyle" (CSDC).

## Alcance de la prueba (2026 Primera A)

Esta fase valida el producto con dos temporadas y una sola división:

**Dentro del alcance**
- Primera División de Chile 2025 y 2026 completas: 16 clubes, 240 partidos por temporada. El visor permite alternar entre temporadas.
- Tabla oficial, resultados y estadísticas de club basadas en goles y tarjetas: puntos, local/visita, goles, penales, amarillas, rojas, vallas invictas, rachas y goles por franja.
- KPIs por club: ganados, empatados y perdidos, tarjetas y penales, con desglose local/visita.
- Puntos y posición por fecha (1 a 30) por club, y versión comparada de hasta cuatro clubes en Comparador.
- Scouting de jugadores con apariciones, goles, asistencias, tiros, tarjetas, atajadas y goles recibidos.
- Cinco vistas: Tabla, Clubes, Comparador, Partidos y Jugadores.
- Exportación CSV de partidos y jugadores.
- Actualización manual desde ESPN, con cache local.

**Fuera del alcance de esta fase**
- Primera B, Copa Chile y otras divisiones o temporadas: el visor publicado contiene 2025 y 2026.
- Métricas avanzadas de club (posesión, tiros, pases, córners, entradas): se descargan y almacenan, pero no se muestran en esta fase.
- Minutos jugados, xG, lesiones, alineaciones/táctica y valores de mercado (no están en la fuente elegida).
- Predicciones o modelos.
- Servidor o multiusuario: el visor es estático y se publica en GitHub Pages.

**Criterio de aceptación**
- 240/240 partidos con estadísticas.
- Tabla oficial y calculada sin diferencias.
- Cobertura de jugadores y partidos administrativos documentada en este README.

## Uso rápido

```powershell
cd D:\IA\opencode\proyectos\personales\analizador-campeonatos
python actualizar.py --temporadas actual     # actualiza la temporada en curso
python -c "from src import dashboard; print(dashboard.generar())"  # solo regenera index.html
```

También se puede hacer doble clic en `actualizar.cmd` (actualiza y abre el visor) o en
`iniciar.cmd` (solo abre el visor; si no existe, lo genera).

Requisitos: Python 3.11+ y `pip install -r requirements.txt`. Chart.js está incluido en
`assets/`.

## Qué entrega

El visor (`index.html`) tiene cinco pestañas:

- **Tabla**: posiciones oficiales con forma reciente y KPIs de la liga.
- **Clubes**: lista ordenada por tabla con insignias; KPIs de ganados, empatados y perdidos
  con desglose local/visita; tarjetas y penales separados por condición; puntos y posición
  por fecha del club seleccionado. Al hacer clic en un KPI se abre el detalle por rival,
  jugador o partido.
- **Partidos**: resultados agrupados por número de fecha y fecha calendario en tarjetas,
  filtrables por club y condición, con orden cronológico configurable y exportación a CSV.
- **Comparador**: hasta cuatro clubes ordenados por tabla, con puntos y posición por fecha
  superpuestos, y gráficos compactos de puntos y de goles a favor/en contra.
- **Jugadores**: filtros por club, posición, nombre y partidos mínimos; top 10 de goleadores,
  asistencias y tarjetas, tabla simplificada ordenable por columna y exportación a CSV.
  Al hacer clic en un jugador de la tabla o en el gráfico de goleadores se abre el detalle
  de goles convertidos a cada rival.

## Fuente

ESPN, API pública sin key:

| Dato | Endpoint |
| --- | --- |
| Calendario y resultados | `site.api.espn.com/apis/site/v2/sports/soccer/chi.1/scoreboard?dates=AÑO&limit=1000` |
| Tabla oficial | `site.api.espn.com/apis/v2/sports/soccer/chi.1/standings?season=AÑO` |
| Detalle por partido | `site.api.espn.com/apis/site/v2/sports/soccer/chi.1/summary?event=ID` |

La liga se identifica como `chi.1` (Primera División de Chile). Las respuestas se guardan
comprimidas en `datos/cache/` para poder reprocesar sin volver a descargar.

### Qué se extrae

- **Club por partido**: goles, tarjetas, penales, faltas, córners, fuera de juego, tiros,
  tiros al arco, posesión, pases, centros, entradas, intercepciones, despejes y bloqueos.
- **Jugador por partido**: apariciones, goles, asistencias, tiros, tiros al arco, tarjetas,
  atajadas, goles recibidos, autogoles y faltas.
- **Partido**: marcador, goles con minuto, penales, autogoles y tarjetas.
- **Tabla**: posición, puntos, PJ, G/E/P, goles a favor y en contra.

Las métricas avanzadas de club (posesión, tiros, pases, córners, entradas, intercepciones,
despejes y bloqueos) se descargan y almacenan en la base, pero no se muestran en el dashboard
de esta fase.

## Estructura

```
analizador-campeonatos/
  index.html             # visor generado (publicado en GitHub Pages)
  assets/
    chart.umd.min.js
    logo-jof.png
    escudos/             # insignias locales de los clubes
  actualizar.py          # CLI de ingesta y generacion
  actualizar.cmd         # actualiza y abre el visor
  iniciar.cmd            # abre el visor
  src/
    config.py            # liga, temporadas, rutas
    espn.py              # cliente HTTP con reintentos y cache gzip
    db.py                # esquema SQLite y escrituras
    ingesta.py           # parseo de scoreboard, standings y summary
    agregados.py         # agregados por temporada, club y jugador
    dashboard.py         # arma el payload y renderiza index.html
  datos/                 # local, fuera del repo (.gitignore)
    campeonatos.db
    cache/
    datos.json
  web/
    plantilla.html       # interfaz fuente
```

## Publicación en GitHub Pages

- Repositorio público: `https://github.com/journaloffreestyle/analizador-campeonatos`
- Visor: `https://journaloffreestyle.github.io/analizador-campeonatos/`
- Pages se sirve desde la raíz de la rama `main` (`index.html` + `assets/`).
- `index.html` es generado por `src/dashboard.py` y se versiona para que Pages lo publique.
- `datos/` (base, cache y payload de depuración) no se sube al repositorio.

## Modelo de datos

- `temporadas`, `equipos`, `partidos`, `posiciones`.
- `estadisticas_equipo`: formato largo (partido, equipo, estadística, valor).
- `estadisticas_jugador`: formato largo (partido, jugador, equipo, estadística, valor).
- `eventos`: goles, penales, autogoles y tarjetas con minuto.

El formato largo permite sumar estadísticas nuevas sin migrar el esquema.

## Controles de calidad

Al generar el dashboard, el pipeline compara los puntos y goles calculados desde los partidos
contra la tabla oficial de ESPN. También cuenta los partidos cuyos goles en eventos no coinciden
con el marcador oficial (resoluciones administrativas) y los partidos sin estadísticas.
Esos controles quedan registrados en `datos/datos.json` y se resumen aquí; la pestaña
"Datos y fuente" se retiró del alcance de esta fase.

Estado de las temporadas al 2026-12-14:

- 2026: 240/240 partidos con estadísticas de equipo y planillas; 16 clubes, 506 jugadores con al menos un partido; tabla oficial y tabla calculada con 0 diferencias; 2 partidos con marcador administrativo distinto a los goles registrados en eventos.
- 2025: 240/240 partidos con detalle; 16 clubes, 450 jugadores con al menos un partido; tabla oficial y tabla calculada con 0 diferencias; 1 partido con marcador administrativo distinto a los goles registrados en eventos; 160/240 partidos con estadísticas de equipo y planillas.

## Límites conocidos

- **Temporada 2025 sin planillas en ESPN (febrero-mayo)**: 80 partidos jugados entre el 2025-02-15 y el 2025-05-20 no tienen estadísticas de equipo ni de jugador en ESPN (boxscore vacío y rosters sin stats). Los KPIs de club basados en planilla (tarjetas, posesión, tiros, faltas, córners, pases) y la tabla de jugadores (partidos jugados, goles, asistencias) solo cubren los 160 partidos restantes de la temporada. Resultados, tabla oficial, forma, rachas, penales y goles por franja están completos porque salen del marcador y de los eventos.
- **Sin minutos jugados ni xG**: los ratios por jugador se calculan por partido disputado.
- **Posición del jugador**: si siempre ingresó desde el banco queda como `SUP`; ESPN no
  informa una posición específica en ese caso.
- **Partidos administrativos**: se conserva el marcador oficial para la tabla y los eventos
  jugados para goles y tarjetas, por lo que pueden no coincidir.
- **Tarjetas**: las de la tabla y las de los eventos pueden diferir levemente según la fuente.
- **Penales**: se cuentan desde los eventos de gol. La estadística de penales por equipo de ESPN es
  inconsistente (registra más convertidos que ejecutados o deja penales en cero), por lo que no se
  muestran intentos fallados.
- **API no documentada**: ESPN puede cambiar endpoints o formatos; el cliente valida y falla
  con mensaje explícito. El cache permite regenerar el dashboard sin red.

## Actualización

`python actualizar.py` descarga solo lo que falta: si un partido ya tiene detalle cargado no
lo vuelve a pedir. `--forzar` reconstruye la temporada completa. `--sin-detalle` carga solo
calendario y tabla.
