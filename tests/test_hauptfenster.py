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
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from bilderkartei.ui.arbeit import Bilanz, Verschlagwortungsbilanz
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
        """Ein Knopf, der »Schlagwörter entfernen« heißt und eines
        entfernt, liest sich wie ein Fehler."""
        self.fenster.bildtags.item(0).setSelected(True)
        self.assertTrue(self.fenster.knopf_tag_minus.isEnabled())
        self.assertEqual(
            self.fenster.knopf_tag_minus.text(), "Schlagwort entfernen"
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


@unittest.skipUnless(QT_DA, "PySide6 fehlt")
class SuchwegeTest(unittest.TestCase):
    """Angeklickt wird genau getroffen, getippt wird ungefähr.

    Stephans Befund vom 30.11.2026: »abblätternd (3)« zeigte beim
    Anklicken 59 Bilder – die Teilstreffersuche nahm »abblätternde
    farbe« und »abblätternder putz« mit. Neben einem Schlagwort steht
    eine Zahl, und die muss halten, was sie verspricht.
    """

    @classmethod
    def setUpClass(cls):
        cls.anwendung = QApplication.instance() or QApplication([])

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        ort = Path(self.ordner.name) / "k.sqlite"
        with datenbank.Kartei.oeffnen(ort) as kartei:
            for nr, woerter in enumerate(
                [["rost"], ["rost", "rostfleck"], ["rostfleck"], ["rostlaube"]], 1
            ):
                bild, _ = kartei.fundort_merken(
                    Befund(Path(f"/a/{nr}.jpg"), nr, f"h{nr}", "JPEG", "JPG",
                           True, False)
                )
                for wort in woerter:
                    kartei.tag_hinzufuegen(bild, wort)
        self.fenster = Hauptfenster(kartei_datei=ort)
        self.fenster.show()
        # Die Seitenleiste wird beim Aufbau verzögert gefüllt; der Test
        # wartet nicht auf die Ereignisschleife, also hier von Hand.
        self.fenster._schlagwoerter_laden()

    def tearDown(self):
        self.fenster.close()
        self.fenster.kartei.schliessen()
        self.fenster.deleteLater()
        self.ordner.cleanup()

    def _anklicken(self, wort: str) -> None:
        liste = self.fenster.schlagwortliste
        for i in range(liste.count()):
            if liste.item(i).data(Qt.UserRole) == wort:
                liste.setCurrentRow(i)
                return
        self.fail(f"»{wort}« steht nicht in der Liste")

    def _zahl_in_der_liste(self, wort: str) -> int:
        for _titel, zeilen in self.fenster.kartei.tags_fuer_leiste():
            for zeile in zeilen:
                if zeile["de"] == wort:
                    return zeile["anzahl"]
        self.fail(f"»{wort}« steht nicht in der Liste")

    def test_angeklickt_trifft_genau_die_genannte_zahl(self):
        self._anklicken("rost")
        self.assertEqual(
            self.fenster.bilderliste.count(), self._zahl_in_der_liste("rost")
        )

    def test_angeklickt_nimmt_keine_laengeren_woerter_mit(self):
        self._anklicken("rost")
        self.assertEqual(self.fenster.bilderliste.count(), 2)

    def test_getippt_trifft_genau_wenn_genau_eingestellt_ist(self):
        """Die Vorgabe. Sie überrascht niemanden."""
        self.assertEqual(self.fenster.suchart.currentData(), "genau")
        self.fenster.suchfeld.setText("rost")
        self.fenster._suchen()
        self.assertEqual(self.fenster.bilderliste.count(), 2)

    def test_aehnlich_findet_die_laengeren_woerter(self):
        """Umgeschaltet sucht es wieder ungefähr – für »nadelwald«
        bei »wald« ist das richtig."""
        self.fenster.suchart.setCurrentIndex(1)
        self.fenster.suchfeld.setText("rost")
        self.fenster._suchen()
        self.assertEqual(self.fenster.bilderliste.count(), 4)

    def test_umschalten_sucht_gleich_neu(self):
        """Sonst steht ein Ergebnis da, das zur Einstellung daneben
        nicht mehr passt."""
        self.fenster.suchfeld.setText("rost")
        self.fenster._suchen()
        self.fenster.suchart.setCurrentIndex(1)
        self.assertEqual(self.fenster.bilderliste.count(), 4)

    def test_klick_trifft_genau_auch_bei_einstellung_aehnlich(self):
        """Neben dem Schlagwort steht eine Zahl, und die gilt."""
        self.fenster.suchart.setCurrentIndex(1)
        self._anklicken("rost")
        self.assertEqual(self.fenster.bilderliste.count(), 2)

    def test_das_angeklickte_steht_im_suchfeld(self):
        self._anklicken("rost")
        self.assertEqual(self.fenster.suchfeld.text(), "rost")

    def test_von_hand_geaendert_loest_die_anklick_bindung(self):
        """Sonst bliebe die Schlagwortauswahl kleben, obwohl der Text
        nicht mehr der angeklickte ist."""
        self._anklicken("rost")
        self.fenster.suchart.setCurrentIndex(1)
        self.fenster.suchfeld.setText("rostf")
        self.fenster._suchen()
        self.assertEqual(self.fenster._gewaehlte_tags, [])
        self.assertEqual(self.fenster.bilderliste.count(), 2)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(QT_DA, "PySide6 fehlt")
class OeffnenMitTest(unittest.TestCase):
    """Was geöffnet wird, entscheidet, womit geöffnet wird.

    Stephans Befund vom 01.12.2026: »Bei den RAW Dateien wird mir
    nicht mehr Darktable sondern auch GIMP angeboten«. Ursache war
    das Zusammenführen von Rohdatei und JPEG: Am Bild steht seitdem
    »JPEG«, weil dessen Vorschau schneller entsteht – daneben liegt
    trotzdem eine ARW. 1275 Bilder waren betroffen.
    """

    @classmethod
    def setUpClass(cls):
        cls.anwendung = QApplication.instance() or QApplication([])

    def setUp(self):
        from bilderkartei import bildbearbeitung

        self.ordner = tempfile.TemporaryDirectory()
        ort = Path(self.ordner.name) / "k.sqlite"
        with datenbank.Kartei.oeffnen(ort):
            pass
        self.fenster = Hauptfenster(kartei_datei=ort)
        self.fenster.wahl = bildbearbeitung.Wahl(
            programm=bildbearbeitung.Programm("GIMP", ["gimp"]),
            fuer_roh=bildbearbeitung.Programm("darktable", ["darktable"]),
        )
        self.fenster.show()

    def tearDown(self):
        self.fenster.close()
        self.fenster.kartei.schliessen()
        self.fenster.deleteLater()
        self.ordner.cleanup()

    def _knopf_fuer(self, dateiname: str, spalte_roh: int = 0) -> str:
        from PySide6.QtWidgets import QListWidgetItem

        from bilderkartei.ui.hauptfenster import IST_ROH, PFAD

        eintrag = QListWidgetItem(dateiname)
        eintrag.setData(PFAD, f"/archiv/{dateiname}")
        eintrag.setData(IST_ROH, spalte_roh)
        self.fenster.bilderliste.clear()
        self.fenster.bilderliste.addItem(eintrag)
        self.fenster.bilderliste.setCurrentRow(0)
        return self.fenster.knopf_oeffnen.text()

    def test_rohdatei_trotz_jpeg_in_der_spalte(self):
        """Der eigentliche Befund."""
        self.assertIn("darktable", self._knopf_fuer("STR00796.ARW", spalte_roh=0))

    def test_jpeg_bekommt_das_hauptprogramm(self):
        self.assertIn("GIMP", self._knopf_fuer("STR00796.jpg", spalte_roh=0))

    def test_dng_gilt_als_rohdatei(self):
        self.assertIn("darktable", self._knopf_fuer("DJI_0233.DNG"))

    def test_grossschreibung_der_endung_ist_egal(self):
        for name in ("a.arw", "b.ARW", "c.Arw"):
            with self.subTest(datei=name):
                self.assertIn("darktable", self._knopf_fuer(name))

    def test_ohne_pfad_gilt_die_spalte(self):
        """Besser die zweitbeste Auskunft als gar keine."""
        from PySide6.QtWidgets import QListWidgetItem

        from bilderkartei.ui.hauptfenster import IST_ROH, PFAD

        eintrag = QListWidgetItem("(nicht auffindbar)")
        eintrag.setData(PFAD, None)
        eintrag.setData(IST_ROH, 1)
        self.fenster.bilderliste.clear()
        self.fenster.bilderliste.addItem(eintrag)
        self.fenster.bilderliste.setCurrentRow(0)
        self.assertIn("darktable", self.fenster.knopf_oeffnen.text())


@unittest.skipUnless(QT_DA, "PySide6 fehlt")
class SchlagwortfilterTest(unittest.TestCase):
    """Die Liste einengen, um Schritt für Schritt einzugrenzen.

    Stephans Vorgabe vom 01.12.2026: »Wenn wir so viele Schlagworte
    haben, dann müsste ich ein Suchfeld für Schlagworte haben und die
    dann dort auswählen, damit Sie oben in die Suche eingefügt werden.
    So werden es dann Step by Step immer weniger Bilder.«
    """

    @classmethod
    def setUpClass(cls):
        cls.anwendung = QApplication.instance() or QApplication([])

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        ort = Path(self.ordner.name) / "k.sqlite"
        with datenbank.Kartei.oeffnen(ort) as kartei:
            for nr, woerter in enumerate(
                [["wald", "schnee"], ["wald"], ["nadelwald"], ["wiese"]], 1
            ):
                bild, _ = kartei.fundort_merken(
                    Befund(Path(f"/a/{nr}.jpg"), nr, f"h{nr}", "JPEG", "JPG",
                           True, False)
                )
                for wort in woerter:
                    kartei.tag_hinzufuegen(bild, wort)
        self.fenster = Hauptfenster(kartei_datei=ort)
        self.fenster.show()
        self.fenster._schlagwoerter_laden()

    def tearDown(self):
        self.fenster.close()
        self.fenster.kartei.schliessen()
        self.fenster.deleteLater()
        self.ordner.cleanup()

    def _sichtbar(self) -> list[str]:
        liste = self.fenster.schlagwortliste
        return [
            liste.item(i).data(Qt.UserRole)
            for i in range(liste.count())
            if not liste.item(i).isHidden() and liste.item(i).data(Qt.UserRole)
        ]

    def _waehlen(self, wort: str) -> None:
        liste = self.fenster.schlagwortliste
        for i in range(liste.count()):
            if liste.item(i).data(Qt.UserRole) == wort:
                liste.item(i).setSelected(True)
                return
        self.fail(f"»{wort}« steht nicht in der Liste")

    def test_der_filter_engt_die_liste_ein(self):
        self.fenster.schlagwortfilter.setText("wald")
        self.assertEqual(sorted(self._sichtbar()), ["nadelwald", "wald"])

    def test_der_filter_sucht_noch_nichts(self):
        """Erst der Klick sucht – sonst spränge die Trefferliste bei
        jedem Tastendruck."""
        vorher = self.fenster.bilderliste.count()
        self.fenster.schlagwortfilter.setText("wald")
        self.assertEqual(self.fenster.bilderliste.count(), vorher)
        self.assertEqual(self.fenster.suchfeld.text(), "")

    def test_schritt_fuer_schritt_eingrenzen(self):
        """Der eigentliche Zweck: zwei Begriffe nacheinander, und die
        Trefferzahl sinkt."""
        self.fenster.schlagwortfilter.setText("wald")
        self._waehlen("wald")
        nach_einem = self.fenster.bilderliste.count()
        self.fenster.schlagwortfilter.setText("schnee")
        self._waehlen("schnee")
        self.assertEqual(self.fenster.suchfeld.text(), "wald, schnee")
        self.assertLess(self.fenster.bilderliste.count(), nach_einem)

    def test_gewaehltes_bleibt_gewaehlt_wenn_der_filter_es_ausblendet(self):
        """Sonst verlöre man beim Eintippen des zweiten Begriffs den
        ersten – und genau das Nacheinander ist der Zweck."""
        self._waehlen("wald")
        self.fenster.schlagwortfilter.setText("schnee")
        self.assertIn("wald", self.fenster._gewaehlte_tags)

    def test_ein_zweiter_klick_waehlt_wieder_ab(self):
        """Ohne Strg – zwischen zwei Klicks wird getippt."""
        self._waehlen("wald")
        self.assertIn("wald", self.fenster._gewaehlte_tags)
        liste = self.fenster.schlagwortliste
        for i in range(liste.count()):
            if liste.item(i).data(Qt.UserRole) == "wald":
                liste.item(i).setSelected(False)
        self.assertNotIn("wald", self.fenster._gewaehlte_tags)

    def test_leerer_filter_zeigt_wieder_alles(self):
        self.fenster.schlagwortfilter.setText("wald")
        self.fenster.schlagwortfilter.setText("")
        self.assertIn("wiese", self._sichtbar())

    def test_ueberschrift_ohne_inhalt_verschwindet(self):
        """Eine Gruppenüberschrift über einer leeren Gruppe sieht aus
        wie ein Fehler."""
        self.fenster.schlagwortfilter.setText("wald")
        liste = self.fenster.schlagwortliste
        sichtbare_kopfzeilen = [
            liste.item(i).text()
            for i in range(liste.count())
            if not liste.item(i).isHidden() and liste.item(i).data(Qt.UserRole) is None
        ]
        self.assertEqual(sichtbare_kopfzeilen, ["— Schlagwörter —"])

    def test_der_filter_ueberlebt_den_neuaufbau_der_liste(self):
        """Die Liste wird nach jeder Änderung neu gefüllt."""
        self.fenster.schlagwortfilter.setText("wald")
        self.fenster._schlagwoerter_laden()
        self.assertEqual(sorted(self._sichtbar()), ["nadelwald", "wald"])


@unittest.skipUnless(QT_DA, "PySide6 fehlt")
class MeldungNachDemLaufTest(unittest.TestCase):
    """Stephans Vorgabe vom 02.12.2026: nach dem Aufnehmen und nach dem
    Verschlagworten soll ein Fenster sagen, dass es durch ist.

    Geprüft wird vor allem, wann **keines** aufgeht. Ein Fenster, das
    nach jedem erfolglosen Nachsehen erscheint, erzieht dazu, es
    ungelesen wegzuklicken – und dann ist es auch dann wertlos, wenn
    es etwas zu sagen hat.
    """

    @classmethod
    def setUpClass(cls):
        cls.anwendung = QApplication.instance() or QApplication([])

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        ort = Path(self.ordner.name) / "k.sqlite"
        with datenbank.Kartei.oeffnen(ort) as kartei:
            kartei.fundort_merken(
                Befund(Path("/a/1.jpg"), 1, "h1", "JPEG", "JPG", True, False)
            )
        self.fenster = Hauptfenster(kartei_datei=ort)
        # Den Dialog abfangen: Ein echtes Fenster wartet auf einen
        # Klick, und ein Testlauf klickt nicht.
        self.gezeigt = []
        self.fenster._lesebilanz_melden = self.gezeigt.append
        self.fenster._verschlagwortung_melden = self.gezeigt.append

    def tearDown(self):
        self.fenster.close()
        self.fenster.kartei.schliessen()
        self.ordner.cleanup()

    def test_nach_dem_aufnehmen_wird_gemeldet(self):
        self.fenster._lesen_fertig(Bilanz(gefunden=12, neu=12))
        self.assertEqual(len(self.gezeigt), 1)

    def test_ohne_neue_bilder_keine_meldung(self):
        """»Erneut durchsehen« findet meist nichts – das ist kein Anlass."""
        self.fenster._lesebilanz_melden = Hauptfenster._lesebilanz_melden.__get__(
            self.fenster
        )
        # Läuft durch bis zum Dialog; gäbe es einen, bliebe der Test hängen.
        self.fenster._lesen_fertig(Bilanz(gefunden=12, neu=0, wiedergesehen=12))

    def test_abgebrochenes_aufnehmen_meldet_nicht(self):
        self.fenster._lesebilanz_melden = Hauptfenster._lesebilanz_melden.__get__(
            self.fenster
        )
        self.fenster._lesen_fertig(Bilanz(gefunden=5, neu=5, abgebrochen=True))

    def test_nach_dem_verschlagworten_wird_gemeldet(self):
        self.fenster._beschriften_fertig(
            Verschlagwortungsbilanz(gesamt=3, fertig=3, kosten=0.01)
        )
        self.assertEqual(len(self.gezeigt), 1)

    def test_ein_laufender_stapel_ist_nicht_fertig(self):
        """Der Stapel meldet sich zwischendurch – das ist kein Ende."""
        self.fenster._verschlagwortung_melden = (
            Hauptfenster._verschlagwortung_melden.__get__(self.fenster)
        )
        self.fenster._beschriften_fertig(
            Verschlagwortungsbilanz(
                gesamt=3, laeuft_noch=True, stand_text="noch unterwegs"
            )
        )

    def test_ohne_arbeit_keine_meldung(self):
        self.fenster._verschlagwortung_melden = (
            Hauptfenster._verschlagwortung_melden.__get__(self.fenster)
        )
        self.fenster._beschriften_fertig(Verschlagwortungsbilanz(gesamt=0))
