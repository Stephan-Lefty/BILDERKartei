"""Die Palette – Kontraste werden gerechnet, nicht angesehen.

Dass `GRAU_MITTE` auf hellem Grund nur 2,48 erreicht, sieht man einem
Farbwert nicht an. In MailBurg ist das erst aufgefallen, als ein Test es
nachgerechnet hat – deshalb steht dieser Test in jedem Programm, das die
Palette benutzt.
"""

from __future__ import annotations

import unittest

from bilderkartei import farben

#: WCAG 2.1: 4,5 für Fließtext, 3,0 für große Schrift.
FLIESSTEXT = 4.5
GROSSE_SCHRIFT = 3.0


class FarbwerteTest(unittest.TestCase):
    def test_alle_farben_sind_sechsstellige_hexwerte(self):
        for name in dir(farben):
            if name.startswith("_") or not name.isupper():
                continue
            wert = getattr(farben, name)
            if not isinstance(wert, str):
                continue
            with self.subTest(farbe=name):
                self.assertRegex(wert, r"^#[0-9a-f]{6}$")

    def test_rgb_wandelt_kurz_und_lang(self):
        self.assertEqual(farben.rgb("#1668e3"), (22, 104, 227))
        self.assertEqual(farben.rgb("#fff"), (255, 255, 255))

    def test_rgb_lehnt_unsinn_ab(self):
        for unsinn in ("blau", "#12345", "", "#gggggg"):
            with self.subTest(wert=unsinn), self.assertRaises(ValueError):
                farben.rgb(unsinn)


class KontrastTest(unittest.TestCase):
    def test_gleiche_farbe_ergibt_eins(self):
        self.assertAlmostEqual(farben.kontrast(farben.BLAU, farben.BLAU), 1.0, places=6)

    def test_schwarz_auf_weiss_ergibt_einundzwanzig(self):
        self.assertAlmostEqual(farben.kontrast("#000000", "#ffffff"), 21.0, places=1)

    def test_reihenfolge_ist_gleichgueltig(self):
        self.assertAlmostEqual(
            farben.kontrast(farben.GRAU, farben.WEISS),
            farben.kontrast(farben.WEISS, farben.GRAU),
        )

    def test_fliesstext_auf_hellem_grund(self):
        for farbe in (farben.GRAU, farben.GRAU_DUNKEL, farben.GRAU_LEISE):
            with self.subTest(farbe=farbe):
                self.assertGreaterEqual(
                    farben.kontrast(farbe, farben.GRAU_PAPIER), FLIESSTEXT
                )

    def test_fliesstext_auf_dunklem_grund(self):
        for farbe in (farben.GRAU_HELL, farben.WEISS):
            with self.subTest(farbe=farbe):
                self.assertGreaterEqual(
                    farben.kontrast(farbe, farben.GRAU_NACHT), FLIESSTEXT
                )

    def test_zurueckgenommener_text_je_grund(self):
        # Der Befund aus MailBurg: GRAU_MITTE taugt nur auf dunklem Grund.
        self.assertGreaterEqual(
            farben.kontrast(farben.GRAU_MITTE, farben.GRAU_NACHT), GROSSE_SCHRIFT
        )
        self.assertLess(
            farben.kontrast(farben.GRAU_MITTE, farben.GRAU_PAPIER), GROSSE_SCHRIFT
        )
        # Und GRAU_LEISE ist die Antwort darauf.
        self.assertGreaterEqual(
            farben.kontrast(farben.GRAU_LEISE, farben.GRAU_PAPIER), FLIESSTEXT
        )

    def test_weiss_auf_der_leitfarbe(self):
        # Beschriftung auf blauen Knöpfen.
        self.assertGreaterEqual(farben.kontrast(farben.WEISS, farben.BLAU), FLIESSTEXT)

    def test_signalfarben_sind_lesbar(self):
        for farbe, grund in (
            (farben.ROT, farben.GRAU_PAPIER),
            (farben.GRUEN, farben.GRAU_PAPIER),
            (farben.ROT_HELL, farben.GRAU_NACHT),
            (farben.GRUEN_HELL, farben.GRAU_NACHT),
        ):
            with self.subTest(farbe=farbe, grund=grund):
                self.assertGreaterEqual(farben.kontrast(farbe, grund), GROSSE_SCHRIFT)

    def test_verweisfarbe_je_grund(self):
        self.assertGreaterEqual(farben.kontrast(farben.BLAU, farben.GRAU_PAPIER), FLIESSTEXT)
        self.assertGreaterEqual(
            farben.kontrast(farben.BLAU_LEUCHT, farben.GRAU_NACHT), FLIESSTEXT
        )


class IconverlaufTest(unittest.TestCase):
    def test_verlauf_geht_von_hell_nach_tief(self):
        oben, unten = farben.ICON_VERLAUF
        self.assertEqual((oben, unten), (farben.BLAU_HELL, farben.BLAU_TIEF))
        # Oben muss heller sein als unten, sonst stimmt die Richtung nicht.
        self.assertGreater(farben._helligkeit(oben), farben._helligkeit(unten))

    def test_weisse_formen_heben_sich_auf_dem_ganzen_verlauf_ab(self):
        for farbe in farben.ICON_VERLAUF:
            with self.subTest(farbe=farbe):
                self.assertGreaterEqual(
                    farben.kontrast(farben.WEISS, farbe), GROSSE_SCHRIFT
                )


if __name__ == "__main__":
    unittest.main()
