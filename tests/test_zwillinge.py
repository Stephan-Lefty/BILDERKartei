"""Die Regel, welche Einträge dasselbe Foto meinen.

Sie entscheidet über eine Zusammenführung, die sich nicht zurücknehmen
lässt – deshalb steht hier vor allem, was **nicht** zusammengefasst
werden darf.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
sys.path.insert(0, str(WURZEL / "werkzeuge"))

from bilderkartei import datenbank  # noqa: E402
from bilderkartei.erkennung import Befund  # noqa: E402

from zwillinge_zusammenfuehren import gruppen_finden  # noqa: E402


class GruppenTest(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.kartei = datenbank.Kartei.oeffnen(Path(self.ordner.name) / "k.sqlite")
        self.zaehler = 0

    def tearDown(self):
        self.kartei.schliessen()
        self.ordner.cleanup()

    def _bild(self, pfad: str, zeit: str = "2026-02-14 09:47:44", roh: bool = False):
        self.zaehler += 1
        kennung, _ = self.kartei.fundort_merken(
            Befund(Path(pfad), self.zaehler * 100, f"h{self.zaehler}",
                   "ARW" if roh else "JPEG", "ARW" if roh else "JPG",
                   True, roh, aufnahme_zeit=zeit)
        )
        return kennung

    def test_rohdatei_und_jpeg_gehoeren_zusammen(self):
        self._bild("/a/jpg/B1.jpg")
        self._bild("/a/raw/B1.ARW", roh=True)
        gruppen = gruppen_finden(self.kartei)
        self.assertEqual(len(gruppen), 1)
        self.assertEqual(len(gruppen[0]), 2)

    def test_das_jpeg_wird_behalten(self):
        """Seine Vorschau entsteht ohne Umweg über exiftool."""
        self._bild("/a/raw/B1.ARW", roh=True)
        self._bild("/a/jpg/B1.jpg")
        behalten = gruppen_finden(self.kartei)[0][0]
        self.assertFalse(behalten["ist_roh"])

    def test_verschiedene_ordner_sind_kein_hindernis(self):
        """»Balkonwunder/STR00796.ARW« und »fertig/STR00796.jpg«."""
        self._bild("/a/Balkonwunder/STR00796.ARW", roh=True)
        self._bild("/a/fertig/STR00796.jpg")
        self.assertEqual(len(gruppen_finden(self.kartei)), 1)

    def test_fehlende_zeit_ist_kein_widerspruch(self):
        """112-mal in Stephans Archiv – dem Export fehlt das Feld."""
        self._bild("/a/B1.ARW", zeit="2026-02-14 09:47:44", roh=True)
        self._bild("/a/B1.jpg", zeit="")
        self.assertEqual(len(gruppen_finden(self.kartei)), 1)

    def test_verschiedene_zeiten_bleiben_getrennt(self):
        """Zwei Kameras können beide eine »IMG_0001« liefern."""
        self._bild("/a/urlaub/IMG_0001.jpg", zeit="2026-02-14 09:47:44")
        self._bild("/b/winter/IMG_0001.jpg", zeit="2025-12-01 11:00:00")
        self.assertEqual(gruppen_finden(self.kartei), [])

    def test_verschiedene_namen_bleiben_getrennt(self):
        """Auch bei gleicher Aufnahmezeit – eine Serie teilt sie sich."""
        self._bild("/a/B1.jpg")
        self._bild("/a/B2.jpg")
        self.assertEqual(gruppen_finden(self.kartei), [])

    def test_einzelnes_bild_bildet_keine_gruppe(self):
        self._bild("/a/B1.jpg")
        self.assertEqual(gruppen_finden(self.kartei), [])

    def test_gross_und_kleinschreibung_der_endung(self):
        self._bild("/a/B1.JPG")
        self._bild("/a/b1.arw", roh=True)
        self.assertEqual(len(gruppen_finden(self.kartei)), 1)

    def test_dreiergruppe_wird_erkannt(self):
        self._bild("/a/B1.jpg")
        self._bild("/a/B1.ARW", roh=True)
        self._bild("/a/B1.tif")
        self.assertEqual(len(gruppen_finden(self.kartei)[0]), 3)


if __name__ == "__main__":
    unittest.main()
