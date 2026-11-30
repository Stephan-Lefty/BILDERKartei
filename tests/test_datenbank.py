"""Die Kartei.

Der Kern der Prüfung ist die Trennung von Inhalt und Fundort: Dasselbe
Foto an fünf Stellen wird einmal verschlagwortet und einmal bezahlt.
"""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from bilderkartei import datenbank
from bilderkartei.erkennung import Befund


def befund(pfad: str, groesse: int = 100, hash_: str = "aa", typ: str = "JPEG") -> Befund:
    return Befund(
        pfad=Path(pfad),
        groesse=groesse,
        kopf_hash=hash_,
        typ=typ,
        typ_endung="JPG",
        endung_passt=True,
        ist_roh=False,
    )


class KarteiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.arbeit = Path(tempfile.mkdtemp(prefix="bk-test-"))
        self.kartei = datenbank.Kartei.oeffnen(self.arbeit / "kartei.sqlite")

    def tearDown(self) -> None:
        self.kartei.schliessen()
        shutil.rmtree(self.arbeit, ignore_errors=True)

    # -- Inhalt und Fundort ------------------------------------------------

    def test_neues_bild_ist_neu(self):
        _, neu = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.assertTrue(neu)

    def test_dasselbe_bild_an_zwei_orten_ist_ein_bild(self):
        id1, neu1 = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        id2, neu2 = self.kartei.fundort_merken(befund("/b/kopie.jpg"))
        self.assertEqual(id1, id2)
        self.assertTrue(neu1)
        self.assertFalse(neu2, "Die Kopie darf keine zweite Verschlagwortung auslösen")
        self.assertEqual(self.kartei.zahlen().bilder, 1)
        self.assertEqual(self.kartei.zahlen().fundorte, 2)

    def test_verschiedene_bilder_bleiben_getrennt(self):
        id1, _ = self.kartei.fundort_merken(befund("/a/eins.jpg", hash_="aa"))
        id2, _ = self.kartei.fundort_merken(befund("/a/zwei.jpg", hash_="bb"))
        self.assertNotEqual(id1, id2)

    def test_gleiche_groesse_anderer_hash_ist_ein_anderes_bild(self):
        id1, _ = self.kartei.fundort_merken(befund("/a/eins.jpg", 100, "aa"))
        id2, _ = self.kartei.fundort_merken(befund("/a/zwei.jpg", 100, "bb"))
        self.assertNotEqual(id1, id2)

    def test_derselbe_pfad_zweimal_legt_nichts_doppelt_an(self):
        self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.assertEqual(self.kartei.zahlen().fundorte, 1)

    def test_wiedergefundene_datei_gilt_nicht_mehr_als_fehlend(self):
        self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.als_fehlend_merken(Path("/a/bild.jpg"))
        self.assertEqual(self.kartei.zahlen().fehlend, 1)
        self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.assertEqual(self.kartei.zahlen().fehlend, 0)

    def test_fehlende_datei_verliert_ihre_tags_nicht(self):
        """Ein abgezogener Stick sieht aus wie eine gelöschte Datei."""
        bild_id, _ = self.kartei.fundort_merken(befund("/stick/bild.jpg"))
        self.kartei.verschlagwortung_schreiben(
            bild_id, ("natur", "nature"), [("baum", "tree")]
        )
        self.kartei.als_fehlend_merken(Path("/stick/bild.jpg"))
        self.assertEqual(self.kartei.tags_von(bild_id), [("baum", "tree")])

    # -- Verschlagwortung --------------------------------------------------

    def test_verschlagwortung_wird_abgelegt(self):
        bild_id, _ = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.verschlagwortung_schreiben(
            bild_id,
            kategorie=("landschaft", "landscape"),
            tags=[("berg", "mountain"), ("schnee", "snow")],
            beschreibung_de="Ein verschneiter Berg.",
            beschreibung_en="A snowy mountain.",
            enthaelt_personen=False,
        )
        self.assertEqual(
            self.kartei.tags_von(bild_id), [("berg", "mountain"), ("schnee", "snow")]
        )
        self.assertEqual(self.kartei.zahlen().verschlagwortet, 1)
        self.assertEqual(self.kartei.zahlen().offen, 0)

    def test_erneute_verschlagwortung_ersetzt_statt_zu_haeufen(self):
        bild_id, _ = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.verschlagwortung_schreiben(bild_id, ("x", "x"), [("alt", "old")])
        self.kartei.verschlagwortung_schreiben(bild_id, ("y", "y"), [("neu", "new")])
        self.assertEqual(self.kartei.tags_von(bild_id), [("neu", "new")])

    def test_grossschreibung_erzeugt_kein_zweites_schlagwort(self):
        bild_id, _ = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.verschlagwortung_schreiben(
            bild_id, ("natur", "nature"), [("Berg", "Mountain"), ("berg", "mountain")]
        )
        self.assertEqual(len(self.kartei.tags_von(bild_id)), 1)

    def test_offene_bilder_nennt_nur_erreichbare(self):
        self.kartei.fundort_merken(befund("/a/da.jpg", hash_="aa"))
        self.kartei.fundort_merken(befund("/a/weg.jpg", hash_="bb"))
        self.kartei.als_fehlend_merken(Path("/a/weg.jpg"))
        offen = self.kartei.offene_bilder()
        self.assertEqual(len(offen), 1)
        self.assertEqual(offen[0]["pfad"], "/a/da.jpg")

    # -- Zusammenlegen -----------------------------------------------------

    def test_zusammengelegtes_schlagwort_landet_an_der_hauptform(self):
        self.kartei.zusammenlegen("tag", "gebirge", "berg")
        bild_id, _ = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.verschlagwortung_schreiben(
            bild_id, ("natur", "nature"), [("gebirge", "mountains")]
        )
        tags = self.kartei.tags_von(bild_id)
        self.assertEqual([t[0] for t in tags], ["berg"])

    def test_ringschluss_laeuft_nicht_endlos(self):
        """A zeigt auf B, B auf A – darf keine Endlosschleife werden."""
        self.kartei.zusammenlegen("tag", "a", "b")
        self.kartei.zusammenlegen("tag", "b", "a")
        bild_id, _ = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.verschlagwortung_schreiben(bild_id, ("x", "x"), [("a", "a")])
        self.assertEqual(len(self.kartei.tags_von(bild_id)), 1)

    def test_unbekannte_tabelle_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            self.kartei.zusammenlegen("bild; DROP TABLE bild", "a", "b")

    # -- Suchen ------------------------------------------------------------

    def _bild_mit_tags(self) -> int:
        bild_id, _ = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.verschlagwortung_schreiben(
            bild_id,
            kategorie=("landschaft", "landscape"),
            tags=[("berg", "mountain"), ("see", "lake")],
            beschreibung_de="Ein Bergsee im Morgenlicht.",
            beschreibung_en="A mountain lake at dawn.",
            text_im_bild="Zugspitze 2962 m",
        )
        return bild_id

    def test_suche_findet_ueber_deutsches_schlagwort(self):
        self._bild_mit_tags()
        self.assertEqual(len(self.kartei.suchen("berg")), 1)

    def test_suche_findet_ueber_englisches_schlagwort(self):
        """Der ganze Sinn der zweisprachigen Paare."""
        self._bild_mit_tags()
        self.assertEqual(len(self.kartei.suchen("lake")), 1)

    def test_suche_findet_ueber_kategorie_und_beschreibung(self):
        self._bild_mit_tags()
        self.assertEqual(len(self.kartei.suchen("landschaft")), 1)
        self.assertEqual(len(self.kartei.suchen("Morgenlicht")), 1)

    def test_suche_findet_text_im_bild(self):
        self._bild_mit_tags()
        self.assertEqual(len(self.kartei.suchen("Zugspitze")), 1)

    def test_suche_ignoriert_grossschreibung(self):
        self._bild_mit_tags()
        self.assertEqual(len(self.kartei.suchen("BERG")), 1)

    def test_leere_suche_liefert_nichts(self):
        self._bild_mit_tags()
        self.assertEqual(self.kartei.suchen("   "), [])

    def test_suche_zaehlt_ein_bild_einmal(self):
        """Zwei passende Tags dürfen kein doppeltes Ergebnis erzeugen."""
        bild_id, _ = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.verschlagwortung_schreiben(
            bild_id, ("natur", "nature"), [("bergsee", "lake"), ("berghuette", "hut")]
        )
        self.assertEqual(len(self.kartei.suchen("berg")), 1)

    def test_haeufige_tags_sind_nach_anzahl_sortiert(self):
        for i, tags in enumerate([["a"], ["a", "b"], ["a", "b", "c"]]):
            bild_id, _ = self.kartei.fundort_merken(befund(f"/a/{i}.jpg", hash_=f"h{i}"))
            self.kartei.verschlagwortung_schreiben(
                bild_id, ("x", "x"), [(t, t) for t in tags]
            )
        haeufig = self.kartei.haeufige_tags()
        self.assertEqual([z["de"] for z in haeufig], ["a", "b", "c"])
        self.assertEqual(haeufig[0]["anzahl"], 3)

    # -- Ordner und Schema -------------------------------------------------

    def test_ordner_wird_nicht_doppelt_angelegt(self):
        self.kartei.ordner_merken(Path("/bilder"), True)
        self.kartei.ordner_merken(Path("/bilder"), False)
        ordner = self.kartei.ordner()
        self.assertEqual(len(ordner), 1)
        self.assertEqual(ordner[0]["mit_unterordnern"], 0)

    def test_wal_ist_eingeschaltet(self):
        modus = self.kartei.verbindung.execute("PRAGMA journal_mode").fetchone()[0]
        self.assertEqual(modus.lower(), "wal")

    def test_fremdschluessel_sind_scharf(self):
        an = self.kartei.verbindung.execute("PRAGMA foreign_keys").fetchone()[0]
        self.assertEqual(an, 1)

    def test_geloeschtes_bild_nimmt_seine_fundorte_mit(self):
        bild_id, _ = self.kartei.fundort_merken(befund("/a/bild.jpg"))
        self.kartei.verbindung.execute("DELETE FROM bild WHERE id = ?", (bild_id,))
        self.assertEqual(self.kartei.zahlen().fundorte, 0)

    def test_zweimal_schliessen_ist_kein_fehler(self):
        self.kartei.schliessen()
        self.kartei.schliessen()  # darf nicht werfen

    def test_neuere_kartei_wird_abgelehnt(self):
        ort = self.arbeit / "neuer.sqlite"
        kartei = datenbank.Kartei.oeffnen(ort)
        kartei.verbindung.execute(
            f"PRAGMA user_version = {datenbank.SCHEMA_FASSUNG + 1}"
        )
        kartei.schliessen()
        with self.assertRaises(datenbank.KarteiZuNeu):
            datenbank.Kartei.oeffnen(ort)


if __name__ == "__main__":
    unittest.main()


class StapelTest(unittest.TestCase):
    """Ein Stapel überlebt das Programm – also muss er in der Kartei stehen."""

    def setUp(self) -> None:
        self.arbeit = Path(tempfile.mkdtemp(prefix="bk-test-"))
        self.kartei = datenbank.Kartei.oeffnen(self.arbeit / "kartei.sqlite")
        self.ids = [
            self.kartei.fundort_merken(befund(f"/a/{i}.jpg", hash_=f"h{i}"))[0]
            for i in range(5)
        ]

    def tearDown(self) -> None:
        self.kartei.schliessen()
        shutil.rmtree(self.arbeit, ignore_errors=True)

    def test_eingereichte_bilder_gelten_nicht_mehr_als_offen(self):
        """Sonst werden sie ein zweites Mal eingereicht und bezahlt."""
        self.assertEqual(len(self.kartei.offene_bilder()), 5)
        self.kartei.stapel_merken("msgbatch_1", self.ids[:3], "claude-haiku-4-5")
        offen = [z["id"] for z in self.kartei.offene_bilder()]
        self.assertEqual(offen, self.ids[3:])

    def test_nach_dem_abschluss_sind_nicht_beschriebene_wieder_offen(self):
        """Ein gescheitertes Bild muss beim nächsten Lauf wieder drankommen."""
        self.kartei.stapel_merken("msgbatch_1", self.ids, "claude-haiku-4-5")
        self.assertEqual(len(self.kartei.offene_bilder()), 0)
        # Nur zwei haben geklappt
        for bild_id in self.ids[:2]:
            self.kartei.verschlagwortung_schreiben(bild_id, ("x", "x"), [("a", "a")])
        self.kartei.stapel_abschliessen("msgbatch_1")
        self.assertEqual(len(self.kartei.offene_bilder()), 3)

    def test_offene_stapel_werden_gefunden(self):
        self.kartei.stapel_merken("msgbatch_1", self.ids[:2], "claude-haiku-4-5")
        self.kartei.stapel_merken("msgbatch_2", self.ids[2:], "claude-haiku-4-5")
        self.kartei.stapel_abschliessen("msgbatch_1")
        offen = self.kartei.offene_stapel()
        self.assertEqual([z["id"] for z in offen], ["msgbatch_2"])
        self.assertEqual(offen[0]["anzahl"], 3)

    def test_stapel_kennt_seine_bilder(self):
        self.kartei.stapel_merken("msgbatch_1", self.ids[:3], "claude-haiku-4-5")
        self.assertEqual(sorted(self.kartei.stapel_bilder("msgbatch_1")), self.ids[:3])

    def test_unbekannter_zustand_wird_abgelehnt(self):
        self.kartei.stapel_merken("msgbatch_1", self.ids, "claude-haiku-4-5")
        with self.assertRaises(ValueError):
            self.kartei.stapel_abschliessen("msgbatch_1", "irgendwas")

    def test_stapel_wird_ganz_oder_gar_nicht_vermerkt(self):
        """Ein halb vermerkter Stapel wäre die schlimmste Variante."""
        self.kartei.stapel_merken("msgbatch_1", self.ids, "claude-haiku-4-5")
        with self.assertRaises(sqlite3.IntegrityError):
            # Dieselbe Kennung ein zweites Mal
            self.kartei.stapel_merken("msgbatch_1", self.ids, "claude-haiku-4-5")
        # Der erste Stapel ist unversehrt, kein doppelter Posten dazu
        self.assertEqual(len(self.kartei.stapel_bilder("msgbatch_1")), len(self.ids))
        self.assertEqual(len(self.kartei.offene_stapel()), 1)

    def test_geloeschtes_bild_nimmt_seinen_posten_mit(self):
        self.kartei.stapel_merken("msgbatch_1", self.ids, "claude-haiku-4-5")
        self.kartei.verbindung.execute("DELETE FROM bild WHERE id = ?", (self.ids[0],))
        self.assertEqual(len(self.kartei.stapel_bilder("msgbatch_1")), len(self.ids) - 1)

    def test_bestehende_kartei_bekommt_die_tabellen_nachtraeglich(self):
        """Wer schon eine Kartei hat, soll sie nicht neu anlegen müssen.

        Nachgestellt wird der echte Fall: eine vollständige Kartei aus der
        Zeit vor der Stapelverarbeitung, also ohne deren beide Tabellen.
        Ein von Hand gebautes Teilschema prüfte etwas anderes – es
        scheiterte an fehlenden Spalten der Volltextsuche und hätte als
        Fehler im Programm gelesen werden können.
        """
        ort = self.arbeit / "alt.sqlite"
        vorher = datenbank.Kartei.oeffnen(ort)
        vorher.fundort_merken(befund("/a/alt.jpg", hash_="alt"))
        vorher.verbindung.executescript(
            "DROP TABLE stapel_posten; DROP TABLE stapel;"
        )
        vorher.schliessen()

        with datenbank.Kartei.oeffnen(ort) as kartei:
            self.assertEqual(kartei.offene_stapel(), [])
            # Und die alten Inhalte sind noch da.
            self.assertEqual(kartei.zahlen().bilder, 1)
            self.assertEqual(len(kartei.offene_bilder()), 1)


class ZusammenlegenTest(unittest.TestCase):
    """Der Fall, für den es die Funktion gibt: ein fertiges Archiv.

    Im ersten Entwurf wirkte `zusammenlegen` nur auf **künftige**
    Verschlagwortungen – bei einem Archiv, das längst beschrieben ist,
    also gar nicht. Die Tests prüften damals in der falschen Reihenfolge
    (erst legen, dann verschlagworten) und waren grün.
    """

    def setUp(self) -> None:
        self.arbeit = Path(tempfile.mkdtemp(prefix="bk-test-"))
        self.kartei = datenbank.Kartei.oeffnen(self.arbeit / "kartei.sqlite")

    def tearDown(self) -> None:
        self.kartei.schliessen()
        shutil.rmtree(self.arbeit, ignore_errors=True)

    def _bild(self, nummer: int, tags: list[tuple[str, str]]) -> int:
        bild_id, _ = self.kartei.fundort_merken(
            befund(f"/a/{nummer}.jpg", nummer, f"h{nummer}")
        )
        self.kartei.verschlagwortung_schreiben(bild_id, ("natur", "nature"), tags)
        return bild_id

    def test_bestehende_zuordnung_wandert_mit(self):
        bild = self._bild(1, [("gebirge", "mountains")])
        umgehaengt = self.kartei.zusammenlegen("tag", "gebirge", "berg")
        self.assertEqual(umgehaengt, 1)
        self.assertEqual([de for de, _ in self.kartei.tags_von(bild)], ["berg"])

    def test_suche_findet_unter_der_hauptform(self):
        self._bild(1, [("gebirge", "mountains")])
        self.assertEqual(len(self.kartei.suchen("berg")), 0)
        self.kartei.zusammenlegen("tag", "gebirge", "berg")
        self.assertEqual(len(self.kartei.suchen("berg")), 1)

    def test_der_alte_begriff_bleibt_auffindbar(self):
        """Sonst wäre jede Zusammenlegung ein stiller Verlust an Suchwörtern."""
        self._bild(1, [("gebirge", "mountains")])
        self.kartei.zusammenlegen("tag", "gebirge", "berg")
        self.assertEqual(len(self.kartei.suchen("gebirge")), 1)
        self.assertEqual(len(self.kartei.suchen("mountains")), 1)

    def test_ein_bild_mit_beiden_begriffen_bekommt_keinen_doppelten(self):
        bild = self._bild(1, [("berg", "mountain"), ("gebirge", "mountains")])
        self.kartei.zusammenlegen("tag", "gebirge", "berg")
        self.assertEqual(len(self.kartei.tags_von(bild)), 1)

    def test_kette_wird_aufgeloest(self):
        """c→b und dann b→a: c muss danach auf a zeigen, nicht auf b."""
        self._bild(1, [("c", "c")])
        self.kartei.zusammenlegen("tag", "c", "b")
        self.kartei.zusammenlegen("tag", "b", "a")
        self._bild(2, [("c", "c")])
        self.assertEqual([de for de, _ in self.kartei.tags_von(2)], ["a"])

    def test_alle_tags_nennt_nur_hauptformen(self):
        self._bild(1, [("gebirge", "mountains"), ("schnee", "snow")])
        self.kartei.zusammenlegen("tag", "gebirge", "berg")
        namen = [z["de"] for z in self.kartei.alle_tags()]
        self.assertIn("berg", namen)
        self.assertIn("schnee", namen)
        self.assertNotIn("gebirge", namen)

    def test_alle_tags_zaehlt_richtig(self):
        self._bild(1, [("berg", "mountain")])
        self._bild(2, [("berg", "mountain")])
        self._bild(3, [("see", "lake")])
        zahlen = {z["de"]: z["anzahl"] for z in self.kartei.alle_tags()}
        self.assertEqual(zahlen["berg"], 2)
        self.assertEqual(zahlen["see"], 1)

    def test_auf_sich_selbst_legen_tut_nichts(self):
        self._bild(1, [("berg", "mountain")])
        self.assertEqual(self.kartei.zusammenlegen("tag", "berg", "berg"), 0)
        self.assertEqual(len(self.kartei.tags_von(1)), 1)

    def test_kategorien_lassen_sich_ebenso_zusammenlegen(self):
        bild_id, _ = self.kartei.fundort_merken(befund("/a/1.jpg"))
        self.kartei.verschlagwortung_schreiben(
            bild_id, ("landschaften", "landscapes"), [("x", "x")]
        )
        self.kartei.zusammenlegen("kategorie", "landschaften", "landschaft")
        self.assertEqual(len(self.kartei.suchen("landschaft")), 1)


class ZugangTest(unittest.TestCase):
    """Der Schlüssel muss auch den Start aus dem Menü überleben."""

    def setUp(self) -> None:
        import os
        from bilderkartei import zugang

        self.arbeit = Path(tempfile.mkdtemp(prefix="bk-test-"))
        self.alt_umgebung = os.environ.pop(zugang.UMGEBUNG, None)
        self.alt_pfad = os.environ.get("BILDERKARTEI_EINSTELLUNGEN")
        os.environ["BILDERKARTEI_EINSTELLUNGEN"] = str(self.arbeit)

    def tearDown(self) -> None:
        import os
        from bilderkartei import zugang

        os.environ.pop(zugang.UMGEBUNG, None)
        if self.alt_umgebung is not None:
            os.environ[zugang.UMGEBUNG] = self.alt_umgebung
        if self.alt_pfad is None:
            os.environ.pop("BILDERKARTEI_EINSTELLUNGEN", None)
        else:
            os.environ["BILDERKARTEI_EINSTELLUNGEN"] = self.alt_pfad
        shutil.rmtree(self.arbeit, ignore_errors=True)

    def test_ohne_alles_ist_keiner_da(self):
        from bilderkartei import zugang

        self.assertFalse(zugang.vorhanden())
        self.assertIn("nicht hinterlegt", zugang.woher())

    def test_gespeicherter_wird_gefunden(self):
        from bilderkartei import zugang

        zugang.speichern("sk-ant-" + "x" * 40)
        self.assertTrue(zugang.vorhanden())
        self.assertIn("hinterlegt", zugang.woher())

    def test_umgebung_hat_vorrang(self):
        import os
        from bilderkartei import zugang

        zugang.speichern("sk-ant-" + "a" * 40)
        os.environ[zugang.UMGEBUNG] = "sk-ant-" + "b" * 40
        self.assertTrue(zugang.holen().endswith("b" * 40))
        self.assertIn("Umgebungsvariable", zugang.woher())

    def test_schluessel_landet_in_der_eigenen_umgebung(self):
        """Ein Menüstart liest keine Shell-Konfiguration."""
        import os
        from bilderkartei import zugang

        zugang.speichern("sk-ant-" + "c" * 40)
        self.assertNotIn(zugang.UMGEBUNG, os.environ)
        self.assertTrue(zugang.in_umgebung_legen())
        self.assertTrue(os.environ[zugang.UMGEBUNG].endswith("c" * 40))

    def test_vorhandene_umgebung_wird_nicht_ueberschrieben(self):
        import os
        from bilderkartei import zugang

        os.environ[zugang.UMGEBUNG] = "sk-ant-" + "d" * 40
        zugang.speichern("sk-ant-" + "e" * 40)
        self.assertFalse(zugang.in_umgebung_legen())
        self.assertTrue(os.environ[zugang.UMGEBUNG].endswith("d" * 40))

    def test_datei_ist_nur_fuer_den_benutzer_lesbar(self):
        import sys
        from bilderkartei import zugang

        if sys.platform == "win32":
            self.skipTest("Unter Windows greifen die Profilrechte")
        ziel = zugang.speichern("sk-ant-" + "f" * 40)
        self.assertEqual(ziel.stat().st_mode & 0o077, 0, "Andere dürfen nicht lesen")

    def test_tippfehler_faellt_vorher_auf(self):
        from bilderkartei import zugang

        self.assertTrue(zugang.sieht_aus_wie_schluessel("sk-ant-" + "x" * 40))
        for falsch in ("", "sk-ant-", "mein-schluessel", "sk-ant-kurz"):
            with self.subTest(wert=falsch):
                self.assertFalse(zugang.sieht_aus_wie_schluessel(falsch))

    def test_entfernen_raeumt_auf(self):
        from bilderkartei import zugang

        zugang.speichern("sk-ant-" + "g" * 40)
        zugang.entfernen()
        self.assertFalse(zugang.vorhanden())


class ZeitUndKameraTest(unittest.TestCase):
    """Jahr, Monat und Kamera kommen aus der Datei und kosten nichts."""

    def setUp(self) -> None:
        self.arbeit = Path(tempfile.mkdtemp(prefix="bk-test-"))
        self.kartei = datenbank.Kartei.oeffnen(self.arbeit / "kartei.sqlite")

    def tearDown(self) -> None:
        self.kartei.schliessen()
        shutil.rmtree(self.arbeit, ignore_errors=True)

    def _bild(self, n: int, zeit: str, kamera: str = "") -> int:
        b = Befund(
            pfad=Path(f"/a/{n}.jpg"), groesse=n + 1, kopf_hash=f"h{n}",
            typ="JPEG", typ_endung="JPG", endung_passt=True, ist_roh=False,
            aufnahme_zeit=zeit, kamera=kamera,
        )
        return self.kartei.fundort_merken(b)[0]

    def test_jahr_und_monat_sind_getrennt(self):
        """Keine Kombination »oktober 2026« – die Liste würde unbrauchbar."""
        tags = datenbank.zeit_tags("2026-10-17 11:41:14")
        self.assertEqual(tags, [("2026", "2026"), ("Oktober", "October")])

    def test_monat_zweisprachig(self):
        self.assertEqual(datenbank.zeit_tags("2026-03-01 00:00:00")[1], ("März", "March"))

    def test_unbrauchbares_datum_ergibt_nichts(self):
        for murks in ("", "kein Datum", "0000-00-00 00:00:00", "2026-13-01 00:00:00"):
            with self.subTest(wert=murks):
                self.assertEqual(datenbank.zeit_tags(murks), [])

    def test_kamera_wird_zum_klarnamen(self):
        """Nicht der Modellcode – das Wort, das jemand sucht."""
        self.assertEqual(datenbank.kamera_tag("ILCE-6600"), [("Sony 6600", "Sony 6600")])
        self.assertEqual(datenbank.kamera_tag("  "), [])
        self.assertEqual(datenbank.kamera_tag("x" * 80), [], "Unsinn wird nicht zum Tag")

    def test_dieselbe_kamera_ergibt_denselben_tag(self):
        """Der Befund, der das ausgelöst hat.

        exiftool liest `ILCE-6600`, Pillow `SONY ILCE-6600` – in der
        Kartei standen deshalb 2898 Bilder unter dem einen und 1552
        unter dem anderen Schlagwort. Dieselbe Kamera, zwei Einträge.
        """
        gleich = ("ILCE-6600", "SONY ILCE-6600", "sony ilce-6600")
        ergebnisse = {datenbank.kamera_tag(wert)[0] for wert in gleich}
        self.assertEqual(ergebnisse, {("Sony 6600", "Sony 6600")})

    def test_nullbytes_aus_dem_exif_feld_fallen_weg(self):
        """EXIF füllt mit `\x00` auf, nicht mit Leerzeichen.

        Daran scheiterte die erste Normalisierung: `str.split()` trennt
        an Leerzeichen. `" ".join(wert.split())` sah richtig aus und
        ließ `DJI\x00…\x00 DJI Osmo Action` unberührt.
        """
        roh = "DJI" + "\x00" * 26 + " DJI Osmo Action" + "\x00" * 14
        self.assertEqual(datenbank.kamera_tag(roh), [("Osmo Action", "Osmo Action")])

    def test_hersteller_wird_nicht_gedoppelt(self):
        self.assertEqual(
            datenbank.kamera_tag("DJI DJI Osmo Action"),
            datenbank.kamera_tag("Osmo Action"),
        )

    def test_drohne_und_actioncam_fallen_nicht_zusammen(self):
        """Sonst findet »Drohnenaufnahme« auch Helmkamerabilder."""
        drohne = datenbank.kamera_tag("DJI FC7703")
        action = datenbank.kamera_tag("DJI DJI Osmo Action")
        self.assertEqual(drohne, [("Drohnenaufnahme", "drone shot")])
        self.assertNotEqual(drohne, action)

    def test_app_geht_dem_geraet_vor(self):
        """Zwei Zeilen passen; die Reihenfolge der Tabelle entscheidet.

        `edge 50 neo` hat mehr Zeichen als `flarecam` – »längster
        Treffer gewinnt« täte hier das Falsche.
        """
        self.assertEqual(
            datenbank.kamera_tag("FlareCam motorola edge 50 neo"),
            [("App Flarecam", "Flarecam app")],
        )

    def test_alles_motorola_wird_edge_50(self):
        """Ein Handy, ein Schlagwort – auch wenn die Felder abweichen."""
        for wert in ("motorola motorola edge 50 neo", "Motorola edge 50", "motorola"):
            with self.subTest(wert=wert):
                self.assertEqual(datenbank.kamera_tag(wert), [("Edge 50", "Edge 50")])

    def test_unbekannte_kamera_behaelt_ihren_namen(self):
        """Die Tabelle deckt nicht alle Kameras der Welt."""
        self.assertEqual(
            datenbank.kamera_tag("Canon EOS R5"), [("Canon EOS R5", "Canon EOS R5")]
        )

    def test_tags_entstehen_schon_beim_einlesen(self):
        """Ohne einen Cent auszugeben."""
        bild = self._bild(1, "2026-10-17 11:41:14", "ILCE-6600")
        namen = [de for de, _ in self.kartei.tags_von(bild)]
        self.assertIn("2026", namen)
        self.assertIn("Oktober", namen)
        self.assertIn("Sony 6600", namen)

    def test_verschlagworten_wirft_die_zeit_tags_nicht_weg(self):
        bild = self._bild(1, "2026-10-17 11:41:14", "ILCE-6600")
        self.kartei.verschlagwortung_schreiben(bild, ("natur", "nature"), [("baum", "tree")])
        namen = [de for de, _ in self.kartei.tags_von(bild)]
        for erwartet in ("2026", "Oktober", "Sony 6600", "baum"):
            self.assertIn(erwartet, namen)

    def test_zwei_tags_werden_und_verknuepft(self):
        """Der eigentliche Zweck der Trennung von Monat und Jahr."""
        self._bild(1, "2026-10-17 11:41:14")
        self._bild(2, "2025-10-02 08:00:00")
        self._bild(3, "2026-02-14 09:47:44")
        self.assertEqual(len(self.kartei.suchen_nach_tags(["oktober"])), 2)
        self.assertEqual(len(self.kartei.suchen_nach_tags(["2026"])), 2)
        self.assertEqual(len(self.kartei.suchen_nach_tags(["oktober", "2026"])), 1)

    def test_kamera_laesst_sich_mit_jahr_kombinieren(self):
        self._bild(1, "2026-10-17 11:41:14", "ILCE-6600")
        self._bild(2, "2025-10-02 08:00:00", "ILCE-6600")
        self._bild(3, "2026-10-01 08:00:00", "motorola edge 50")
        self.assertEqual(len(self.kartei.suchen_nach_tags(["sony 6600", "2026"])), 1)

    def test_leere_auswahl_liefert_nichts(self):
        self._bild(1, "2026-10-17 11:41:14")
        self.assertEqual(self.kartei.suchen_nach_tags([]), [])
        self.assertEqual(self.kartei.suchen_nach_tags(["  "]), [])

    def test_zeit_wird_bei_bekanntem_bild_nachgetragen(self):
        """Karteien von vor dieser Erweiterung bekommen die Tags nach."""
        ohne = self._bild(1, "")
        self.assertEqual(self.kartei.tags_von(ohne), [])
        self.kartei.fundort_merken(
            Befund(Path("/a/1.jpg"), 2, "h1", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-10-17 11:41:14", kamera="ILCE-6600")
        )
        namen = [de for de, _ in self.kartei.tags_von(ohne)]
        self.assertIn("2026", namen)
        self.assertIn("Sony 6600", namen)


class TagsVonHandTest(unittest.TestCase):
    """Schlagwörter am Bild hinzufügen und wegnehmen.

    Stephans Vorgabe vom 29.11.2026: »man muss natürlich Tags im Bild
    löschen und hinzufügen können«.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.kartei = datenbank.Kartei.oeffnen(Path(self.ordner.name) / "k.sqlite")
        self.bild, _ = self.kartei.fundort_merken(
            Befund(Path("/a/1.jpg"), 1, "h1", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-10-17 11:41:14", kamera="ILCE-6600")
        )

    def tearDown(self):
        self.kartei.schliessen()
        self.ordner.cleanup()

    def _namen(self):
        return [de for de, _ in self.kartei.tags_von(self.bild)]

    def test_hinzufuegen_und_wegnehmen(self):
        self.assertTrue(self.kartei.tag_hinzufuegen(self.bild, "Buchenrinde"))
        self.assertIn("Buchenrinde", self._namen())
        self.assertTrue(self.kartei.tag_entfernen(self.bild, "Buchenrinde"))
        self.assertNotIn("Buchenrinde", self._namen())

    def test_schreibweise_bleibt_erhalten(self):
        """Der Grund für die Spalte `anzeige`."""
        self.kartei.tag_hinzufuegen(self.bild, "Zugspitze")
        self.assertIn("Zugspitze", self._namen())

    def test_gross_und_klein_sind_dasselbe_schlagwort(self):
        """Sonst stünden »Berge« und »berge« nebeneinander."""
        self.kartei.tag_hinzufuegen(self.bild, "Berge")
        self.assertFalse(self.kartei.tag_hinzufuegen(self.bild, "berge"))
        self.assertEqual(sum(1 for n in self._namen() if n.casefold() == "berge"), 1)

    def test_zweimal_hinzufuegen_meldet_das_zweite_als_nichts_neues(self):
        self.assertTrue(self.kartei.tag_hinzufuegen(self.bild, "nebel"))
        self.assertFalse(self.kartei.tag_hinzufuegen(self.bild, "nebel"))

    def test_leeres_schlagwort_wird_nicht_angelegt(self):
        vorher = len(self._namen())
        self.assertFalse(self.kartei.tag_hinzufuegen(self.bild, "   "))
        self.assertEqual(len(self._namen()), vorher)

    def test_wegnehmen_betrifft_nur_dieses_bild(self):
        """Die harmlose der beiden möglichen Bedeutungen."""
        zweites, _ = self.kartei.fundort_merken(
            Befund(Path("/a/2.jpg"), 2, "h2", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-10-17 11:41:14", kamera="ILCE-6600")
        )
        self.kartei.tag_entfernen(self.bild, "Sony 6600")
        self.assertNotIn("Sony 6600", self._namen())
        self.assertIn("Sony 6600", [de for de, _ in self.kartei.tags_von(zweites)])

    def test_weggenommenes_kommt_beim_einlesen_nicht_zurueck(self):
        """Sonst wäre die Handarbeit beim nächsten Durchlauf weg.

        Zeit- und Kamera-Tags entstehen bei jedem Einlesen neu aus den
        EXIF-Feldern. Ohne Gedächtnis nimmt das Programm die Korrektur
        stillschweigend zurück.
        """
        self.kartei.tag_entfernen(self.bild, "oktober")
        self.kartei.fundort_merken(
            Befund(Path("/a/1.jpg"), 1, "h1", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-10-17 11:41:14", kamera="ILCE-6600")
        )
        self.assertNotIn("Oktober", self._namen())
        self.assertIn("Oktober", self.kartei.entfernte_tags(self.bild))

    def test_weggenommenes_kommt_auch_durch_claude_nicht_zurueck(self):
        self.kartei.tag_entfernen(self.bild, "oktober")
        self.kartei.verschlagwortung_schreiben(
            self.bild, ("natur", "nature"), [("Oktober", "October"), ("baum", "tree")]
        )
        self.assertNotIn("Oktober", self._namen())
        self.assertIn("baum", self._namen())

    def test_erneutes_hinzufuegen_hebt_die_sperre_auf(self):
        self.kartei.tag_entfernen(self.bild, "oktober")
        self.assertTrue(self.kartei.tag_hinzufuegen(self.bild, "oktober"))
        self.assertEqual(self.kartei.entfernte_tags(self.bild), [])
        self.kartei.fundort_merken(
            Befund(Path("/a/1.jpg"), 1, "h1", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-10-17 11:41:14", kamera="ILCE-6600")
        )
        self.assertIn("Oktober", self._namen())

    def test_unbekanntes_wegnehmen_meldet_falsch(self):
        self.assertFalse(self.kartei.tag_entfernen(self.bild, "gibtesnicht"))

    def test_alte_kartei_bekommt_die_spalte_nach(self):
        """Fassung 1 kannte `anzeige` noch nicht."""
        ort = Path(self.ordner.name) / "alt.sqlite"
        roh = sqlite3.connect(ort)
        roh.executescript(
            "CREATE TABLE tag (id INTEGER PRIMARY KEY, de TEXT NOT NULL, "
            "en TEXT NOT NULL, haupt_id INTEGER, UNIQUE (de));"
            "INSERT INTO tag (de, en) VALUES ('baum', 'tree');"
            "PRAGMA user_version = 1;"
        )
        roh.commit()
        roh.close()
        with datenbank.Kartei.oeffnen(ort) as kartei:
            zeile = kartei.verbindung.execute(
                "SELECT anzeige FROM tag WHERE de = 'baum'"
            ).fetchone()
            self.assertEqual(zeile["anzeige"], "baum")


class FarbTagTest(unittest.TestCase):
    """»farbig« und »schwarzweiß« – gemessen, nicht vom Modell."""

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.kartei = datenbank.Kartei.oeffnen(Path(self.ordner.name) / "k.sqlite")
        self.bild, _ = self.kartei.fundort_merken(
            Befund(Path("/a/1.jpg"), 1, "h1", "JPEG", "JPG", True, False)
        )

    def tearDown(self):
        self.kartei.schliessen()
        self.ordner.cleanup()

    def _namen(self):
        return [de for de, _ in self.kartei.tags_von(self.bild)]

    def test_unbunt_ergibt_schwarzweiss(self):
        self.assertTrue(self.kartei.farb_tag_setzen(self.bild, True))
        self.assertIn("schwarzweiß", self._namen())

    def test_bunt_ergibt_farbig(self):
        self.kartei.farb_tag_setzen(self.bild, False)
        self.assertIn("farbig", self._namen())

    def test_unbekannt_setzt_nichts(self):
        self.assertFalse(self.kartei.farb_tag_setzen(self.bild, None))
        self.assertEqual(self._namen(), [])

    def test_das_andere_wird_weggenommen(self):
        """Beide zugleich sind nie wahr."""
        self.kartei.farb_tag_setzen(self.bild, False)
        self.kartei.farb_tag_setzen(self.bild, True)
        self.assertIn("schwarzweiß", self._namen())
        self.assertNotIn("farbig", self._namen())

    def test_von_hand_entferntes_kommt_nicht_zurueck(self):
        self.kartei.farb_tag_setzen(self.bild, False)
        self.kartei.tag_entfernen(self.bild, "farbig")
        self.kartei.farb_tag_setzen(self.bild, False)
        self.assertNotIn("farbig", self._namen())


class ZusammenfuehrenTest(unittest.TestCase):
    """Rohdatei und JPEG als ein Foto.

    Stephans Vorgabe vom 30.11.2026: »fasse ARW und JPG zusammen«.
    Betraf 1612 von 5405 Einträgen – jedes Motiv zweimal in der
    Trefferliste und zweimal bezahlt.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.kartei = datenbank.Kartei.oeffnen(Path(self.ordner.name) / "k.sqlite")
        self.jpg, _ = self.kartei.fundort_merken(
            Befund(Path("/a/B1.jpg"), 10, "hj", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-02-14 09:47:44", kamera="ILCE-6600")
        )
        self.raw, _ = self.kartei.fundort_merken(
            Befund(Path("/a/B1.ARW"), 99, "hr", "ARW", "ARW", True, True,
                   aufnahme_zeit="2026-02-14 09:47:44", kamera="ILCE-6600")
        )

    def tearDown(self):
        self.kartei.schliessen()
        self.ordner.cleanup()

    def test_aus_zwei_wird_eines(self):
        self.assertEqual(self.kartei.zahlen().bilder, 2)
        self.assertTrue(self.kartei.zusammenfuehren(self.jpg, self.raw))
        self.assertEqual(self.kartei.zahlen().bilder, 1)

    def test_beide_dateien_bleiben_auffindbar(self):
        """Keine Datei wird angefasst – nur die Kartei umsortiert."""
        self.kartei.zusammenfuehren(self.jpg, self.raw)
        pfade = {p.name for p in self.kartei.pfade_von(self.jpg)}
        self.assertEqual(pfade, {"B1.jpg", "B1.ARW"})

    def test_die_rohdatei_wird_wiedererkannt(self):
        """Sonst machte das Zusammenführen sich selbst rückgängig.

        Der Fingerabdruck der aufgegebenen Datei hat in »bild« keinen
        Platz mehr. Ohne »weiterer_abdruck« legte der nächste
        Durchlauf sie erneut als eigenes Bild an.
        """
        self.kartei.zusammenfuehren(self.jpg, self.raw)
        self.assertEqual(self.kartei.bild_id_fuer(99, "hr"), self.jpg)

    def test_erneutes_einlesen_legt_nichts_neu_an(self):
        self.kartei.zusammenfuehren(self.jpg, self.raw)
        kennung, neu = self.kartei.fundort_merken(
            Befund(Path("/a/B1.ARW"), 99, "hr", "ARW", "ARW", True, True,
                   aufnahme_zeit="2026-02-14 09:47:44", kamera="ILCE-6600")
        )
        self.assertEqual(kennung, self.jpg)
        self.assertFalse(neu)
        self.assertEqual(self.kartei.zahlen().bilder, 1)

    def test_schlagwoerter_beider_bleiben(self):
        """Sie sind bezahlt – zwei Beschreibungen ergänzen sich."""
        self.kartei.tag_hinzufuegen(self.jpg, "meise")
        self.kartei.tag_hinzufuegen(self.raw, "futterhaus")
        self.kartei.zusammenfuehren(self.jpg, self.raw)
        namen = [de for de, _ in self.kartei.tags_von(self.jpg)]
        self.assertIn("meise", namen)
        self.assertIn("futterhaus", namen)

    def test_verschlagwortung_wird_uebernommen(self):
        """Wenn nur die Rohdatei schon beschrieben ist."""
        self.kartei.verschlagwortung_schreiben(
            self.raw, ("Tiere", "Animals"), [("vogel", "bird")],
            beschreibung_de="Eine Meise."
        )
        self.kartei.zusammenfuehren(self.jpg, self.raw)
        zeile = self.kartei.verbindung.execute(
            "SELECT beschreibung_de, kategorie_id, verschlagwortet FROM bild WHERE id = ?",
            (self.jpg,),
        ).fetchone()
        self.assertEqual(zeile["beschreibung_de"], "Eine Meise.")
        self.assertIsNotNone(zeile["kategorie_id"])
        self.assertIsNotNone(zeile["verschlagwortet"])

    def test_vorhandenes_wird_nicht_ueberschrieben(self):
        """Was der Anwender schon gelesen hat, bleibt stehen."""
        self.kartei.verschlagwortung_schreiben(
            self.jpg, ("Tiere", "Animals"), [("vogel", "bird")],
            beschreibung_de="Die behaltene Fassung."
        )
        self.kartei.verschlagwortung_schreiben(
            self.raw, ("Natur", "Nature"), [("baum", "tree")],
            beschreibung_de="Die aufgegebene."
        )
        self.kartei.zusammenfuehren(self.jpg, self.raw)
        zeile = self.kartei.verbindung.execute(
            "SELECT beschreibung_de FROM bild WHERE id = ?", (self.jpg,)
        ).fetchone()
        self.assertEqual(zeile["beschreibung_de"], "Die behaltene Fassung.")

    def test_sich_selbst_zusammenfuehren_tut_nichts(self):
        self.assertFalse(self.kartei.zusammenfuehren(self.jpg, self.jpg))
        self.assertEqual(self.kartei.zahlen().bilder, 2)

    def test_unbekanntes_bild_meldet_falsch(self):
        self.assertFalse(self.kartei.zusammenfuehren(self.jpg, 9999))

    def test_dreiergruppe_bleibt_zusammen(self):
        """Sonst zerfällt sie beim nächsten Durchlauf wieder."""
        drittes, _ = self.kartei.fundort_merken(
            Befund(Path("/a/B1.tif"), 50, "ht", "TIFF", "TIF", True, False,
                   aufnahme_zeit="2026-02-14 09:47:44")
        )
        self.kartei.zusammenfuehren(self.jpg, self.raw)
        self.kartei.zusammenfuehren(self.jpg, drittes)
        self.assertEqual(self.kartei.zahlen().bilder, 1)
        self.assertEqual(self.kartei.bild_id_fuer(99, "hr"), self.jpg)
        self.assertEqual(self.kartei.bild_id_fuer(50, "ht"), self.jpg)


class HerkunftTest(unittest.TestCase):
    """Wer ein Schlagwort vergeben hat, entscheidet über sein Überleben.

    Eine erneute Verschlagwortung räumt die alten Schlagwörter des
    Modells weg – aber nur die. Vorher stand dort ein pauschales
    Löschen mit einer einzelnen Rettung für die Zeit-Schlagwörter; beim
    großen Lauf am 30.11.2026 verschwanden dadurch 3671
    Farbschlagwörter, und Handarbeit hätte es ebenso getroffen.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.kartei = datenbank.Kartei.oeffnen(Path(self.ordner.name) / "k.sqlite")
        self.bild, _ = self.kartei.fundort_merken(
            Befund(Path("/a/1.jpg"), 1, "h1", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-10-17 11:41:14", kamera="ILCE-6600")
        )

    def tearDown(self):
        self.kartei.schliessen()
        self.ordner.cleanup()

    def _namen(self):
        return [de for de, _ in self.kartei.tags_von(self.bild)]

    def _verschlagworten(self, *woerter):
        self.kartei.verschlagwortung_schreiben(
            self.bild, ("Natur", "Nature"), [(w, w) for w in woerter]
        )

    def test_farbschlagwort_ueberlebt(self):
        """Der Befund, der das ausgelöst hat."""
        self.kartei.farb_tag_setzen(self.bild, False)
        self._verschlagworten("baum")
        self.assertIn("farbig", self._namen())

    def test_handarbeit_ueberlebt(self):
        self.kartei.tag_hinzufuegen(self.bild, "Zugspitze")
        self._verschlagworten("baum")
        self.assertIn("Zugspitze", self._namen())

    def test_zeit_und_kamera_ueberleben(self):
        self._verschlagworten("baum")
        for erwartet in ("2026", "Oktober", "Sony 6600"):
            self.assertIn(erwartet, self._namen())

    def test_alte_schlagwoerter_des_modells_gehen_weg(self):
        """Sonst sammelte sich bei jedem Lauf mehr an."""
        self._verschlagworten("baum", "wiese")
        self._verschlagworten("berg")
        self.assertIn("berg", self._namen())
        self.assertNotIn("baum", self._namen())

    def test_bestaetigtes_schlagwort_rueckt_auf(self):
        """Was der Anwender selbst vergibt, bleibt – auch wenn das
        Modell es vorher schon vorgeschlagen hatte."""
        self._verschlagworten("baum")
        self.kartei.tag_hinzufuegen(self.bild, "baum")
        self._verschlagworten("berg")
        self.assertIn("baum", self._namen())

    def test_unbekannte_herkunft_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            self.kartei._tags_setzen(self.bild, [("x", "x")], herkunft="erfunden")

    def test_alte_kartei_bekommt_die_herkunft_nachgetragen(self):
        """Fassung 3 kannte die Spalte nicht.

        Ohne Nachtrag stünden Monate, Jahre, Kameranamen und Farben
        als »modell« da und wären beim nächsten Lauf weg.

        Nachgestellt wird, indem eine echte Kartei die Spalte wieder
        verliert und auf Fassung 3 zurückgesetzt wird – ein von Hand
        gebautes Schema wäre nicht dasselbe und hat beim ersten
        Versuch an einem fehlenden Index scheitern lassen.
        """
        ort = Path(self.ordner.name) / "alt.sqlite"
        with datenbank.Kartei.oeffnen(ort) as kartei:
            bild, _ = kartei.fundort_merken(
                Befund(Path("/z/1.jpg"), 7, "h7", "JPEG", "JPG", True, False,
                       aufnahme_zeit="2026-10-17 11:41:14", kamera="ILCE-6600")
            )
            kartei.farb_tag_setzen(bild, False)
            kartei.verschlagwortung_schreiben(
                bild, ("Natur", "Nature"), [("baum", "tree")]
            )
        roh = sqlite3.connect(ort)
        roh.executescript(
            "ALTER TABLE bild_tag DROP COLUMN herkunft;"
            "PRAGMA user_version = 3;"
        )
        roh.commit()
        roh.close()

        with datenbank.Kartei.oeffnen(ort) as kartei:
            herkunft = dict(
                kartei.verbindung.execute(
                    "SELECT t.de, bt.herkunft FROM bild_tag bt "
                    "JOIN tag t ON t.id = bt.tag_id"
                )
            )
        self.assertEqual(herkunft["oktober"], "datei")
        self.assertEqual(herkunft["2026"], "datei")
        self.assertEqual(herkunft["farbig"], "datei")
        self.assertEqual(herkunft["sony 6600"], "datei")
        self.assertEqual(herkunft["baum"], "modell")


class LeisteSortierungTest(unittest.TestCase):
    """Die Seitenleiste: gruppiert und alphabetisch.

    Stephans Vorgabe vom 30.11.2026: »die Schlagworte nach ABC
    sortieren […] Und die Jahre, Monate und die Aufnahmegeräte ganz
    oben fixieren«.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.kartei = datenbank.Kartei.oeffnen(Path(self.ordner.name) / "k.sqlite")
        self.bild, _ = self.kartei.fundort_merken(
            Befund(Path("/a/1.jpg"), 1, "h1", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-10-17 11:41:14", kamera="ILCE-6600")
        )
        self.zweites, _ = self.kartei.fundort_merken(
            Befund(Path("/a/2.jpg"), 2, "h2", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2025-02-03 08:00:00", kamera="DJI FC7703")
        )
        self.kartei.farb_tag_setzen(self.bild, False)
        self.kartei.farb_tag_setzen(self.zweites, True)

    def tearDown(self):
        self.kartei.schliessen()
        self.ordner.cleanup()

    def _gruppen(self):
        return {t: [z["de"] for z in zs] for t, zs in self.kartei.tags_fuer_leiste()}

    def test_die_gruppen_stehen_in_dieser_reihenfolge(self):
        self.assertEqual(
            [t for t, _ in self.kartei.tags_fuer_leiste()],
            ["Jahr", "Monat", "Aufnahmegerät", "Farbe", "Schlagwörter"],
        )

    def test_jahre_neueste_zuerst(self):
        self.assertEqual(self._gruppen()["Jahr"], ["2026", "2025"])

    def test_monate_chronologisch_nicht_alphabetisch(self):
        """Alphabetisch stünde April vor Februar und Januar."""
        self.assertEqual(self._gruppen()["Monat"], ["Februar", "Oktober"])

    def test_kameras_stehen_beim_aufnahmegeraet(self):
        self.assertEqual(
            sorted(self._gruppen()["Aufnahmegerät"]), ["Drohnenaufnahme", "Sony 6600"]
        )

    def test_farbe_steht_nicht_beim_aufnahmegeraet(self):
        """casefold() macht aus »schwarzweiß« ein »schwarzweiss«.

        Mit dem ß geschrieben traf der Vergleich nie, und die Farbe
        landete bei den Geräten.
        """
        gruppen = self._gruppen()
        self.assertEqual(sorted(gruppen["Farbe"]), ["farbig", "schwarzweiß"])
        self.assertNotIn("schwarzweiß", gruppen["Aufnahmegerät"])

    def test_schlagwoerter_alphabetisch(self):
        for wort in ("zaun", "apfel", "nebel"):
            self.kartei.tag_hinzufuegen(self.bild, wort)
        self.assertEqual(self._gruppen()["Schlagwörter"], ["apfel", "nebel", "zaun"])

    def test_neues_schlagwort_ordnet_sich_ein(self):
        """Nicht hinten anhängen – dazwischen."""
        for wort in ("apfel", "zaun"):
            self.kartei.tag_hinzufuegen(self.bild, wort)
        self.kartei.tag_hinzufuegen(self.bild, "nebel")
        self.assertEqual(self._gruppen()["Schlagwörter"], ["apfel", "nebel", "zaun"])

    def test_umlaute_stehen_an_der_richtigen_stelle(self):
        """»Übergang« gehört zu U und nicht hinter Z."""
        for wort in ("zaun", "übergang", "bär", "baum", "bahn"):
            self.kartei.tag_hinzufuegen(self.bild, wort)
        self.assertEqual(
            self._gruppen()["Schlagwörter"],
            ["bahn", "bär", "baum", "übergang", "zaun"],
        )

    def test_sortierschluessel_entschaerft_nur_fuers_sortieren(self):
        self.assertEqual(datenbank.sortierschluessel("Bär")[0], "bar")
        self.assertEqual(datenbank.sortierschluessel("Straße")[0], "strasse")

    def test_leere_gruppen_bleiben_leer(self):
        """Die Oberfläche blendet sie dann aus."""
        with datenbank.Kartei.oeffnen(Path(self.ordner.name) / "leer.sqlite") as leer:
            self.assertEqual(
                [len(z) for _, z in leer.tags_fuer_leiste()], [0, 0, 0, 0, 0]
            )


class OrdnerZahlenTest(unittest.TestCase):
    """Die Ordnerliste zählt Dateien, nicht Bilder.

    Stephans Hinweis vom 30.11.2026: »bei dem Ordner oben sollte
    vielleicht nicht Bilder sondern Dateien stehen«. Er hat recht –
    der Docstring der Abfrage sagte das längst, die Spalte hieß
    trotzdem »bilder« und die Oberfläche schrieb es ab.
    """

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.kartei = datenbank.Kartei.oeffnen(Path(self.ordner.name) / "k.sqlite")
        self.kartei.ordner_merken(Path("/archiv"))
        self.jpg, _ = self.kartei.fundort_merken(
            Befund(Path("/archiv/B1.jpg"), 10, "hj", "JPEG", "JPG", True, False,
                   aufnahme_zeit="2026-02-14 09:47:44")
        )
        self.raw, _ = self.kartei.fundort_merken(
            Befund(Path("/archiv/B1.ARW"), 99, "hr", "ARW", "ARW", True, True,
                   aufnahme_zeit="2026-02-14 09:47:44")
        )

    def tearDown(self):
        self.kartei.schliessen()
        self.ordner.cleanup()

    def test_die_spalte_heisst_dateien(self):
        zeile = self.kartei.ordner_mit_zahlen()[0]
        self.assertIn("dateien", zeile.keys())

    def test_zwei_dateien_ein_bild(self):
        """Nach dem Zusammenführen geht beides auseinander."""
        self.kartei.zusammenfuehren(self.jpg, self.raw)
        self.assertEqual(self.kartei.zahlen().bilder, 1)
        self.assertEqual(self.kartei.ordner_mit_zahlen()[0]["dateien"], 2)
