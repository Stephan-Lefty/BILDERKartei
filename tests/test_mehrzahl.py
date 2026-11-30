"""Einzahl und Mehrzahl finden – und nicht zu viel behaupten.

Stephans Vorgabe vom 30.11.2026: »Einzahl und Mehrzahl von
Schlagworten immer zusammenfügen und die Einzahl angeben!«
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import mehrzahl  # noqa: E402


class FormenTest(unittest.TestCase):
    def test_endung_n(self):
        self.assertIn("blumen", mehrzahl.mehrzahlformen("blume"))

    def test_endung_e(self):
        self.assertIn("berge", mehrzahl.mehrzahlformen("berg"))

    def test_umlaut_mit_er(self):
        self.assertIn("blätter", mehrzahl.mehrzahlformen("blatt"))

    def test_umlaut_mit_e(self):
        self.assertIn("äste", mehrzahl.mehrzahlformen("ast"))

    def test_mehrteiliges_wird_hinten_gebeugt(self):
        """Im Deutschen trägt das letzte Wort die Endung."""
        formen = mehrzahl.mehrzahlformen("alte eiche")
        self.assertIn("alte eichen", formen)

    def test_das_wort_selbst_ist_keine_mehrzahl(self):
        self.assertNotIn("blume", mehrzahl.mehrzahlformen("blume"))

    def test_zu_kurzes_wort_ergibt_nichts(self):
        """Bei »ei« fände die Regel »eis« – ein eigenes Wort."""
        self.assertEqual(mehrzahl.mehrzahlformen("ei"), set())


class PaareTest(unittest.TestCase):
    def test_echtes_paar_wird_gefunden(self):
        paare = mehrzahl.paare_finden({"berg": 605, "berge": 271})
        self.assertEqual(paare, [("berg", "berge")])

    def test_haeufige_paare_zuerst(self):
        """Was oft vorkommt, lohnt die Prüfung mehr."""
        paare = mehrzahl.paare_finden(
            {"berg": 605, "berge": 271, "fahne": 10, "fahnen": 1}
        )
        self.assertEqual(paare[0], ("berg", "berge"))

    def test_unverwandte_woerter_bilden_kein_paar(self):
        self.assertEqual(mehrzahl.paare_finden({"berg": 1, "wiese": 1}), [])

    def test_die_bekannten_fehlpaare_werden_trotzdem_vorgeschlagen(self):
        """Das ist Absicht, kein Mangel.

        »blut«/»blüte« ist für eine Regel von »ast«/»äste« nicht zu
        unterscheiden. Die Regeln finden Kandidaten, das Urteil fällt
        anderswo – lieber ein Vorschlag zu viel als ein übersehenes
        Paar.
        """
        paare = mehrzahl.paare_finden({"blut": 2, "blüte": 98})
        self.assertEqual(paare, [("blut", "blüte")])


class AuftragTest(unittest.TestCase):
    def test_der_auftrag_nennt_beide_woerter(self):
        text = mehrzahl.pruefauftrag([("berg", "berge")])
        self.assertIn("berg", text)
        self.assertIn("berge", text)

    def test_die_warnung_steht_im_systemtext(self):
        """Drei echte Fehlpaare wirken mehr als »sei vorsichtig«."""
        for wort in ("blut", "buche", "eisen"):
            self.assertIn(wort, mehrzahl.PRUEF_SYSTEM)

    def test_im_zweifel_nein(self):
        self.assertIn("Im Zweifel »nein«", mehrzahl.PRUEF_SYSTEM)


if __name__ == "__main__":
    unittest.main()


class UmlautvariantenTest(unittest.TestCase):
    """»gebaeude« und »gebäude« sind dasselbe Wort.

    Hier ist kein Urteil nötig – anders als bei Einzahl und Mehrzahl.
    """

    def test_ae_wird_gefunden(self):
        paare = mehrzahl.umlautvarianten({"gebäude": 291, "gebaeude": 1})
        self.assertEqual(paare, [("gebäude", "gebaeude")])

    def test_die_umlautform_wird_behalten(self):
        """Auch wenn sie seltener wäre – sie ist die richtige."""
        behalten, aufgeben = mehrzahl.umlautvarianten({"brücke": 1, "bruecke": 99})[0]
        self.assertEqual(behalten, "brücke")
        self.assertEqual(aufgeben, "bruecke")

    def test_ss_und_sz(self):
        self.assertEqual(
            mehrzahl.umlautvarianten({"strasse": 1, "straße": 5}),
            [("straße", "strasse")],
        )

    def test_mehrteiliges(self):
        paare = mehrzahl.umlautvarianten(
            {"verlassenes gebäude": 3, "verlassenes gebaeude": 1}
        )
        self.assertEqual(paare, [("verlassenes gebäude", "verlassenes gebaeude")])

    def test_ohne_gegenstueck_kein_paar(self):
        self.assertEqual(mehrzahl.umlautvarianten({"gebäude": 291}), [])

    def test_woerter_ohne_umlaut_bleiben_unberuehrt(self):
        self.assertEqual(mehrzahl.umlautvarianten({"wald": 1, "forst": 1}), [])
