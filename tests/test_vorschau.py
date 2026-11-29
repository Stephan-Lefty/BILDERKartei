"""Vorschaubilder für die Bilderkennung.

Zwei Zusagen stehen hier im Mittelpunkt: Es entsteht **keine Kopie auf der
Platte**, und die Ausrichtung stimmt. Letzteres ist kein Schönheitsfehler –
eine Kamera speichert Hochformate liegend und notiert die Drehung im EXIF.
Ohne Berücksichtigung beschreibt die Bilderkennung jedes Hochformat als
liegendes Bild.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from bilderkartei import vorschau

from hilfen import bild_schreiben


class VorschauTest(unittest.TestCase):
    def setUp(self) -> None:
        self.arbeit = Path(tempfile.mkdtemp(prefix="bk-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.arbeit, ignore_errors=True)

    def test_aus_jpeg_wird_jpeg(self):
        datei = bild_schreiben(self.arbeit / "bild.jpg", "JPEG")
        v = vorschau.erzeugen(datei, ist_roh=False)
        self.assertEqual(v.medientyp, "image/jpeg")
        self.assertEqual(v.herkunft, "direkt")
        self.assertTrue(v.daten.startswith(b"\xff\xd8\xff"))

    def test_aus_png_wird_jpeg(self):
        datei = bild_schreiben(self.arbeit / "bild.png", "PNG")
        v = vorschau.erzeugen(datei, ist_roh=False)
        self.assertTrue(v.daten.startswith(b"\xff\xd8\xff"))

    def test_durchsichtiges_png_wird_nicht_zum_absturz(self):
        """RGBA kann JPEG nicht – das muss vorher umgewandelt werden."""
        datei = self.arbeit / "durchsichtig.png"
        Image.new("RGBA", (40, 30), (22, 104, 227, 128)).save(datei)
        v = vorschau.erzeugen(datei, ist_roh=False)
        self.assertTrue(v.daten.startswith(b"\xff\xd8\xff"))

    def test_graustufenbild_geht_durch(self):
        datei = self.arbeit / "grau.png"
        Image.new("L", (40, 30), 128).save(datei)
        self.assertTrue(vorschau.erzeugen(datei, ist_roh=False).daten)

    def test_grosses_bild_wird_verkleinert(self):
        datei = bild_schreiben(self.arbeit / "gross.jpg", "JPEG", (4000, 3000))
        v = vorschau.erzeugen(datei, ist_roh=False)
        self.assertLessEqual(max(v.breite, v.hoehe), vorschau.ZIELKANTE)
        self.assertEqual(round(v.breite / v.hoehe, 2), round(4000 / 3000, 2))

    def test_kleines_bild_wird_nicht_aufgeblasen(self):
        datei = bild_schreiben(self.arbeit / "klein.jpg", "JPEG", (80, 60))
        v = vorschau.erzeugen(datei, ist_roh=False)
        self.assertEqual((v.breite, v.hoehe), (80, 60))

    def test_zielkante_laesst_sich_senken(self):
        datei = bild_schreiben(self.arbeit / "gross.jpg", "JPEG", (2000, 2000))
        v = vorschau.erzeugen(datei, ist_roh=False, kante=256)
        self.assertLessEqual(max(v.breite, v.hoehe), 256)

    def test_zielkante_ueber_der_obergrenze_wird_gedeckelt(self):
        datei = bild_schreiben(self.arbeit / "riesig.jpg", "JPEG", (6000, 6000))
        v = vorschau.erzeugen(datei, ist_roh=False, kante=9999)
        self.assertLessEqual(max(v.breite, v.hoehe), vorschau.HOECHSTE_KANTE)

    def test_fuer_die_anzeige_gilt_die_api_grenze_nicht(self):
        """HOECHSTE_KANTE sagt, was die Bilderkennung annimmt.

        Auf dem Bildschirm hat diese Grenze nichts zu suchen. Die
        Großansicht forderte 2400 Punkte an und bekam 1568 – gefunden
        beim Ausprobieren an einem echten Bild, nicht im Test.
        """
        gross = vorschau.HOECHSTE_KANTE + 800
        datei = bild_schreiben(self.arbeit / "riesig.jpg", "JPEG", (gross, gross))

        fuer_api = vorschau.erzeugen(datei, ist_roh=False, kante=gross)
        self.assertLessEqual(max(fuer_api.breite, fuer_api.hoehe), vorschau.HOECHSTE_KANTE)

        fuer_auge = vorschau.erzeugen(
            datei, ist_roh=False, kante=gross, fuer_anzeige=True
        )
        self.assertEqual(max(fuer_auge.breite, fuer_auge.hoehe), gross)

    def test_hochformat_bleibt_hochformat(self):
        """Die EXIF-Drehung muss angewandt werden, nicht ignoriert."""
        datei = self.arbeit / "gedreht.jpg"
        # Liegend gespeichert, mit »um 90 Grad drehen« im EXIF (Marke 6).
        bild = Image.new("RGB", (400, 200), (22, 104, 227))
        exif = bild.getexif()
        exif[274] = 6  # Orientation
        bild.save(datei, "JPEG", exif=exif)

        v = vorschau.erzeugen(datei, ist_roh=False)
        self.assertGreater(
            v.hoehe, v.breite, "Nach der Drehung muss es ein Hochformat sein"
        )

    def test_es_entsteht_keine_datei_auf_der_platte(self):
        """Die Kernzusage des Programms: nichts wird angelegt."""
        datei = bild_schreiben(self.arbeit / "bild.jpg", "JPEG")
        vorher = {p for p in self.arbeit.rglob("*")}
        vorschau.erzeugen(datei, ist_roh=False)
        self.assertEqual({p for p in self.arbeit.rglob("*")}, vorher)

    def test_das_original_bleibt_unveraendert(self):
        datei = bild_schreiben(self.arbeit / "bild.jpg", "JPEG")
        vorher = datei.read_bytes()
        vorschau.erzeugen(datei, ist_roh=False)
        self.assertEqual(datei.read_bytes(), vorher)

    def test_fehlende_datei_wirft_statt_leer_zurueckzugeben(self):
        with self.assertRaises(vorschau.KeineVorschau):
            vorschau.erzeugen(self.arbeit / "gibtsnicht.jpg", ist_roh=False)

    def test_unlesbare_datei_wirft_mit_begruendung(self):
        datei = self.arbeit / "kaputt.jpg"
        datei.write_bytes(b"\xff\xd8\xff" + b"Unsinn" * 100)
        with self.assertRaises(vorschau.KeineVorschau) as fall:
            vorschau.erzeugen(datei, ist_roh=False, typ="JPEG")
        self.assertIn("JPEG", str(fall.exception))

    def test_tokenschaetzung_waechst_mit_der_flaeche(self):
        klein = vorschau.Vorschau(b"", 512, 512, "direkt")
        gross = vorschau.Vorschau(b"", 1024, 1024, "direkt")
        self.assertAlmostEqual(
            vorschau.geschaetzte_token(gross) / vorschau.geschaetzte_token(klein),
            4.0,
            places=1,
        )

    def test_verkleinern_senkt_die_token_im_quadrat(self):
        """Der wirksamste Hebel auf die Kosten eines Durchlaufs.

        Geprüft wird das Verhältnis zur Kantenlänge, nicht eine feste
        Zahl: Die Obergrenze hängt am gewählten Modell (1568 bei Haiku,
        2576 ab Opus 4.7) und hat sich schon einmal geändert – ein Test
        mit einer eingetragenen Schwelle wurde dabei rot, ohne dass
        etwas kaputt war.
        """
        datei = bild_schreiben(self.arbeit / "gross.jpg", "JPEG", (3000, 2000))
        voll = vorschau.erzeugen(datei, ist_roh=False, kante=vorschau.HOECHSTE_KANTE)
        sparsam = vorschau.erzeugen(datei, ist_roh=False, kante=512)

        gemessen = vorschau.geschaetzte_token(voll) / vorschau.geschaetzte_token(sparsam)
        erwartet = (voll.breite / sparsam.breite) ** 2
        self.assertAlmostEqual(gemessen, erwartet, delta=0.1)
        self.assertGreater(gemessen, 2.0, "Verkleinern muss sich deutlich lohnen")


if __name__ == "__main__":
    unittest.main()
