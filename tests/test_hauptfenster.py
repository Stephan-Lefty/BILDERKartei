"""Die Schlagwörter am einzelnen Bild bearbeiten.

Geprüft wird hier gegen ein wirklich aufgebautes Fenster, nicht gegen
die Datenbank allein. Die Datenbankseite hat eigene Tests und war auch
schon grün, als die Oberfläche das Entfernen noch gar nicht anbot – ein
Beleg dafür, dass »Tests grün« und »der Anwender kann es« zwei
verschiedene Aussagen sind.

**Das Fenster wird gezeigt und wieder geschlossen.** Ein Qt-Fenster,
das nie `show()` gesehen hat, teilt seinen Kindern keine Geometrie zu;
Fehler, die erst beim Anzeigen auftreten, blieben sonst verborgen.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

from bilderkartei import datenbank  # noqa: E402
from bilderkartei.erkennung import Befund  # noqa: E402

try:
    from PySide6.QtWidgets import QApplication

    from bilderkartei.ui.hauptfenster import Hauptfenster

    QT_DA = True
except ImportError:  # pragma: no cover - ohne PySide6 wird übersprungen
    QT_DA = False


@unittest.skipUnless(QT_DA, "PySide6 fehlt")
class SchlagwoerterAmBildTest(unittest.TestCase):
    """Stephans Vorgabe: »Tags im Bild löschen und hinzufügen«."""

    @classmethod
    def setUpClass(cls):
        # Eine QApplication je Prozess. Eine zweite wirft, und die
        # anderen Testdateien können längst eine angelegt haben.
        cls.anwendung = QApplication.instance() or QApplication([])

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        ort = Path(self.ordner.name) / "k.sqlite"
        with datenbank.Kartei.oeffnen(ort) as kartei:
            self.bild, _ = kartei.fundort_merken(
                Befund(
                    Path("/a/1.jpg"), 1, "h1", "JPEG", "JPG", True, False,
                    aufnahme_zeit="2026-10-17 11:41:14", kamera="ILCE-6600",
                )
            )
        self.fenster = Hauptfenster(kartei_datei=ort)
        self.fenster.show()
        self.fenster._tagliste_fuellen(self.bild)

    def tearDown(self):
        self.fenster.close()
        self.fenster.kartei.schliessen()
        self.fenster.deleteLater()
        self.ordner.cleanup()

    def _sichtbar(self) -> list[str]:
        liste = self.fenster.bildtags
        return [liste.item(i).text() for i in range(liste.count())]

    def test_zeit_und_kamera_stehen_da(self):
        self.assertIn("2026", self._sichtbar())
        self.assertIn("Sony 6600", self._sichtbar())

    def test_englische_form_nur_wenn_sie_abweicht(self):
        """»2026 · 2026« wäre doppelt und sagte nichts."""
        self.assertIn("Oktober · october", self._sichtbar())
        self.assertIn("2026", self._sichtbar())

    def test_hinzufuegen_ueber_das_eingabefeld(self):
        self.fenster.tagfeld.setText("Buchenrinde")
        self.fenster._tag_hinzufuegen()
        self.assertIn("Buchenrinde", self._sichtbar())
        self.assertEqual(self.fenster.tagfeld.text(), "", "Feld wird geleert")

    def test_komma_teilt_wie_im_suchfeld(self):
        self.fenster.tagfeld.setText("Nebel, Herbst, Wald")
        self.fenster._tag_hinzufuegen()
        for wort in ("Nebel", "Herbst", "Wald"):
            self.assertIn(wort, self._sichtbar())

    def test_entfernen_nimmt_das_ausgewaehlte_weg(self):
        liste = self.fenster.bildtags
        for i in range(liste.count()):
            if liste.item(i).text() == "Sony 6600":
                liste.item(i).setSelected(True)
        self.fenster._tag_entfernen()
        self.assertNotIn("Sony 6600", self._sichtbar())

    def test_knopf_bleibt_aus_ohne_auswahl(self):
        self.assertFalse(self.fenster.knopf_tag_minus.isEnabled())

    def test_knopf_heisst_im_singular_bei_einem(self):
        """Ein Knopf, der »Ausgewählte entfernen« heißt und eines
        entfernt, liest sich wie ein Fehler."""
        self.fenster.bildtags.item(0).setSelected(True)
        self.assertTrue(self.fenster.knopf_tag_minus.isEnabled())
        self.assertEqual(
            self.fenster.knopf_tag_minus.text(), "Ausgewähltes entfernen"
        )

    def test_entferntes_wird_benannt(self):
        """Sonst wirkt das Ausbleiben später wie ein Fehler."""
        self.fenster.bildtags.item(0).setSelected(True)
        self.fenster._tag_entfernen()
        self.assertIn("Von Hand entfernt", self.fenster.tag_hinweis.text())

    def test_ohne_bild_ist_nichts_zu_bearbeiten(self):
        self.fenster._tagliste_fuellen(None)
        self.assertFalse(self.fenster.tagfeld.isEnabled())
        self.assertFalse(self.fenster.knopf_tag_plus.isEnabled())
        self.assertFalse(self.fenster.knopf_tag_minus.isEnabled())
        self.assertEqual(self.fenster.bildtags.count(), 0)

    def test_der_platzhalter_laesst_sich_nicht_auswaehlen(self):
        """»Noch nicht verschlagwortet.« ist kein Schlagwort.

        Wäre er auswählbar, schaltete er den Entfernen-Knopf frei, und
        ein Klick darauf täte nichts – ein Knopf, der nichts tut, sieht
        aus wie ein kaputtes Programm.
        """
        with datenbank.Kartei.oeffnen(
            Path(self.ordner.name) / "leer.sqlite"
        ) as kartei:
            leer, _ = kartei.fundort_merken(
                Befund(Path("/b/1.jpg"), 9, "h9", "JPEG", "JPG", True, False)
            )
            self.fenster.kartei.schliessen()
            self.fenster.kartei = kartei
            self.fenster._tagliste_fuellen(leer)
            self.assertEqual(self._sichtbar(), ["Noch nicht verschlagwortet."])
            self.fenster.bildtags.item(0).setSelected(True)
            self.assertFalse(self.fenster.knopf_tag_minus.isEnabled())
            self.fenster.kartei = datenbank.Kartei.oeffnen(
                Path(self.ordner.name) / "k.sqlite"
            )


if __name__ == "__main__":
    unittest.main()
