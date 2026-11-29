"""Sicherung und Rückweg.

Der wichtigste Test hier ist der, den niemand schreibt: **einmal wirklich
zurücksichern.** Der Rückweg wird gebaut und nie benutzt, bis ihn jemand
braucht – und dann ist das Original schon weg.
"""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bilderkartei import datenbank, sicherung


class SicherungsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.arbeit = Path(tempfile.mkdtemp(prefix="bk-test-"))
        self.kartei_datei = self.arbeit / "kartei.sqlite"
        self.ordner = self.arbeit / "sicherungen"
        self.jetzt = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        kartei = datenbank.Kartei.oeffnen(self.kartei_datei)
        kartei.verbindung.execute(
            "INSERT INTO bild (groesse, kopf_hash, dateityp) VALUES (1, 'aa', 'JPEG')"
        )
        # Ausdrücklich schließen: Unter Windows scheitert sonst das
        # Aufräumen in tearDown mit WinError 32.
        kartei.schliessen()

    def tearDown(self) -> None:
        shutil.rmtree(self.arbeit, ignore_errors=True)

    def _sicherung_legen(self, versatz: timedelta) -> Path:
        """Eine Sicherungsdatei mit vorgegebenem Alter ablegen.

        Die frisch erzeugte Datei trägt den Jetzt-Stempel und wird nach dem
        Kopieren **entfernt**, falls sie nicht selbst das Ziel ist. Ohne das
        hinterlässt jeder Aufruf zusätzlich eine tagesaktuelle Sicherung –
        und ein Test, der »eine einzige uralte« aufbauen will, hätte in
        Wahrheit zwei. Der erste Anlauf dieses Tests ist genau daran
        gescheitert, und der Fehlschlag sah aus wie ein Fehler im Ausdünnen.
        """
        quelle = sicherung.anlegen(
            self.kartei_datei, self.ordner, jetzt=self.jetzt, ausduennen=False
        ).datei
        ziel = self.ordner / (self.jetzt - versatz).strftime(sicherung.NAMENSMUSTER)
        if ziel != quelle:
            ziel.write_bytes(quelle.read_bytes())
            quelle.unlink()
        return ziel

    # -- Anlegen -----------------------------------------------------------

    def test_sicherung_entsteht_und_ist_lesbar(self):
        ergebnis = sicherung.anlegen(self.kartei_datei, self.ordner, jetzt=self.jetzt)
        self.assertTrue(ergebnis.datei.is_file())
        self.assertTrue(ergebnis.geprueft)
        self.assertEqual(ergebnis.bilder, 1)
        self.assertGreater(ergebnis.bytes_gross, 0)

    def test_ohne_kartei_wird_nicht_gesichert(self):
        with self.assertRaises(sicherung.SicherungFehlgeschlagen):
            sicherung.anlegen(self.arbeit / "gibtsnicht.sqlite", self.ordner)

    def test_halbe_datei_bleibt_nicht_liegen(self):
        """Eine abgebrochene Sicherung darf nicht wie eine gültige aussehen."""
        vorhanden = {d.name for d in self.ordner.glob("*")} if self.ordner.exists() else set()
        sicherung.anlegen(self.kartei_datei, self.ordner, jetzt=self.jetzt)
        uebrig = {
            d.name
            for d in self.ordner.glob("*")
            if d.name.endswith(".entsteht") and d.name not in vorhanden
        }
        self.assertEqual(uebrig, set(), "Arbeitsdatei blieb liegen")

    # -- Probe -------------------------------------------------------------

    def test_pruefen_erkennt_leere_datei(self):
        self.ordner.mkdir(parents=True, exist_ok=True)
        leer = self.ordner / "kartei-2026-01-01_000000.sqlite"
        leer.touch()
        with self.assertRaises(sicherung.SicherungFehlgeschlagen):
            sicherung.pruefen(leer)

    def test_pruefen_erkennt_fremde_datei(self):
        self.ordner.mkdir(parents=True, exist_ok=True)
        fremd = self.ordner / "kartei-2026-01-01_000000.sqlite"
        fremd.write_bytes(b"Das ist keine Datenbank, sondern ein Text.")
        with self.assertRaises(sicherung.SicherungFehlgeschlagen):
            sicherung.pruefen(fremd)

    def test_pruefen_erkennt_fehlende_tabellen(self):
        """Eine gültige SQLite-Datei ist noch keine Kartei."""
        self.ordner.mkdir(parents=True, exist_ok=True)
        falsch = self.ordner / "kartei-2026-01-01_000000.sqlite"
        verbindung = sqlite3.connect(falsch)
        verbindung.execute("CREATE TABLE irgendwas (a INTEGER)")
        verbindung.commit()
        verbindung.close()
        with self.assertRaises(sicherung.SicherungFehlgeschlagen) as fall:
            sicherung.pruefen(falsch)
        self.assertIn("fehlen Tabellen", str(fall.exception))

    def test_pruefen_erkennt_neueres_schema(self):
        gute = sicherung.anlegen(self.kartei_datei, self.ordner, jetzt=self.jetzt).datei
        verbindung = sqlite3.connect(gute)
        verbindung.execute(f"PRAGMA user_version = {datenbank.SCHEMA_FASSUNG + 5}")
        verbindung.close()
        with self.assertRaises(sicherung.SicherungFehlgeschlagen):
            sicherung.pruefen(gute)

    # -- Ausdünnen ---------------------------------------------------------

    def test_junge_sicherungen_bleiben_alle(self):
        for stunden in (0, 6, 20, 47):
            self._sicherung_legen(timedelta(hours=stunden))
        vorher = len(sicherung.vorhandene(self.ordner))
        sicherung.ausgeduennt(self.ordner, self.jetzt)
        self.assertEqual(len(sicherung.vorhandene(self.ordner)), vorher)

    def test_je_tag_bleibt_eine(self):
        # Alle drei am selben *Kalendertag* (24.11.), nicht nur im selben
        # Altersabstand: Ausgedünnt wird nach Datum, und »5 Tage und 20
        # Stunden« fällt auf den Vortag von »5 Tage und 1 Stunde«.
        tag = datetime(2026, 11, 24, tzinfo=timezone.utc)
        for stunde in (6, 9, 11):
            self._sicherung_legen(self.jetzt - tag.replace(hour=stunde))
        entfernt = sicherung.ausgeduennt(self.ordner, self.jetzt)
        uebrig = [
            d
            for d in sicherung.vorhandene(self.ordner)
            if sicherung._zeit_aus_name(d).date() == tag.date()
        ]
        self.assertEqual(len(uebrig), 1)
        self.assertEqual(len(entfernt), 2)

    def test_je_tag_bleibt_die_juengste(self):
        tag = datetime(2026, 11, 24, tzinfo=timezone.utc)
        for stunde in (6, 9, 11):
            self._sicherung_legen(self.jetzt - tag.replace(hour=stunde))
        sicherung.ausgeduennt(self.ordner, self.jetzt)
        uebrig = sicherung.vorhandene(self.ordner)[0]
        self.assertEqual(sicherung._zeit_aus_name(uebrig).hour, 11)

    def test_je_monat_bleibt_eine(self):
        self._sicherung_legen(timedelta(days=190))
        self._sicherung_legen(timedelta(days=200))
        sicherung.ausgeduennt(self.ordner, self.jetzt)
        uebrig = [
            d
            for d in sicherung.vorhandene(self.ordner)
            if (self.jetzt - sicherung._zeit_aus_name(d)).days > 100
        ]
        self.assertEqual(len(uebrig), 1)

    def test_einzige_sicherung_bleibt_auch_wenn_uralt(self):
        self._sicherung_legen(timedelta(days=4000))
        sicherung.ausgeduennt(self.ordner, self.jetzt)
        self.assertEqual(len(sicherung.vorhandene(self.ordner)), 1)

    def test_fremde_dateien_werden_nicht_angefasst(self):
        self._sicherung_legen(timedelta(days=0))
        fremd = self.ordner / "wichtige-notiz.txt"
        fremd.write_text("nicht löschen", encoding="utf-8")
        sicherung.ausgeduennt(self.ordner, self.jetzt)
        self.assertTrue(fremd.is_file())

    # -- Der Rückweg -------------------------------------------------------

    def test_zuruecksichern_stellt_die_inhalte_wieder_her(self):
        """Der Test, den niemand schreibt."""
        gesichert = sicherung.anlegen(
            self.kartei_datei, self.ordner, jetzt=self.jetzt
        ).datei

        # Die laufende Kartei verändern – zwei Bilder statt einem.
        kartei = datenbank.Kartei.oeffnen(self.kartei_datei)
        kartei.verbindung.execute(
            "INSERT INTO bild (groesse, kopf_hash, dateityp) VALUES (2, 'bb', 'PNG')"
        )
        self.assertEqual(kartei.zahlen().bilder, 2)
        kartei.schliessen()

        sicherung.zuruecksichern(gesichert, self.kartei_datei)

        with datenbank.Kartei.oeffnen(self.kartei_datei) as zurueck:
            self.assertEqual(zurueck.zahlen().bilder, 1)

    def test_zuruecksichern_wirft_die_alte_kartei_nicht_weg(self):
        gesichert = sicherung.anlegen(
            self.kartei_datei, self.ordner, jetzt=self.jetzt
        ).datei
        sicherung.zuruecksichern(gesichert, self.kartei_datei)
        beiseite = list(self.kartei_datei.parent.glob("kartei-ersetzt-*.sqlite"))
        self.assertEqual(len(beiseite), 1, "Die ersetzte Kartei fehlt")

    def test_kaputte_sicherung_wird_nicht_zurueckgespielt(self):
        self.ordner.mkdir(parents=True, exist_ok=True)
        kaputt = self.ordner / "kartei-2026-01-01_000000.sqlite"
        kaputt.write_bytes(b"kein SQLite")
        with self.assertRaises(sicherung.SicherungFehlgeschlagen):
            sicherung.zuruecksichern(kaputt, self.kartei_datei)
        # Die bestehende Kartei muss unangetastet sein.
        with datenbank.Kartei.oeffnen(self.kartei_datei) as kartei:
            self.assertEqual(kartei.zahlen().bilder, 1)


if __name__ == "__main__":
    unittest.main()
