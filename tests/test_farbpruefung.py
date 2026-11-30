"""Farbig oder schwarzweiß – die Messung und ihre Grenze.

Die Zahlen in diesen Tests sind an Stephans Archiv abgelesen, nicht
gewählt: 600 gemessene Bilder und der Ordner »Schwarzweiss«.
"""

from __future__ import annotations

import io
import unittest

from PIL import Image

from bilderkartei import farbpruefung as fp


def _jpeg(bild: Image.Image, guete: int = 88) -> bytes:
    puffer = io.BytesIO()
    bild.save(puffer, "JPEG", quality=guete)
    return puffer.getvalue()


def _verlauf(farbe: str = "grau") -> Image.Image:
    """Ein Bild mit Struktur – eine einfarbige Fläche wäre zu leicht."""
    bild = Image.new("RGB", (240, 160))
    for x in range(240):
        for y in range(160):
            h = (x + y) % 256
            bild.putpixel((x, y), (h, h, h) if farbe == "grau" else (h, 60, 220 - h))
    return bild


class MessungTest(unittest.TestCase):
    def test_graustufen_messen_sich_zu_null(self):
        self.assertEqual(fp.saettigung(_jpeg(_verlauf("grau"))), 0.0)

    def test_buntes_bild_liegt_weit_darueber(self):
        self.assertGreater(fp.saettigung(_jpeg(_verlauf("bunt"))), 50)

    def test_grenze_liegt_in_der_luecke(self):
        """Belegt: Graustufen 0,00, unbuntestes Farbbild 6,62.

        Die Grenze muss zwischen beiden liegen und zu beiden Abstand
        halten – sonst entscheidet sie Zufall statt Messung.
        """
        self.assertGreater(fp.GRENZE_SAETTIGUNG, 0.0)
        self.assertLess(fp.GRENZE_SAETTIGUNG, 6.62)


class EntscheidungTest(unittest.TestCase):
    def test_graustufen_sind_schwarzweiss(self):
        self.assertTrue(fp.ist_schwarzweiss(_jpeg(_verlauf("grau"))))

    def test_buntes_ist_es_nicht(self):
        self.assertFalse(fp.ist_schwarzweiss(_jpeg(_verlauf("bunt"))))

    def test_unlesbares_ergibt_none_und_nicht_falsch(self):
        """»Nicht schwarzweiß« wäre eine Auskunft, und eine falsche."""
        self.assertIsNone(fp.ist_schwarzweiss(b"das ist kein Bild"))

    def test_unlesbares_bekommt_kein_schlagwort(self):
        self.assertEqual(fp.farb_tags(b"das ist kein Bild"), [])

    def test_beide_faelle_bekommen_ein_schlagwort(self):
        """Ohne »farbig« müsste man beim Suchen alles andere abwählen."""
        self.assertEqual(
            fp.farb_tags(_jpeg(_verlauf("grau"))),
            [("schwarzweiß", "black and white")],
        )
        self.assertEqual(fp.farb_tags(_jpeg(_verlauf("bunt"))), [("farbig", "colour")])

    def test_sepia_gilt_nicht_als_schwarzweiss(self):
        """Die Lehre aus den Schneefotos.

        Getonte Bilder sind von monochromen Farbaufnahmen nicht zu
        trennen: Stephans getonte Schwarzweißbilder liegen bei einer
        Farbton-Streuung von 5,9 bis 8,1, seine Schneefotos bei 4,7
        bis 8,0. Die Sättigungen überlappen ebenso – 14,55 gegen
        14,66. Deshalb wird nur echtes Graustufen erkannt, und dieser
        Test hält die Entscheidung fest.
        """
        from PIL import ImageOps

        sepia = ImageOps.colorize(_verlauf("grau").convert("L"), "#2b1d10", "#f3e4c8")
        self.assertFalse(fp.ist_schwarzweiss(_jpeg(sepia)))


class VorschauTest(unittest.TestCase):
    """Die Vorschau misst mit, ohne ein zweites Mal zu dekodieren."""

    def test_vorschau_traegt_das_ergebnis(self):
        import tempfile
        from pathlib import Path

        from bilderkartei import vorschau

        with tempfile.TemporaryDirectory() as ordner:
            grau = Path(ordner) / "grau.jpg"
            grau.write_bytes(_jpeg(_verlauf("grau")))
            bunt = Path(ordner) / "bunt.jpg"
            bunt.write_bytes(_jpeg(_verlauf("bunt")))
            self.assertTrue(vorschau.erzeugen(grau, False, "JPEG").ist_unbunt)
            self.assertFalse(vorschau.erzeugen(bunt, False, "JPEG").ist_unbunt)

    def test_graustufenbild_im_modus_L(self):
        """Dann steht die Antwort ohne Rechnung fest."""
        import tempfile
        from pathlib import Path

        from bilderkartei import vorschau

        with tempfile.TemporaryDirectory() as ordner:
            datei = Path(ordner) / "l.jpg"
            puffer = io.BytesIO()
            _verlauf("grau").convert("L").save(puffer, "JPEG")
            datei.write_bytes(puffer.getvalue())
            self.assertTrue(vorschau.erzeugen(datei, False, "JPEG").ist_unbunt)


if __name__ == "__main__":
    unittest.main()
