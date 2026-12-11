"""Pruebas unitarias de los calculos y parseos basicos."""

from __future__ import annotations

import unittest

from src import agregados, ingesta


class TestFranjas(unittest.TestCase):
    def test_limites(self):
        self.assertEqual(agregados._franja(0), 0)
        self.assertEqual(agregados._franja(15), 0)
        self.assertEqual(agregados._franja(16), 1)
        self.assertEqual(agregados._franja(45), 2)
        self.assertEqual(agregados._franja(46), 3)
        self.assertEqual(agregados._franja(75), 4)
        self.assertEqual(agregados._franja(76), 5)
        self.assertIsNone(agregados._franja(None))


class TestRachas(unittest.TestCase):
    def test_rachas(self):
        max_ganados, max_invicto = agregados._calcular_rachas(["G", "G", "E", "P", "G", "G", "G"])
        self.assertEqual(max_ganados, 3)
        self.assertEqual(max_invicto, 3)

    def test_forma(self):
        self.assertEqual(agregados._forma(["G", "E", "P", "G", "G", "P"]), "EPGGP")


class TestParseoEventos(unittest.TestCase):
    def test_gol_y_tarjetas(self):
        competicion = {
            "details": [
                {
                    "type": {"text": "Goal"},
                    "clock": {"value": 124.0},
                    "team": {"id": "1"},
                    "scoringPlay": True,
                    "athletesInvolved": [{"id": "9", "displayName": "Jugador"}],
                },
                {
                    "type": {"text": "Yellow Card"},
                    "clock": {"value": 1500.0},
                    "team": {"id": "2"},
                    "yellowCard": True,
                },
                {
                    "type": {"text": "Penalty - Scored"},
                    "clock": {"value": 2700.0},
                    "team": {"id": "1"},
                    "scoringPlay": True,
                    "penaltyKick": True,
                },
                {
                    "type": {"text": "Own Goal"},
                    "clock": {"value": 3000.0},
                    "team": {"id": "2"},
                    "scoringPlay": True,
                    "ownGoal": True,
                },
            ]
        }
        eventos = ingesta._parsear_eventos(competicion)
        self.assertEqual(len(eventos), 4)
        self.assertEqual(eventos[0]["minuto"], 2.1)
        self.assertEqual(eventos[0]["es_gol"], 1)
        self.assertEqual(eventos[1]["es_amarilla"], 1)
        self.assertEqual(eventos[1]["es_gol"], 0)
        self.assertEqual(eventos[2]["es_penal"], 1)
        self.assertEqual(eventos[3]["es_autogol"], 1)


class TestParseoPosiciones(unittest.TestCase):
    def test_tabla(self):
        datos = {
            "children": [
                {
                    "standings": {
                        "entries": [
                            {
                                "team": {"id": "10"},
                                "stats": [
                                    {"name": "rank", "displayValue": "1"},
                                    {"name": "gamesPlayed", "displayValue": "30"},
                                    {"name": "wins", "displayValue": "20"},
                                    {"name": "ties", "displayValue": "5"},
                                    {"name": "losses", "displayValue": "5"},
                                    {"name": "pointsFor", "displayValue": "64"},
                                    {"name": "pointsAgainst", "displayValue": "33"},
                                    {"name": "points", "displayValue": "65"},
                                ],
                            }
                        ]
                    }
                }
            ]
        }
        filas = ingesta._parsear_posiciones(datos, 2026)
        self.assertEqual(len(filas), 1)
        self.assertEqual(filas[0]["equipo_id"], "10")
        self.assertEqual(filas[0]["puntos"], 65)
        self.assertEqual(filas[0]["goles_favor"], 64)


if __name__ == "__main__":
    unittest.main()
