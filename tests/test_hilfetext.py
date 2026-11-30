"""Die Hilfe im Programm.

Stephans Vorgabe vom 30.11.2026: »Jetzt die Hilfe im Programm bauen«.
Vorher gab es nur README und Docstrings – wer im Programm nicht
weiterkommt, klickt aber auf »Hilfe« und nicht auf GitHub.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import hilfetext, sprache  # noqa: E402


class AufbauTest(unittest.TestCase):
    def test_beide_sprachen_haben_gleich_viele_abschnitte(self):
        """Eine Hilfe, der auf Englisch ein Kapitel fehlt, ist
        schlechter als gar keine – niemand merkt, dass es fehlt."""
        laengen = {k: len(v) for k, v in hilfetext.ABSCHNITTE.items()}
        self.assertEqual(len(set(laengen.values())), 1, laengen)

    def test_jede_sprache_der_oberflaeche_hat_eine_hilfe(self):
        for kuerzel in sprache.SPRACHEN:
            with self.subTest(sprache=kuerzel):
                self.assertIn(kuerzel, hilfetext.ABSCHNITTE)

    def test_abschnitte_haben_dieselbe_zahl_an_absaetzen(self):
        """Ein fehlender Absatz ist eine fehlende Auskunft."""
        deutsch = hilfetext.ABSCHNITTE["de"]
        englisch = hilfetext.ABSCHNITTE["en"]
        for (de_titel, de_abs), (_en_titel, en_abs) in zip(deutsch, englisch):
            with self.subTest(abschnitt=de_titel):
                self.assertEqual(len(de_abs), len(en_abs))

    def test_kein_abschnitt_ist_leer(self):
        for kuerzel, abschnitte in hilfetext.ABSCHNITTE.items():
            for titel, absaetze in abschnitte:
                with self.subTest(sprache=kuerzel, abschnitt=titel):
                    self.assertTrue(titel.strip())
                    self.assertTrue(absaetze)


class InhaltTest(unittest.TestCase):
    """Was die Hilfe beantworten muss – die Punkte aus der TODO."""

    def _volltext(self, kuerzel: str) -> str:
        return " ".join(
            titel + " " + " ".join(absaetze)
            for titel, absaetze in hilfetext.ABSCHNITTE[kuerzel]
        ).casefold()

    def test_sagt_welche_schlagwoerter_nichts_kosten(self):
        text = self._volltext("de")
        # Die Suchwörter werden mit casefold() verglichen, deshalb
        # auch hier casefold() – sonst findet »schwarzweiß« das
        # »schwarzweiss« im gefalteten Text nicht. Derselbe Stolper
        # stein hat in diesem Programm schon die Farbe in die
        # Geräteliste einsortiert.
        for wort in ("monat", "jahr", "kamera", "schwarzweiß"):
            with self.subTest(wort=wort):
                self.assertIn(wort.casefold(), text)

    def test_sagt_dass_entferntes_nicht_zurueckkommt(self):
        self.assertIn("kommt nicht zurück", self._volltext("de"))
        self.assertIn("does not come back", self._volltext("en"))

    def test_erklaert_den_stapel(self):
        for kuerzel, wort in (("de", "stapel"), ("en", "batch")):
            with self.subTest(sprache=kuerzel):
                self.assertIn(wort, self._volltext(kuerzel))

    def test_sagt_dass_keine_datei_angefasst_wird(self):
        """Die wichtigste Zusage des Programms überhaupt."""
        self.assertIn("keine datei", self._volltext("de"))
        self.assertIn("no file is copied", self._volltext("en"))

    def test_erklaert_das_komma_in_der_suche(self):
        self.assertIn("komma", self._volltext("de"))
        self.assertIn("comma", self._volltext("en"))


class HtmlTest(unittest.TestCase):
    def test_jede_ueberschrift_steht_drin(self):
        html = hilfetext.als_html("de")
        for titel, _absaetze in hilfetext.ABSCHNITTE["de"]:
            self.assertIn(f"<h2>{titel}</h2>", html)

    def test_unbekannte_sprache_faellt_auf_deutsch_zurueck(self):
        """Lieber deutsch als leer."""
        self.assertEqual(hilfetext.fuer("fr"), hilfetext.ABSCHNITTE["de"])

    def test_keine_stilangaben(self):
        """Schrift und Farben kommen aus der Oberfläche.

        Eine Hilfe, die ihre eigene Schriftgröße mitbringt, ignoriert
        die Einstellung des Anwenders – und bei BILDERKartei ist die
        Schriftgröße geprüft bis 24 pt.
        """
        for kuerzel in hilfetext.ABSCHNITTE:
            html = hilfetext.als_html(kuerzel)
            with self.subTest(sprache=kuerzel):
                self.assertNotIn("style=", html)
                self.assertNotIn("<font", html)

    def test_die_auszeichnungen_sind_paarweise_geschlossen(self):
        """Ein offenes <b> färbt den Rest der Hilfe fett."""
        for kuerzel in hilfetext.ABSCHNITTE:
            html = hilfetext.als_html(kuerzel)
            for marke in ("b", "i"):
                with self.subTest(sprache=kuerzel, marke=marke):
                    self.assertEqual(
                        len(re.findall(f"<{marke}>", html)),
                        len(re.findall(f"</{marke}>", html)),
                    )


if __name__ == "__main__":
    unittest.main()
