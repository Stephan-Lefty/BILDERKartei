"""Der Stapelweg von Ende zu Ende – Einreichen, Nachlegen, Abholen.

Geprüft wird gegen einen nachgestellten Dienst, aber mit **echter
Kartei auf der Platte** und den echten Arbeitsfäden. Die Stapelgrenze
wird dafür künstlich gesenkt: Dieselbe Logik, ohne tausende Bilder
anlegen zu müssen.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from bilderkartei import verschlagwortung as vw
from bilderkartei.datenbank import Kartei
from bilderkartei.erkennung import Befund
from bilderkartei.ui.arbeit import StapelAbholen, StapelEinreichen

from test_verschlagwortung import _gelungen, _Stapel, _StapelDienst, _Zahlen
from hilfen import bild_schreiben


class _Mehrfach(_StapelDienst):
    """Vergibt bei jedem Einreichen eine neue Kennung."""

    def __init__(self, fertig_ab: int = 0) -> None:
        super().__init__()
        self.n = 0
        self.inhalte: dict[str, list[int]] = {}
        #: Stapel mit kleinerer Nummer als dieser gelten als noch laufend.
        self.fertig_ab = fertig_ab

    def create(self, requests):  # noqa: D102
        self.n += 1
        kennung = f"msgbatch_{self.n}"
        self.inhalte[kennung] = [
            vw.bild_id_aus_kennung(r["custom_id"]) for r in requests
        ]
        self.eingereicht.append(requests)
        return _Stapel(id=kennung)

    def retrieve(self, kennung):  # noqa: D102
        nummer = int(kennung.rsplit("_", 1)[1])
        fertig = nummer >= self.fertig_ab
        anzahl = len(self.inhalte[kennung])
        return _Stapel(
            id=kennung,
            processing_status="ended" if fertig else "in_progress",
            request_counts=_Zahlen(
                succeeded=anzahl if fertig else 0,
                processing=0 if fertig else anzahl,
            ),
        )

    def results(self, kennung):  # noqa: D102
        # Absichtlich rückwärts: Die Zuordnung darf nicht an der
        # Reihenfolge hängen.
        return iter([_gelungen(i) for i in reversed(self.inhalte[kennung])])


class StapellaufTest(unittest.TestCase):
    def setUp(self) -> None:
        self.arbeit = Path(tempfile.mkdtemp(prefix="bk-test-"))
        self.kartei_datei = self.arbeit / "kartei.sqlite"
        self.vorher = vw.STAPEL_GROESSE
        vw.STAPEL_GROESSE = 2
        self.ids = []
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            for i in range(5):
                datei = bild_schreiben(self.arbeit / f"bild{i}.png", "PNG", (40 + i, 30))
                befund = Befund(
                    pfad=datei,
                    groesse=datei.stat().st_size,
                    kopf_hash=f"hash{i}",
                    typ="PNG",
                    typ_endung="PNG",
                    endung_passt=True,
                    ist_roh=False,
                )
                self.ids.append(kartei.fundort_merken(befund)[0])

    def tearDown(self) -> None:
        vw.STAPEL_GROESSE = self.vorher
        shutil.rmtree(self.arbeit, ignore_errors=True)

    def _einreichen(self, dienst):
        lauf = StapelEinreichen(self.kartei_datei, vw.Stapelwerk(client=dienst))
        lauf.run()
        return lauf

    def test_fuenf_bilder_werden_zu_drei_stapeln(self):
        self._einreichen(_Mehrfach())
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            offen = kartei.offene_stapel()
            self.assertEqual(len(offen), 3)
            self.assertEqual([z["anzahl"] for z in offen], [2, 2, 1])

    def test_nach_dem_einreichen_ist_kein_bild_mehr_offen(self):
        """Sonst wird beim nächsten Lauf doppelt bezahlt."""
        self._einreichen(_Mehrfach())
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            self.assertEqual(kartei.offene_bilder(), [])

    def test_alle_stapel_werden_abgeholt(self):
        dienst = _Mehrfach()
        self._einreichen(dienst)
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            kennungen = [z["id"] for z in kartei.offene_stapel()]
        StapelAbholen(self.kartei_datei, vw.Stapelwerk(client=dienst), kennungen).run()
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            self.assertEqual(kartei.zahlen().verschlagwortet, 5)
            self.assertEqual(kartei.offene_stapel(), [])

    def test_ein_noch_laufender_stapel_bleibt_offen(self):
        """Der häufige Fall: Zwei sind durch, der dritte rechnet noch."""
        dienst = _Mehrfach(fertig_ab=3)  # nur msgbatch_3 ist fertig
        self._einreichen(dienst)
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            kennungen = [z["id"] for z in kartei.offene_stapel()]
        StapelAbholen(self.kartei_datei, vw.Stapelwerk(client=dienst), kennungen).run()
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            # Ein Stapel mit einem Bild war fertig.
            self.assertEqual(kartei.zahlen().verschlagwortet, 1)
            uebrig = [z["id"] for z in kartei.offene_stapel()]
            self.assertEqual(uebrig, ["msgbatch_1", "msgbatch_2"])
            # Deren Bilder bleiben gesperrt, nicht erneut einreichbar.
            self.assertEqual(kartei.offene_bilder(), [])

    def test_zweimal_abholen_schreibt_nichts_doppelt(self):
        dienst = _Mehrfach()
        self._einreichen(dienst)
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            kennungen = [z["id"] for z in kartei.offene_stapel()]
        StapelAbholen(self.kartei_datei, vw.Stapelwerk(client=dienst), kennungen).run()
        StapelAbholen(self.kartei_datei, vw.Stapelwerk(client=dienst), kennungen).run()
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            self.assertEqual(kartei.zahlen().verschlagwortet, 5)
            # Drei vom Modell und »farbig« aus der Messung beim
            # Einreichen. Dass es vier sind und nicht drei, ist die
            # Behebung: Vorher löschte das Abholen alle Schlagwörter
            # des Bildes und holte nur die Zeit-Schlagwörter zurück –
            # beim Lauf am 30.11.2026 verschwanden so 3671
            # Farbschlagwörter.
            self.assertEqual(len(kartei.tags_von(self.ids[0])), 4)

    def test_ergebnisse_landen_beim_richtigen_bild(self):
        """Der Dienst antwortet rückwärts – die Zuordnung muss halten."""
        dienst = _Mehrfach()
        self._einreichen(dienst)
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            kennungen = [z["id"] for z in kartei.offene_stapel()]
        StapelAbholen(self.kartei_datei, vw.Stapelwerk(client=dienst), kennungen).run()
        with Kartei.oeffnen(self.kartei_datei) as kartei:
            for bild_id in self.ids:
                self.assertEqual(len(kartei.tags_von(bild_id)), 4, f"Bild {bild_id}")


if __name__ == "__main__":
    unittest.main()
