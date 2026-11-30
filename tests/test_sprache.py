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


class SchlagwoerterSchaltenMitTest(unittest.TestCase):
    """Die Kartei ist zweisprachig – die Anzeige soll es auch sein.

    Stephans Vorgabe vom 30.11.2026: »die Schlagwörter sollen auch
    mitschalten«. Vorher zeigte die englische Oberfläche weiterhin
    »Januar« und »schwarzweiß«.
    """

    def setUp(self):
        from bilderkartei import datenbank
        from bilderkartei.erkennung import Befund

        self.vorher = sprache.aktuelle()
        sprache.setzen("de")
        self.ordner = tempfile.TemporaryDirectory()
        self.kartei = datenbank.Kartei.oeffnen(Path(self.ordner.name) / "k.sqlite")
        self.bild, _ = self.kartei.fundort_merken(
            Befund(Path("/a/1.jpg"), 1, "h1", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-10-17 11:41:14", kamera="DJI FC7703")
        )
        self.kartei.farb_tag_setzen(self.bild, True)

    def tearDown(self):
        sprache.setzen(self.vorher)
        self.kartei.schliessen()
        self.ordner.cleanup()

    def _namen(self):
        return [de for de, _ in self.kartei.tags_von(self.bild)]

    def test_monat_auf_deutsch(self):
        self.assertIn("Oktober", self._namen())

    def test_monat_auf_englisch(self):
        """Und groß geschrieben – die Vergleichsspalte ist es nicht."""
        sprache.setzen("en")
        self.assertIn("October", self._namen())
        self.assertNotIn("Oktober", self._namen())

    def test_farbe_schaltet_mit(self):
        sprache.setzen("en")
        self.assertIn("black and white", self._namen())

    def test_kamera_schaltet_mit(self):
        self.assertIn("Drohnenaufnahme", self._namen())
        sprache.setzen("en")
        self.assertIn("drone shot", self._namen())

    def test_das_jahr_bleibt_gleich(self):
        """Eine Zahl braucht keine Übersetzung."""
        for kuerzel in ("de", "en"):
            sprache.setzen(kuerzel)
            self.assertIn("2026", self._namen())

    def test_die_seitenleiste_schaltet_mit(self):
        sprache.setzen("en")
        gruppen = {t: [z["de"] for z in zs] for t, zs in self.kartei.tags_fuer_leiste()}
        self.assertIn("October", gruppen["Monat"])
        self.assertIn("black and white", gruppen["Farbe"])

    def test_gesucht_wird_weiter_in_beiden_sprachen(self):
        """Das war schon so und soll es bleiben.

        Wer in der englischen Oberfläche »oktober« eintippt, findet
        seine Bilder trotzdem – die Suche sieht beide Spalten an.
        """
        sprache.setzen("en")
        self.assertEqual(len(self.kartei.suchen("oktober")), 1)
        self.assertEqual(len(self.kartei.suchen("october")), 1)

    def test_von_hand_eingetipptes_steht_in_beiden_spalten(self):
        """Ohne geratene Übersetzung.

        Ein falsches englisches Schlagwort fiele niemandem auf, der
        deutsch sucht, und verfälschte die Kartei still.
        """
        self.kartei.tag_hinzufuegen(self.bild, "Zugspitze")
        for kuerzel in ("de", "en"):
            sprache.setzen(kuerzel)
            self.assertIn("Zugspitze", self._namen())


class VollstaendigkeitTest(unittest.TestCase):
    """Jeder übersetzte Text muss auch eine Übersetzung haben.

    Das ist die Gegenleistung für die Entscheidung gegen Qt Linguist:
    Dort meldet `lupdate`, was fehlt. Hier tut es dieser Test – und
    ohne ihn wäre das Wörterbuch eine Liste, in die man etwas
    einzutragen vergisst.

    Gelesen wird der Quelltext, nicht der laufende Code: So fällt
    auch ein Text auf, der nur in einem seltenen Zweig vorkommt.
    """

    def _texte_unter_uebersetzung(self) -> set[str]:
        import ast

        gefunden = set()
        wurzel = Path(__file__).resolve().parent.parent / "bilderkartei"
        for datei in wurzel.rglob("*.py"):
            baum = ast.parse(datei.read_text(encoding="utf-8"))
            for knoten in ast.walk(baum):
                if (
                    isinstance(knoten, ast.Call)
                    and isinstance(knoten.func, ast.Name)
                    and knoten.func.id == "_"
                    and knoten.args
                    and isinstance(knoten.args[0], ast.Constant)
                    and isinstance(knoten.args[0].value, str)
                ):
                    gefunden.add(knoten.args[0].value)
        return gefunden

    def test_jeder_text_ist_uebersetzt(self):
        fehlend = sorted(
            self._texte_unter_uebersetzung() - set(sprache.WOERTERBUCH["en"])
        )
        self.assertEqual(
            fehlend, [], f"{len(fehlend)} Texte ohne englische Fassung"
        )

    def test_es_sind_ueberhaupt_texte_zu_finden(self):
        """Wächter über den Test selbst.

        Fände die Suche nichts – weil `_` einmal anders heißt –,
        wäre der Test oben immer grün und sagte nichts.
        """
        self.assertGreater(len(self._texte_unter_uebersetzung()), 100)
