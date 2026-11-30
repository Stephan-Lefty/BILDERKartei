"""Die Sprachumschaltung – und die Zusage, die sie gibt.

Ein Wörterbuch statt Qt Linguist ist nur vertretbar, wenn es sich
prüfen lässt. Diese Tests sind die Gegenleistung für die
Entscheidung: Sie belegen, dass die englische Fassung vollständig ist
und dass keine Platzhalter verlorengehen.
"""

from __future__ import annotations

import re
import string
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import sprache  # noqa: E402


def _platzhalter(text: str) -> set[str]:
    return {
        feld for _, feld, _, _ in string.Formatter().parse(text) if feld is not None
    }


class WoerterbuchTest(unittest.TestCase):
    def test_jede_sprache_ist_bekannt(self):
        for kuerzel in sprache.WOERTERBUCH:
            self.assertIn(kuerzel, sprache.SPRACHEN)

    def test_keine_uebersetzung_ist_leer(self):
        """Ein leerer Knopf ist schlimmer als ein deutsch beschrifteter."""
        for kuerzel, eintraege in sprache.WOERTERBUCH.items():
            for deutsch, fremd in eintraege.items():
                with self.subTest(sprache=kuerzel, text=deutsch):
                    self.assertTrue(fremd.strip())

    def test_platzhalter_stimmen_ueberein(self):
        """Sonst verschwindet eine Zahl stillschweigend aus der Meldung."""
        for kuerzel, eintraege in sprache.WOERTERBUCH.items():
            for deutsch, fremd in eintraege.items():
                with self.subTest(sprache=kuerzel, text=deutsch):
                    self.assertEqual(_platzhalter(deutsch), _platzhalter(fremd))

    def test_keine_deutschen_umlaute_in_der_englischen_fassung(self):
        """Ein grober, aber wirksamer Hinweis auf vergessene Einträge."""
        for deutsch, englisch in sprache.WOERTERBUCH["en"].items():
            with self.subTest(text=deutsch):
                self.assertFalse(
                    re.search(r"[äöüßÄÖÜ]", englisch),
                    f"»{englisch}« sieht nicht übersetzt aus",
                )


class UmschaltenTest(unittest.TestCase):
    def setUp(self):
        self.vorher = sprache.aktuelle()

    def tearDown(self):
        sprache.setzen(self.vorher)

    def test_deutsch_gibt_den_text_unveraendert(self):
        sprache.setzen("de")
        self.assertEqual(sprache._("Suchen"), "Suchen")

    def test_englisch_uebersetzt(self):
        sprache.setzen("en")
        self.assertEqual(sprache._("Suchen"), "Search")

    def test_unbekannter_text_bleibt_stehen(self):
        """Lieber deutsch als leer."""
        sprache.setzen("en")
        self.assertEqual(sprache._("Gibt es nicht"), "Gibt es nicht")

    def test_unbekannte_sprache_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            sprache.setzen("fr")

    def test_ist_englisch(self):
        sprache.setzen("en")
        self.assertTrue(sprache.ist_englisch())
        sprache.setzen("de")
        self.assertFalse(sprache.ist_englisch())


class SystemspracheTest(unittest.TestCase):
    def test_kennt_nur_was_es_gibt(self):
        self.assertIn(sprache.systemsprache(), sprache.SPRACHEN)


class EinstellungTest(unittest.TestCase):
    def test_speichern_und_laden(self):
        from bilderkartei import pfade

        with tempfile.TemporaryDirectory() as ordner:
            echte = pfade.einstellungen_dir
            pfade.einstellungen_dir = lambda: Path(ordner)
            try:
                sprache.speichern("en")
                self.assertEqual(sprache.laden(), "en")
            finally:
                pfade.einstellungen_dir = echte

    def test_unbekannte_sprache_wird_nicht_gespeichert(self):
        with self.assertRaises(ValueError):
            sprache.speichern("fr")


if __name__ == "__main__":
    unittest.main()
