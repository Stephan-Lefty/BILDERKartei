"""Formaterkennung und Fingerabdruck.

Geprüft wird an echten Dateien, nicht an gebastelten Bytefolgen: Ein Test,
der sich die Datei ausdenkt, prüft die eigene Vorstellung davon.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from bilderkartei import erkennung
from hilfen import bild_schreiben


class ErkennungTest(unittest.TestCase):
    def setUp(self) -> None:
        self.arbeit = Path(tempfile.mkdtemp(prefix="bk-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.arbeit, ignore_errors=True)

    # -- Formate -----------------------------------------------------------

    def test_erkennt_die_gaengigen_formate(self):
        for endung, format_, erwartet in (
            ("jpg", "JPEG", "JPEG"),
            ("png", "PNG", "PNG"),
            ("gif", "GIF", "GIF"),
            ("webp", "WEBP", "WEBP"),
            ("bmp", "BMP", "BMP"),
        ):
            with self.subTest(format=format_):
                datei = bild_schreiben(self.arbeit / f"bild.{endung}", format_)
                befund = erkennung.ansehen(datei)
                self.assertEqual(befund.typ, erwartet)
                self.assertTrue(befund.ist_bild)
                self.assertFalse(befund.ist_roh)

    def test_falsche_endung_wird_gemeldet_nicht_korrigiert(self):
        """Eine .jpg, die ein PNG ist – der Normalfall in alten Archiven."""
        datei = bild_schreiben(self.arbeit / "getarnt.jpg", "PNG")
        befund = erkennung.ansehen(datei)
        self.assertEqual(befund.typ, "PNG", "Der Inhalt entscheidet")
        self.assertFalse(befund.endung_passt)
        # Die Datei selbst bleibt unangetastet.
        self.assertTrue(datei.exists())
        self.assertEqual(datei.name, "getarnt.jpg")

    def test_jpeg_mit_beiden_endungen_gilt_als_passend(self):
        for endung in ("jpg", "jpeg"):
            with self.subTest(endung=endung):
                datei = bild_schreiben(self.arbeit / f"bild.{endung}", "JPEG")
                self.assertTrue(erkennung.ansehen(datei).endung_passt)

    def test_grossgeschriebene_endung_gilt_als_passend(self):
        datei = bild_schreiben(self.arbeit / "URLAUB.JPG", "JPEG")
        self.assertTrue(erkennung.ansehen(datei).endung_passt)

    def test_textdatei_ist_kein_bild(self):
        datei = self.arbeit / "notiz.txt"
        datei.write_text("Das ist kein Bild.", encoding="utf-8")
        self.assertFalse(erkennung.ansehen(datei).ist_bild)

    # -- Fingerabdruck -----------------------------------------------------

    def test_gleicher_inhalt_gleicher_fingerabdruck(self):
        eins = bild_schreiben(self.arbeit / "eins.png", "PNG")
        zwei = self.arbeit / "unterordner" / "zwei.png"
        zwei.parent.mkdir()
        shutil.copy2(eins, zwei)
        self.assertEqual(
            erkennung.ansehen(eins).fingerabdruck,
            erkennung.ansehen(zwei).fingerabdruck,
            "Eine Kopie an anderem Ort muss denselben Abdruck haben",
        )

    def test_anderer_inhalt_anderer_fingerabdruck(self):
        eins = bild_schreiben(self.arbeit / "eins.png", "PNG", (64, 48))
        zwei = bild_schreiben(self.arbeit / "zwei.png", "PNG", (65, 48))
        self.assertNotEqual(
            erkennung.ansehen(eins).fingerabdruck,
            erkennung.ansehen(zwei).fingerabdruck,
        )

    def test_umbenennen_aendert_den_fingerabdruck_nicht(self):
        datei = bild_schreiben(self.arbeit / "DSC_0001.jpg", "JPEG")
        vorher = erkennung.ansehen(datei).fingerabdruck
        neu = datei.with_name("Urlaub Italien 2019.jpg")
        datei.rename(neu)
        self.assertEqual(erkennung.ansehen(neu).fingerabdruck, vorher)

    def test_fingerabdruck_liest_hoechstens_ein_megabyte(self):
        """Sonst dauert ein Archiv mit 50-MB-Rohdateien Stunden."""
        gross = self.arbeit / "gross.bin"
        gross.write_bytes(b"A" * (erkennung.FINGERABDRUCK_BYTES + 5000))
        groesse, _ = erkennung.fingerabdruck(gross)
        self.assertEqual(groesse, erkennung.FINGERABDRUCK_BYTES + 5000)

    def test_zwei_dateien_mit_gleichem_anfang_aber_anderer_groesse(self):
        """Die Größe hängt am Abdruck – gleicher Anfang reicht nicht."""
        a = self.arbeit / "a.bin"
        b = self.arbeit / "b.bin"
        a.write_bytes(b"X" * 2000)
        b.write_bytes(b"X" * 3000)
        self.assertNotEqual(erkennung.fingerabdruck(a), erkennung.fingerabdruck(b))

    # -- Durchlauf ---------------------------------------------------------

    def test_durchsuchen_findet_bilder_in_unterordnern(self):
        bild_schreiben(self.arbeit / "oben.jpg", "JPEG")
        bild_schreiben(self.arbeit / "a" / "mitte.png", "PNG")
        bild_schreiben(self.arbeit / "a" / "b" / "tief.gif", "GIF")
        (self.arbeit / "notiz.txt").write_text("kein Bild", encoding="utf-8")
        gefunden = [b for b, f in erkennung.durchsuchen(self.arbeit) if f is None]
        self.assertEqual(len(gefunden), 3)

    def test_durchsuchen_ohne_unterordner(self):
        bild_schreiben(self.arbeit / "oben.jpg", "JPEG")
        bild_schreiben(self.arbeit / "a" / "tief.png", "PNG")
        gefunden = [
            b for b, f in erkennung.durchsuchen(self.arbeit, mit_unterordnern=False)
        ]
        self.assertEqual(len(gefunden), 1)

    def test_durchsuchen_ueberspringt_winzige_dateien(self):
        bild_schreiben(self.arbeit / "echt.jpg", "JPEG")
        (self.arbeit / "leer.jpg").write_bytes(b"")
        gefunden = list(erkennung.durchsuchen(self.arbeit))
        self.assertEqual(len(gefunden), 1)

    def test_rohformate_und_direktformate_ueberschneiden_sich_nicht(self):
        self.assertEqual(erkennung.ROHFORMATE & erkennung.DIREKTFORMATE, frozenset())

    def test_alle_rohformate_gelten_als_bild(self):
        self.assertTrue(erkennung.ROHFORMATE <= erkennung.BILDFORMATE)


if __name__ == "__main__":
    unittest.main()
