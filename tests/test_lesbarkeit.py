"""Wächter über das Prüfwerkzeug selbst.

Ein Prüfwerkzeug mit einer Lücke sagt »alles lesbar« und meint »alles,
wonach ich gesucht habe«. Dieser Test zählt nach, ob jedes Fenster der
Oberfläche in `werkzeuge/lesbarkeit.py` eingetragen ist – die Liste dort
ist eine Tabelle, und Tabellen veralten.
"""

from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "werkzeuge"))


def _fensterklassen_der_oberflaeche() -> set[str]:
    """Alle Klassen in bilderkartei/ui, die ein Fenster sind.

    Gelesen wird der Quelltext, nicht importiert: So fällt ein neues
    Fenster auch dann auf, wenn es noch nirgends benutzt wird.
    """
    fenster: set[str] = set()
    for datei in (WURZEL / "bilderkartei" / "ui").glob("*.py"):
        baum = ast.parse(datei.read_text(encoding="utf-8"))
        for knoten in ast.walk(baum):
            if not isinstance(knoten, ast.ClassDef):
                continue
            basen = {
                b.id if isinstance(b, ast.Name) else getattr(b, "attr", "")
                for b in knoten.bases
            }
            if basen & {"QMainWindow", "QDialog"}:
                fenster.add(knoten.name)
            elif "QWidget" in basen and knoten.name[0].isupper():
                # Ein QWidget ist nur dann ein Fenster, wenn es als
                # solches geöffnet wird – erkennbar an Qt.Window im
                # Aufruf von super().__init__.
                quelle = ast.unparse(knoten)
                if "Qt.Window" in quelle:
                    fenster.add(knoten.name)
    return fenster


class LesbarkeitswerkzeugTest(unittest.TestCase):
    def test_jedes_fenster_wird_geprueft(self):
        import lesbarkeit

        eingetragen = lesbarkeit.fensternamen()
        vorhanden = _fensterklassen_der_oberflaeche()
        # Die Bauplantabelle nennt teils Varianten eines Fensters
        # (»ProgrammWahl (leer)«), deshalb auf Enthaltensein prüfen.
        for klasse in vorhanden:
            self.assertTrue(
                any(klasse in eintrag for eintrag in eingetragen),
                f"{klasse} steht in keinem Bauplan von werkzeuge/lesbarkeit.py – "
                "dieses Fenster würde nie auf abgeschnittenen Text geprüft.",
            )

    def test_es_gibt_ueberhaupt_fenster_zu_finden(self):
        """Sonst wäre der Test oben immer grün, auch wenn er nichts tut."""
        self.assertGreaterEqual(len(_fensterklassen_der_oberflaeche()), 3)

    def test_alle_schriftgroessen_werden_durchgespielt(self):
        import lesbarkeit

        self.assertIn(9, lesbarkeit.GROESSEN)
        self.assertIn(24, lesbarkeit.GROESSEN)
        self.assertGreaterEqual(len(lesbarkeit.GROESSEN), 5)
