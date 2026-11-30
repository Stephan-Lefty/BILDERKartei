"""Die Kacheln der Übersicht.

Stephans Frage vom 30.11.2026: ob das Programm »die Formate der Bilder
erkennen und die Bilder in der Übersicht richtig darstellen« kann.
Konnte es nicht: Hochformate ragten hoch, Querformate blieben flach,
und die Dateinamen standen in einer Zeile auf drei verschiedenen
Höhen.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

try:
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication

    from bilderkartei.ui.vorschaubilder import KANTE, auf_quadrat

    QT_DA = True
except ImportError:  # pragma: no cover
    QT_DA = False


@unittest.skipUnless(QT_DA, "PySide6 fehlt")
class AufQuadratTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.anwendung = QApplication.instance() or QApplication([])

    def _bild(self, breite: int, hoehe: int) -> QImage:
        bild = QImage(breite, hoehe, QImage.Format_RGB32)
        bild.fill(QColor("red"))
        return bild

    def test_querformat_wird_quadratisch(self):
        q = auf_quadrat(self._bild(300, 200))
        self.assertEqual((q.width(), q.height()), (KANTE * 2, KANTE * 2))

    def test_hochformat_wird_quadratisch(self):
        q = auf_quadrat(self._bild(200, 300))
        self.assertEqual((q.width(), q.height()), (KANTE * 2, KANTE * 2))

    def test_seitenverhaeltnis_bleibt(self):
        """Verzerren wäre schlimmer als Luft an den Seiten."""
        q = auf_quadrat(self._bild(400, 200))
        # Das Bild füllt die Breite, oben und unten bleibt je ein
        # Viertel durchsichtig.
        mitte = q.pixelColor(q.width() // 2, q.height() // 2)
        oben = q.pixelColor(q.width() // 2, 2)
        self.assertEqual(mitte.red(), 255, "in der Mitte liegt das Bild")
        self.assertEqual(oben.alpha(), 0, "oben bleibt es durchsichtig")

    def test_luft_ist_durchsichtig_nicht_weiss(self):
        """Weiß leuchtet bei einem dunklen Erscheinungsbild."""
        q = auf_quadrat(self._bild(200, 300))
        self.assertEqual(q.pixelColor(2, q.height() // 2).alpha(), 0)

    def test_quadratisches_bild_bleibt_unberuehrt(self):
        q = auf_quadrat(self._bild(KANTE * 2, KANTE * 2))
        self.assertEqual((q.width(), q.height()), (KANTE * 2, KANTE * 2))

    def test_grosses_bild_wird_verkleinert(self):
        q = auf_quadrat(self._bild(4000, 3000))
        self.assertEqual(max(q.width(), q.height()), KANTE * 2)

    def test_leeres_bild_stuerzt_nicht_ab(self):
        self.assertTrue(auf_quadrat(QImage()).isNull())


@unittest.skipUnless(QT_DA, "PySide6 fehlt")
class RasterTest(unittest.TestCase):
    """Die Zellen der Übersicht sind alle gleich groß."""

    @classmethod
    def setUpClass(cls):
        cls.anwendung = QApplication.instance() or QApplication([])

    def test_das_raster_hat_eine_feste_zellengroesse(self):
        """setUniformItemSizes allein genügt nicht – das ist für Qt
        ein Optimierungsversprechen, keine Vorgabe."""
        import tempfile

        from bilderkartei.ui.hauptfenster import Hauptfenster

        with tempfile.TemporaryDirectory() as ordner:
            fenster = Hauptfenster(kartei_datei=Path(ordner) / "k.sqlite")
            try:
                raster = fenster.bilderliste.gridSize()
                self.assertGreater(raster.width(), KANTE)
                self.assertGreater(
                    raster.height(), KANTE, "Platz für Bild und Beschriftung"
                )
                self.assertTrue(fenster.bilderliste.wordWrap())
            finally:
                fenster.kartei.schliessen()
                fenster.deleteLater()


if __name__ == "__main__":
    unittest.main()
