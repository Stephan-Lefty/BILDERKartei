"""Die Kartei selbst – SQLite, getrennt von den Bildern.

**Bild und Fundort sind zwei Dinge.** Das ist die wichtigste Entscheidung
hier, und sie stand im ersten Entwurf falsch: Eine einzige Tabelle mit
eindeutigem Pfad *und* eindeutigem Fingerabdruck geht nicht auf, sobald
dasselbe Foto zweimal im Archiv liegt – und das ist in gewachsenen
Bilderordnern der Normalfall, nicht die Ausnahme (alte Sicherungen,
Exporte, Kopien »zum Bearbeiten«).

Also: Ein `bild` ist ein Inhalt und trägt die Verschlagwortung. Ein
`fundort` ist ein Pfad und verweist darauf. Dasselbe Foto an fünf Stellen
wird **einmal** verschlagwortet und damit einmal bezahlt. Wer eine Kopie
löscht, verliert keine Tags.

**Die Kartei ist die Wahrheit.** In den Bilddateien wird nichts verändert,
also gibt es keine zweite Quelle, aus der sich die Tags wiederherstellen
ließen. Daraus folgt alles Weitere: WAL, damit ein Absturz keine halbe
Zeile hinterlässt, und die Sicherung in `sicherung.py`.

**Verbindungen werden ausdrücklich geschlossen.** Unter Windows scheitert
das Aufräumen eines Verzeichnisses mit offener SQLite-Datei an
`WinError 32`. Bei MailBurg waren 62 Tests deswegen rot, und in dem
ohnehin roten Lauf blieb ein echter Befund fünf Wochen unentdeckt. Deshalb
ist `Kartei` ein Kontextmanager und `schliessen()` kein Beiwerk.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone

from . import kameranamen
from pathlib import Path

from . import pfade
from .erkennung import Befund

#: Wird erhöht, wenn sich das Schema so ändert, dass eine ältere Kartei
#: nicht mehr passt. Wer das tut, schuldet drei Dinge: den Fehler fangen,
#: einen gangbaren Ausweg nennen und ihn auch wirklich gangbar machen.
SCHEMA_FASSUNG = 5

SCHEMA = """
PRAGMA foreign_keys = ON;

-- Der Inhalt. Trägt die Verschlagwortung, kennt keinen Pfad.
CREATE TABLE IF NOT EXISTS bild (
    id              INTEGER PRIMARY KEY,
    groesse         INTEGER NOT NULL,
    kopf_hash       TEXT    NOT NULL,
    dateityp        TEXT    NOT NULL,
    ist_roh         INTEGER NOT NULL DEFAULT 0,
    aufnahme_zeit   TEXT,
    kamera          TEXT,
    kategorie_id    INTEGER REFERENCES kategorie(id) ON DELETE SET NULL,
    beschreibung_de TEXT,
    beschreibung_en TEXT,
    enthaelt_personen INTEGER,
    text_im_bild    TEXT,
    verschlagwortet TEXT,
    modell          TEXT,
    UNIQUE (groesse, kopf_hash)
);

-- Wo der Inhalt liegt. Mehrfach möglich.
CREATE TABLE IF NOT EXISTS fundort (
    id              INTEGER PRIMARY KEY,
    bild_id         INTEGER NOT NULL REFERENCES bild(id) ON DELETE CASCADE,
    pfad            TEXT    NOT NULL UNIQUE,
    endung_passt    INTEGER NOT NULL DEFAULT 1,
    zuerst_gesehen  TEXT    NOT NULL,
    zuletzt_gesehen TEXT    NOT NULL,
    fehlt_seit      TEXT
);

-- Weitere Fingerabdrücke desselben Fotos.
--
-- Rohdatei und JPEG sind zwei Dateien mit verschiedenem Inhalt, also
-- verschiedenem Fingerabdruck – und doch dasselbe Foto. Wer beide
-- behält, hat jedes Motiv zweimal in der Trefferliste und bezahlt es
-- zweimal; in Stephans Archiv betraf das 1650 von 5405 Bildern.
--
-- Zusammengeführt werden sie, indem die zweite Datei ein weiterer
-- Fundort des ersten Bildes wird. Dann stimmen Suche, Zählung und
-- Verschlagwortung ohne eine einzige geänderte Abfrage – die Kartei
-- kennt mehrere Fundorte je Bild längst.
--
-- Nur der Fingerabdruck der zweiten Datei hätte dabei keinen Platz
-- mehr: In »bild« ist er eindeutig, es gibt genau einen je Zeile.
-- Ohne ihn fände »bild_id_fuer« die Datei beim nächsten Durchlauf
-- nicht wieder und legte sie erneut als eigenes Bild an. Deshalb
-- diese Tabelle.
CREATE TABLE IF NOT EXISTS weiterer_abdruck (
    groesse   INTEGER NOT NULL,
    kopf_hash TEXT    NOT NULL,
    bild_id   INTEGER NOT NULL REFERENCES bild(id) ON DELETE CASCADE,
    PRIMARY KEY (groesse, kopf_hash)
);

-- Schlagwörter, immer zweisprachig. haupt_id zeigt auf die Form, unter
-- der zusammengelegt wurde; NULL heißt »ist selbst die Hauptform«.
-- »de« und »en« sind die Vergleichsformen: kleingeschrieben, damit
-- »Berge« und »berge« nicht als zwei Schlagwörter nebeneinanderstehen.
-- »anzeige« ist die Schreibweise, die der Mensch sieht.
--
-- Beides zu trennen wurde nötig, als die Kameranamen kamen: In der
-- Tabelle landete »sony 6600« und »app flarecam«, und ein Eigenname in
-- Kleinschreibung sieht nach Versehen aus. Sobald jemand Schlagwörter
-- selbst eintippt, darf die Schreibweise ohnehin nicht mehr
-- weggeworfen werden - sie ist dann seine Eingabe, nicht unsere
-- Normalisierung.
CREATE TABLE IF NOT EXISTS tag (
    id       INTEGER PRIMARY KEY,
    de       TEXT NOT NULL,
    en       TEXT NOT NULL,
    anzeige  TEXT NOT NULL DEFAULT '',
    anzeige_en TEXT NOT NULL DEFAULT '',
    haupt_id INTEGER REFERENCES tag(id) ON DELETE SET NULL,
    UNIQUE (de)
);

-- »herkunft« sagt, wer dieses Schlagwort vergeben hat:
--   'modell' – die Bilderkennung
--   'datei'  – aus der Datei gemessen oder gelesen (Monat, Jahr,
--              Kamera, farbig/schwarzweiß)
--   'hand'   – der Anwender selbst
--
-- Gebraucht wird das, weil eine erneute Verschlagwortung die alten
-- Schlagwörter des Modells wegräumen muss, aber nur die. Vorher stand
-- dort ein pauschales DELETE mit einer einzelnen Rettung für die
-- Zeit-Schlagwörter hinterher. Das ging zweimal schief: Beim großen
-- Lauf am 30.11.2026 verschwanden 3671 Farbschlagwörter, weil an sie
-- niemand gedacht hatte – und von Hand hinzugefügte hätte es ebenso
-- getroffen. Eine Liste von Sonderfällen wird bei jedem neuen
-- Schlagworttyp wieder unvollständig; die Herkunft bleibt richtig.
CREATE TABLE IF NOT EXISTS bild_tag (
    bild_id  INTEGER NOT NULL REFERENCES bild(id) ON DELETE CASCADE,
    tag_id   INTEGER NOT NULL REFERENCES tag(id)  ON DELETE CASCADE,
    herkunft TEXT NOT NULL DEFAULT 'modell',
    PRIMARY KEY (bild_id, tag_id)
);

-- Was ein Mensch an einem Bild von Hand weggenommen hat.
--
-- Ohne dieses Gedächtnis wäre die Handarbeit beim nächsten Durchlauf
-- weg: Zeit- und Kamera-Tags entstehen bei jedem Einlesen neu aus den
-- EXIF-Feldern, und eine erneute Verschlagwortung setzt die Tags des
-- Modells erneut. Ein Programm, das eine Korrektur stillschweigend
-- zurücknimmt, ist schlimmer als eines, das sie nicht anbietet.
CREATE TABLE IF NOT EXISTS bild_tag_entfernt (
    bild_id INTEGER NOT NULL REFERENCES bild(id) ON DELETE CASCADE,
    tag_id  INTEGER NOT NULL REFERENCES tag(id)  ON DELETE CASCADE,
    wann    TEXT NOT NULL,
    PRIMARY KEY (bild_id, tag_id)
);

-- Kategorien sind wie Tags gebaut, aber es gibt genau eine je Bild.
CREATE TABLE IF NOT EXISTS kategorie (
    id       INTEGER PRIMARY KEY,
    de       TEXT NOT NULL,
    en       TEXT NOT NULL,
    anzeige  TEXT NOT NULL DEFAULT '',
    anzeige_en TEXT NOT NULL DEFAULT '',
    haupt_id INTEGER REFERENCES kategorie(id) ON DELETE SET NULL,
    UNIQUE (de)
);

-- Ein eingereichter Stapel. Er läuft auf der Gegenseite bis zu 24
-- Stunden und überlebt dabei das Programm – deshalb steht er in der
-- Kartei und nicht im Arbeitsspeicher. Ohne das würde ein Neustart
-- dieselben Bilder ein zweites Mal einreichen und ein zweites Mal
-- bezahlen.
CREATE TABLE IF NOT EXISTS stapel (
    id        TEXT PRIMARY KEY,      -- Kennung der Gegenseite
    angelegt  TEXT NOT NULL,
    modell    TEXT NOT NULL,
    anzahl    INTEGER NOT NULL,
    zustand   TEXT NOT NULL,         -- offen | fertig | abgebrochen
    abgeholt  TEXT
);

CREATE TABLE IF NOT EXISTS stapel_posten (
    stapel_id TEXT    NOT NULL REFERENCES stapel(id) ON DELETE CASCADE,
    bild_id   INTEGER NOT NULL REFERENCES bild(id)   ON DELETE CASCADE,
    PRIMARY KEY (stapel_id, bild_id)
);

CREATE INDEX IF NOT EXISTS stapel_offen ON stapel(zustand);
CREATE INDEX IF NOT EXISTS stapel_posten_bild ON stapel_posten(bild_id);

-- Ordner, die der Anwender aufgenommen hat.
CREATE TABLE IF NOT EXISTS ordner (
    id              INTEGER PRIMARY KEY,
    pfad            TEXT NOT NULL UNIQUE,
    mit_unterordnern INTEGER NOT NULL DEFAULT 1,
    zuletzt_gelesen TEXT
);

CREATE INDEX IF NOT EXISTS fundort_bild   ON fundort(bild_id);
CREATE INDEX IF NOT EXISTS fundort_fehlt  ON fundort(fehlt_seit);
CREATE INDEX IF NOT EXISTS bild_finger    ON bild(groesse, kopf_hash);
CREATE INDEX IF NOT EXISTS bild_kategorie ON bild(kategorie_id);
CREATE INDEX IF NOT EXISTS bild_offen     ON bild(verschlagwortet);
CREATE INDEX IF NOT EXISTS tag_haupt      ON tag(haupt_id);

-- Volltext über die Beschreibungen. Tags sind strukturiert und werden
-- über den Verbund gesucht; freie Sätze brauchen etwas anderes.
CREATE VIRTUAL TABLE IF NOT EXISTS bild_text USING fts5(
    beschreibung_de, beschreibung_en, text_im_bild,
    content='bild', content_rowid='id', tokenize='unicode61'
);

CREATE TRIGGER IF NOT EXISTS bild_text_neu AFTER INSERT ON bild BEGIN
    INSERT INTO bild_text(rowid, beschreibung_de, beschreibung_en, text_im_bild)
    VALUES (new.id, new.beschreibung_de, new.beschreibung_en, new.text_im_bild);
END;

CREATE TRIGGER IF NOT EXISTS bild_text_weg AFTER DELETE ON bild BEGIN
    INSERT INTO bild_text(bild_text, rowid, beschreibung_de, beschreibung_en, text_im_bild)
    VALUES ('delete', old.id, old.beschreibung_de, old.beschreibung_en, old.text_im_bild);
END;

CREATE TRIGGER IF NOT EXISTS bild_text_neuer AFTER UPDATE ON bild BEGIN
    INSERT INTO bild_text(bild_text, rowid, beschreibung_de, beschreibung_en, text_im_bild)
    VALUES ('delete', old.id, old.beschreibung_de, old.beschreibung_en, old.text_im_bild);
    INSERT INTO bild_text(rowid, beschreibung_de, beschreibung_en, text_im_bild)
    VALUES (new.id, new.beschreibung_de, new.beschreibung_en, new.text_im_bild);
END;
"""


class KarteiZuNeu(RuntimeError):
    """Die Kartei stammt aus einer neueren Fassung des Programms."""


#: Monatsnamen in beiden Sprachen, nach Nummer. Fest eingetragen und
#: nicht aus `locale` geholt: Die Kartei soll auf jedem Rechner dieselben
#: Schlagwörter tragen, unabhängig davon, welche Spracheinstellung dort
#: gilt. Ein Archiv, das auf einem englischen System »november« und auf
#: einem deutschen »November« schreibt, wäre nicht durchsuchbar.
#: Monatsnamen in beiden Sprachen, groß geschrieben.
#:
#: Groß, weil es im Deutschen Substantive sind. Verglichen wird in der
#: Kartei ohnehin kleingeschrieben – die Schreibweise hier ist die, die
#: in der Oberfläche steht, und »juni« sieht dort nach Nachlässigkeit
#: aus.
MONATE = {
    1: ("Januar", "January"), 2: ("Februar", "February"),
    3: ("März", "March"), 4: ("April", "April"),
    5: ("Mai", "May"), 6: ("Juni", "June"),
    7: ("Juli", "July"), 8: ("August", "August"),
    9: ("September", "September"), 10: ("Oktober", "October"),
    11: ("November", "November"), 12: ("Dezember", "December"),
}


def zeit_tags(aufnahme_zeit: str) -> list[tuple[str, str]]:
    """Aus »2026-02-14 09:47:44« die Schlagwörter für Zeitsuchen.

    **Genau zwei: das Jahr und der Monat, getrennt.** Keine Kombination
    »februar 2026« – Stephans Entscheidung vom 29.11.2026, und sie ist
    richtig: Über zehn Jahre Archiv ergäbe das hundertzwanzig Einträge
    in der Schlagwortliste, die damit unbrauchbar würde. Getrennt sind
    es zwölf Monate und eine Handvoll Jahre, beide anklickbar.

    **Diese Schlagwörter kosten nichts.** Das Datum steht im EXIF; es
    muss niemand erraten und niemand bezahlen. Sie entstehen deshalb
    schon beim Einlesen und nicht erst beim Verschlagworten – wer
    gerade einen Ordner aufgenommen hat, kann sofort nach dem Jahr
    suchen.
    """
    if len(aufnahme_zeit) < 7:
        return []
    jahr, _, rest = aufnahme_zeit.partition("-")
    monat_zahl = rest[:2]
    if not jahr.isdigit() or not monat_zahl.isdigit():
        return []
    nummer = int(monat_zahl)
    if nummer not in MONATE:
        return []
    return [(jahr, jahr), MONATE[nummer]]


def kamera_tag(kamera: str) -> list[tuple[str, str]]:
    """Die Kamera als Schlagwort – unter dem Namen, den jemand sucht.

    Nicht der Modellcode aus der Datei: `fc7703` steht als
    »Drohnenaufnahme« in der Kartei, `ILCE-6600` als »Sony 6600«. Die
    Zuordnung samt Begründung liegt in `kameranamen`, damit sie an
    einer Stelle steht und nicht an jedem Leseweg einzeln.
    """
    if (namen := kameranamen.aus_gespeichertem(kamera)) is None:
        return []
    return [namen]


#: Wie Umlaute einsortiert werden. Pythons `sorted` stellt »Übergang«
#: hinter »Zaun«, weil es nach Unicode-Nummern vergleicht. Für eine
#: Liste, in der jemand ein Wort sucht, ist das falsch.
#:
#: Genommen wird die DIN-5007-1-Ordnung (ä wie a), nicht die
#: Telefonbuchvariante (ä wie ae): In einer Schlagwortliste sucht
#: niemand »Bär« unter »Bae«.
UMLAUTE = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss",
                         "Ä": "A", "Ö": "O", "Ü": "U",
                         "é": "e", "è": "e", "ê": "e", "á": "a", "à": "a",
                         "í": "i", "ó": "o", "ú": "u", "ñ": "n", "ç": "c"})


def anzeigespalte(tabellenname: str = "t") -> str:
    """Welche Spalte den Namen liefert – je nach eingestellter Sprache.

    Die Vergleichsspalten `de` und `en` sind kleingeschrieben, die
    Anzeigespalten halten die Schreibweise. Fehlt sie, wird auf die
    Vergleichsform zurückgefallen: Lieber kleingeschrieben als leer.

    Als SQL-Schnipsel und nicht als Python-Nachbearbeitung, weil
    danach sortiert und gruppiert wird – zweimal dieselbe Entscheidung
    an zwei Stellen liefe auseinander.
    """
    from . import sprache

    if sprache.ist_englisch():
        return (
            f"COALESCE(NULLIF({tabellenname}.anzeige_en, ''), {tabellenname}.en)"
        )
    return f"COALESCE(NULLIF({tabellenname}.anzeige, ''), {tabellenname}.de)"


def sortierschluessel(wort: str) -> tuple[str, str]:
    """Wonach ein Schlagwort in der Liste einsortiert wird.

    Zwei Teile: zuerst die entschärfte Form, damit »Bär« zwischen
    »Bahn« und »Baum« steht; dann das Wort selbst, damit »Bar« und
    »Bär« eine feste Reihenfolge untereinander haben und die Liste
    nicht bei jedem Aufbau springt.
    """
    klein = wort.casefold()
    return (klein.translate(UMLAUTE), klein)


def _jetzt() -> str:
    """Zeitstempel in UTC, als ISO-8601 mit Zeitzone.

    Ohne Zeitzone wäre nach einem Umzug in eine andere Zone nicht mehr
    feststellbar, was gemeint war - und ein Bildarchiv überlebt Umzüge.
    """
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Zahlen:
    """Was in der Kartei steht – für die Statuszeile."""

    bilder: int
    fundorte: int
    verschlagwortet: int
    offen: int
    fehlend: int
    tags: int
    kategorien: int


class Kartei:
    """Die geöffnete Kartei.

    Als Kontextmanager benutzen::

        with Kartei.oeffnen() as kartei:
            kartei.fundort_merken(befund)

    Wer sie von Hand öffnet, ruft am Ende `schliessen()` – siehe der
    Hinweis zu `WinError 32` im Modulkopf.
    """

    def __init__(self, verbindung: sqlite3.Connection, ort: Path) -> None:
        self.verbindung = verbindung
        self.ort = ort

    # -- Auf- und Zumachen ------------------------------------------------

    @classmethod
    def oeffnen(cls, ort: Path | None = None) -> "Kartei":
        """Die Kartei öffnen und bei Bedarf anlegen."""
        ziel = ort or pfade.kartei_datei()
        pfade.anlegen(ziel.parent)
        verbindung = sqlite3.connect(ziel, isolation_level=None)
        verbindung.row_factory = sqlite3.Row
        # WAL: Lesen und Schreiben behindern sich nicht. Bei einem Durchlauf
        # über zehntausend Bilder soll die Oberfläche weiter antworten.
        verbindung.execute("PRAGMA journal_mode = WAL")
        # NORMAL statt FULL: Bei WAL ist das auch nach einem Stromausfall
        # konsistent, nur die letzten Sekunden können fehlen. Das ist der
        # richtige Tausch - die Bilder selbst sind ja unberührt.
        verbindung.execute("PRAGMA synchronous = NORMAL")
        verbindung.execute("PRAGMA foreign_keys = ON")
        kartei = cls(verbindung, ziel)
        kartei._schema_sicherstellen()
        return kartei

    def _schema_sicherstellen(self) -> None:
        vorhanden = self.verbindung.execute("PRAGMA user_version").fetchone()[0]
        if vorhanden > SCHEMA_FASSUNG:
            self.verbindung.close()
            raise KarteiZuNeu(
                f"Diese Kartei wurde mit einer neueren Fassung angelegt "
                f"(Schema {vorhanden}, dieses Programm kann {SCHEMA_FASSUNG}).\n"
                "Bitte BILDERKartei aktualisieren."
            )
        self.verbindung.executescript(SCHEMA)
        if vorhanden < 2:
            self._auf_fassung_2()
        if vorhanden < 4:
            self._auf_fassung_4()
        if vorhanden < 5:
            self._auf_fassung_5()
        self.verbindung.execute(f"PRAGMA user_version = {SCHEMA_FASSUNG}")

    def _auf_fassung_2(self) -> None:
        """Die Spalte `anzeige` nachrüsten.

        `executescript(SCHEMA)` legt mit `IF NOT EXISTS` nur fehlende
        Tabellen an; eine neue Spalte in einer vorhandenen Tabelle
        erreicht es nicht. Eine Kartei aus Fassung 1 bekäme sie also
        nie – und der erste Zugriff auf `anzeige` scheiterte mit
        »no such column«, nachdem das Programm schon offen war.

        Für Begriffe von vorher wird die Vergleichsform übernommen.
        Mehr ist nicht zu holen: Die ursprüngliche Schreibweise wurde
        beim Anlegen verworfen. Die Kameranamen holt
        `werkzeuge/kameras_nachziehen.py` zurück, weil sie in
        `kameranamen.KLARNAMEN` nachlesbar sind.
        """
        for tabelle in ("tag", "kategorie"):
            spalten = {
                r[1]
                for r in self.verbindung.execute(f"PRAGMA table_info({tabelle})")
            }
            if "anzeige" not in spalten:
                self.verbindung.execute(
                    f"ALTER TABLE {tabelle} ADD COLUMN "  # noqa: S608
                    "anzeige TEXT NOT NULL DEFAULT ''"
                )
            self.verbindung.execute(
                f"UPDATE {tabelle} SET anzeige = de WHERE anzeige = ''"  # noqa: S608
            )
        self.verbindung.commit()

    def _auf_fassung_4(self) -> None:
        """Die Spalte `herkunft` nachrüsten.

        Bestehende Zuordnungen gelten als vom Modell vergeben – das
        ist die Vorgabe und für die allermeisten richtig. Die aus der
        Datei gelesenen werden gleich danach erkannt: Monate, Jahre,
        Kameranamen und die beiden Farbschlagwörter stehen fest, und
        ohne diese Zuordnung wären sie beim nächsten Lauf wieder weg.
        """
        spalten = {r[1] for r in self.verbindung.execute("PRAGMA table_info(bild_tag)")}
        if "herkunft" not in spalten:
            self.verbindung.execute(
                "ALTER TABLE bild_tag ADD COLUMN herkunft TEXT NOT NULL "
                "DEFAULT 'modell'"
            )
        aus_datei = [de for de, _ in MONATE.values()]
        aus_datei += ["farbig", "schwarzweiß"]
        platzhalter = ",".join("?" * len(aus_datei))
        self.verbindung.execute(
            f"UPDATE bild_tag SET herkunft = 'datei' WHERE tag_id IN "  # noqa: S608
            f"(SELECT id FROM tag WHERE de IN ({platzhalter}) "
            "   OR (LENGTH(de) = 4 AND de GLOB '[12][0-9][0-9][0-9]'))",
            [w.casefold() for w in aus_datei],
        )
        # Die Kameranamen kennt nur kameranamen.KLARNAMEN.
        namen = {de.casefold() for de, _ in kameranamen.KLARNAMEN.values()}
        if namen:
            platzhalter = ",".join("?" * len(namen))
            self.verbindung.execute(
                f"UPDATE bild_tag SET herkunft = 'datei' WHERE tag_id IN "  # noqa: S608
                f"(SELECT id FROM tag WHERE de IN ({platzhalter}))",
                list(namen),
            )
        self.verbindung.commit()

    def _auf_fassung_5(self) -> None:
        """Die Spalte `anzeige_en` nachrüsten.

        `anzeige` hielt bisher nur die deutsche Schreibweise. Für eine
        englische Oberfläche braucht es dieselbe Angabe auf der
        anderen Seite: Die Vergleichsspalte `en` ist
        kleingeschrieben, im Englischen werden Monatsnamen aber groß
        geschrieben – »January«, nicht »january«.

        Übernommen wird zunächst die Vergleichsform; Monate und
        Kameranamen bekommen danach ihre richtige Schreibweise, weil
        sie als Tabelle vorliegen.
        """
        for tabelle in ("tag", "kategorie"):
            spalten = {
                r[1]
                for r in self.verbindung.execute(f"PRAGMA table_info({tabelle})")
            }
            if "anzeige_en" not in spalten:
                self.verbindung.execute(
                    f"ALTER TABLE {tabelle} ADD COLUMN "  # noqa: S608
                    "anzeige_en TEXT NOT NULL DEFAULT ''"
                )
            self.verbindung.execute(
                f"UPDATE {tabelle} SET anzeige_en = en "  # noqa: S608
                "WHERE anzeige_en = ''"
            )
        for _nr, (de, en) in MONATE.items():
            self.verbindung.execute(
                "UPDATE tag SET anzeige_en = ? WHERE de = ?", (en, de.casefold())
            )
        for de, en in kameranamen.KLARNAMEN.values():
            self.verbindung.execute(
                "UPDATE tag SET anzeige_en = ? WHERE de = ?", (en, de.casefold())
            )
        self.verbindung.commit()

    def schliessen(self) -> None:
        """Alles zumachen. Mehrfach aufrufbar."""
        try:
            # Das Schreibprotokoll in die Hauptdatei falten, damit eine
            # Sicherung oder ein Kopieren danach alles enthält.
            self.verbindung.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except sqlite3.Error:
            # Schon geschlossen oder keine Schreibrechte. Kein Grund,
            # das Schließen selbst scheitern zu lassen.
            pass
        self.verbindung.close()

    def __enter__(self) -> "Kartei":
        return self

    def __exit__(self, *_ausnahme: object) -> None:
        self.schliessen()

    # -- Bilder und Fundorte ----------------------------------------------

    def bild_id_fuer(self, groesse: int, kopf_hash: str) -> int | None:
        """Ob dieser Inhalt schon bekannt ist – unabhängig vom Pfad.

        Gesucht wird in beiden Tabellen: `bild` für den eigenen
        Fingerabdruck, `weiterer_abdruck` für die zweite Datei eines
        zusammengeführten Fotos. Ohne den zweiten Blick entstünde eine
        einmal zusammengeführte Rohdatei beim nächsten Durchlauf
        wieder als eigenes Bild – und das Zusammenführen wäre eine
        Arbeit, die sich selbst rückgängig macht.
        """
        zeile = self.verbindung.execute(
            "SELECT id FROM bild WHERE groesse = ? AND kopf_hash = ?",
            (groesse, kopf_hash),
        ).fetchone()
        if zeile is not None:
            return int(zeile["id"])
        zeile = self.verbindung.execute(
            "SELECT bild_id FROM weiterer_abdruck WHERE groesse = ? AND kopf_hash = ?",
            (groesse, kopf_hash),
        ).fetchone()
        return int(zeile["bild_id"]) if zeile else None

    def zusammenfuehren(self, behalten: int, aufgeben: int) -> bool:
        """Zwei Einträge zu einem Foto machen.

        Die Dateien von `aufgeben` werden Fundorte von `behalten`, sein
        Fingerabdruck wandert nach `weiterer_abdruck`, dann fällt der
        Eintrag weg.

        **Schlagwörter und Kategorie werden übernommen, nicht
        verworfen** – sie sind bezahlt. Wo beide etwas haben, gewinnt
        `behalten`; die Schlagwörter des anderen kommen hinzu, weil
        zwei Beschreibungen desselben Fotos sich eher ergänzen als
        widersprechen.
        """
        if behalten == aufgeben:
            return False
        with self.verbindung:
            abdruck = self.verbindung.execute(
                "SELECT groesse, kopf_hash FROM bild WHERE id = ?", (aufgeben,)
            ).fetchone()
            if abdruck is None:
                return False
            self.verbindung.execute(
                "UPDATE OR IGNORE fundort SET bild_id = ? WHERE bild_id = ?",
                (behalten, aufgeben),
            )
            self.verbindung.execute(
                "INSERT OR IGNORE INTO bild_tag (bild_id, tag_id, herkunft) "
                "SELECT ?, tag_id, herkunft FROM bild_tag WHERE bild_id = ?",
                (behalten, aufgeben),
            )
            # Zwei Beschreibungen desselben Fotos ergänzen sich – bei
            # »farbig« und »schwarzweiß« aber nicht: Die Rohdatei kann
            # farbig sein und das daraus entwickelte JPEG schwarzweiß,
            # und beides stimmt für die jeweilige Datei. Nach dem
            # Zusammenführen ist es ein Foto und kann nicht beides
            # sein. Es gilt, was am behaltenen Bild steht – das ist
            # die Fassung, die der Anwender ansieht.
            #
            # Aufgefallen an 14 Bildern, die nach dem Zusammenführen
            # beide Schlagwörter trugen.
            eigene = {
                r[0]
                for r in self.verbindung.execute(
                    "SELECT t.de FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id "
                    "WHERE bt.bild_id = ? AND t.de IN ('farbig', ?)",
                    (behalten, "schwarzweiß".casefold()),
                )
            }
            if len(eigene) > 1:
                # Beide am behaltenen Bild heißt: Das zweite kam eben
                # erst mit. Welches, verrät die Reihenfolge nicht -
                # also das nehmen, das vorher schon dort stand.
                vorher = self.verbindung.execute(
                    "SELECT t.de FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id "
                    "WHERE bt.bild_id = ? AND t.de IN ('farbig', ?)",
                    (aufgeben, "schwarzweiß".casefold()),
                ).fetchall()
                for (name,) in vorher:
                    self.verbindung.execute(
                        "DELETE FROM bild_tag WHERE bild_id = ? AND tag_id = "
                        "(SELECT id FROM tag WHERE de = ?)",
                        (behalten, name),
                    )
            # Nur füllen, was noch leer ist – was am behaltenen Bild
            # steht, ist die Auskunft, die der Anwender schon gesehen
            # hat.
            self.verbindung.execute(
                """
                UPDATE bild SET
                    kategorie_id = COALESCE(kategorie_id,
                        (SELECT kategorie_id FROM bild WHERE id = :weg)),
                    beschreibung_de = CASE WHEN beschreibung_de IS NULL
                        OR beschreibung_de = '' THEN
                        (SELECT beschreibung_de FROM bild WHERE id = :weg)
                        ELSE beschreibung_de END,
                    beschreibung_en = CASE WHEN beschreibung_en IS NULL
                        OR beschreibung_en = '' THEN
                        (SELECT beschreibung_en FROM bild WHERE id = :weg)
                        ELSE beschreibung_en END,
                    aufnahme_zeit = CASE WHEN aufnahme_zeit IS NULL
                        OR aufnahme_zeit = '' THEN
                        (SELECT aufnahme_zeit FROM bild WHERE id = :weg)
                        ELSE aufnahme_zeit END,
                    kamera = CASE WHEN kamera IS NULL OR kamera = '' THEN
                        (SELECT kamera FROM bild WHERE id = :weg)
                        ELSE kamera END,
                    verschlagwortet = COALESCE(verschlagwortet,
                        (SELECT verschlagwortet FROM bild WHERE id = :weg))
                WHERE id = :bleibt
                """,
                {"weg": aufgeben, "bleibt": behalten},
            )
            self.verbindung.execute(
                "INSERT OR IGNORE INTO weiterer_abdruck (groesse, kopf_hash, bild_id) "
                "VALUES (?, ?, ?)",
                (abdruck["groesse"], abdruck["kopf_hash"], behalten),
            )
            # Die Abdrücke, die am aufgegebenen Bild hingen, mit
            # umhängen - sonst zerfällt eine Dreiergruppe beim
            # nächsten Durchlauf wieder.
            self.verbindung.execute(
                "UPDATE OR IGNORE weiterer_abdruck SET bild_id = ? WHERE bild_id = ?",
                (behalten, aufgeben),
            )
            self.verbindung.execute("DELETE FROM bild WHERE id = ?", (aufgeben,))
        return True

    def fundort_merken(self, befund: Befund) -> tuple[int, bool]:
        """Einen Fund in die Kartei schreiben.

        Gibt die Bildkennung zurück und ob das Bild **neu** ist – also noch
        verschlagwortet werden muss. Dasselbe Bild an einem zweiten Ort
        liefert `False`: Es bekommt einen Fundort dazu, aber keine zweite
        Verschlagwortung.

        Ein Fundort, der schon bekannt ist, wird aufgefrischt statt
        verdoppelt; `fehlt_seit` wird dabei gelöscht, denn die Datei ist
        offensichtlich wieder da.
        """
        jetzt = _jetzt()
        bild_id = self.bild_id_fuer(befund.groesse, befund.kopf_hash)
        neu = bild_id is None
        if neu:
            zeiger = self.verbindung.execute(
                "INSERT INTO bild (groesse, kopf_hash, dateityp, ist_roh, "
                "  aufnahme_zeit, kamera) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    befund.groesse,
                    befund.kopf_hash,
                    befund.typ,
                    int(befund.ist_roh),
                    befund.aufnahme_zeit or None,
                    befund.kamera or None,
                ),
            )
            bild_id = int(zeiger.lastrowid)
            # Jahr und Monat sofort als Schlagwörter – sie stehen in der
            # Datei und kosten nichts. So lässt sich nach Zeit suchen,
            # bevor irgendetwas verschlagwortet (und bezahlt) wurde.
            self._tags_setzen(
                bild_id,
                zeit_tags(befund.aufnahme_zeit) + kamera_tag(befund.kamera),
                herkunft="datei",
            )

        else:
            # Ein schon bekanntes Bild: Aufnahmezeit nachtragen, falls sie
            # fehlt. Karteien, die vor dieser Erweiterung entstanden sind,
            # bekommen ihre Zeit-Schlagwörter so beim nächsten Durchsehen –
            # ohne dass jemand von vorn anfangen muss.
            if befund.aufnahme_zeit:
                zeile = self.verbindung.execute(
                    "SELECT aufnahme_zeit FROM bild WHERE id = ?", (bild_id,)
                ).fetchone()
                if zeile and not zeile["aufnahme_zeit"]:
                    self.verbindung.execute(
                        "UPDATE bild SET aufnahme_zeit = ?, kamera = COALESCE(kamera, ?) "
                        "WHERE id = ?",
                        (befund.aufnahme_zeit, befund.kamera or None, bild_id),
                    )
                    self._tags_setzen(
                        bild_id,
                        zeit_tags(befund.aufnahme_zeit)
                        + kamera_tag(befund.kamera),
                        herkunft="datei",
                    )

        self.verbindung.execute(
            "INSERT INTO fundort (bild_id, pfad, endung_passt, zuerst_gesehen, zuletzt_gesehen) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(pfad) DO UPDATE SET "
            "  bild_id = excluded.bild_id, "
            "  endung_passt = excluded.endung_passt, "
            "  zuletzt_gesehen = excluded.zuletzt_gesehen, "
            "  fehlt_seit = NULL",
            (bild_id, str(befund.pfad), int(befund.endung_passt), jetzt, jetzt),
        )
        return int(bild_id), neu

    def als_fehlend_merken(self, pfad: Path) -> None:
        """Eine Datei, die an ihrem Platz nicht mehr liegt.

        Gelöscht wird nichts. Ein abgezogener USB-Stick sieht genauso aus
        wie ein gelöschtes Bild, und Tags wegzuwerfen, weil eine Platte
        gerade nicht angesteckt ist, wäre nicht zu reparieren.
        """
        self.verbindung.execute(
            "UPDATE fundort SET fehlt_seit = COALESCE(fehlt_seit, ?) WHERE pfad = ?",
            (_jetzt(), str(pfad)),
        )

    def pfade_von(self, bild_id: int) -> list[Path]:
        """Alle Orte, an denen dieses Bild liegt – vorhandene zuerst."""
        return [
            Path(z["pfad"])
            for z in self.verbindung.execute(
                "SELECT pfad FROM fundort WHERE bild_id = ? "
                "ORDER BY fehlt_seit IS NOT NULL, pfad",
                (bild_id,),
            )
        ]

    def offene_bilder(self, grenze: int | None = None) -> list[sqlite3.Row]:
        """Bilder ohne Verschlagwortung, mit einem vorhandenen Fundort.

        Ohne Fundort nützt die schönste Verschlagwortung nichts - das Bild
        wäre nicht zu lesen. Und ein Bild, dessen einzige Kopie auf einer
        abgezogenen Platte liegt, soll den Lauf nicht mit Lesefehlern
        füllen.

        **Bilder in einem laufenden Stapel bleiben draußen.** Sonst würden
        sie ein zweites Mal eingereicht und ein zweites Mal bezahlt,
        während der erste Stapel noch arbeitet.
        """
        sql = (
            "SELECT b.id, b.ist_roh, b.dateityp, "
            "  (SELECT f.pfad FROM fundort f "
            "    WHERE f.bild_id = b.id AND f.fehlt_seit IS NULL "
            "    ORDER BY f.id LIMIT 1) AS pfad "
            "FROM bild b "
            "WHERE b.verschlagwortet IS NULL "
            "  AND pfad IS NOT NULL "
            "  AND b.id NOT IN ("
            "    SELECT p.bild_id FROM stapel_posten p "
            "    JOIN stapel s ON s.id = p.stapel_id WHERE s.zustand = 'offen') "
            "ORDER BY b.id"
        )
        if grenze is not None:
            sql += f" LIMIT {int(grenze)}"
        return list(self.verbindung.execute(sql))

    # -- Stapel ------------------------------------------------------------

    def stapel_merken(
        self, kennung: str, bild_ids: list[int], modell: str
    ) -> None:
        """Einen eingereichten Stapel festhalten.

        In einem Vorgang: Entweder steht der Stapel mit allen seinen
        Posten da, oder gar nicht. Ein halb vermerkter Stapel wäre die
        schlimmste Variante – ein Teil der Bilder gälte als eingereicht,
        der Rest würde erneut geschickt.
        """
        with self.verbindung:
            self.verbindung.execute("BEGIN")
            self.verbindung.execute(
                "INSERT INTO stapel (id, angelegt, modell, anzahl, zustand) "
                "VALUES (?, ?, ?, ?, 'offen')",
                (kennung, _jetzt(), modell, len(bild_ids)),
            )
            self.verbindung.executemany(
                "INSERT OR IGNORE INTO stapel_posten (stapel_id, bild_id) VALUES (?, ?)",
                [(kennung, bild_id) for bild_id in bild_ids],
            )

    def offene_stapel(self) -> list[sqlite3.Row]:
        """Stapel, deren Ergebnis noch aussteht."""
        return list(
            self.verbindung.execute(
                "SELECT * FROM stapel WHERE zustand = 'offen' ORDER BY angelegt"
            )
        )

    def stapel_abschliessen(self, kennung: str, zustand: str = "fertig") -> None:
        if zustand not in ("fertig", "abgebrochen"):
            raise ValueError(f"Unbekannter Zustand: {zustand!r}")
        self.verbindung.execute(
            "UPDATE stapel SET zustand = ?, abgeholt = ? WHERE id = ?",
            (zustand, _jetzt(), kennung),
        )

    def stapel_bilder(self, kennung: str) -> dict[int, sqlite3.Row]:
        """Die Bilder eines Stapels, nach Kennung greifbar."""
        return {
            z["id"]: z
            for z in self.verbindung.execute(
                "SELECT b.id, b.ist_roh, b.dateityp FROM stapel_posten p "
                "JOIN bild b ON b.id = p.bild_id WHERE p.stapel_id = ?",
                (kennung,),
            )
        }

    # -- Schlagwörter ------------------------------------------------------

    def _begriff_id(self, tabelle: str, de: str, en: str) -> int:
        """Ein Schlagwort oder eine Kategorie holen oder anlegen.

        Verglichen wird über die deutsche Form in Kleinschreibung. Claude
        liefert zwar kleingeschrieben, aber darauf allein sollte sich eine
        Datenbank nicht verlassen - sonst stehen »Berge« und »berge« als
        zwei Begriffe nebeneinander.
        """
        schluessel = de.strip().casefold()
        if not schluessel:
            raise ValueError("Ein Schlagwort ohne deutsche Form gibt es nicht")
        zeile = self.verbindung.execute(
            f"SELECT id, anzeige, anzeige_en FROM {tabelle} WHERE de = ?",  # noqa: S608
            (schluessel,),
        ).fetchone()
        if zeile:
            # Die erste nicht-triviale Schreibweise gewinnt: Stand dort
            # bisher nur die kleingeschriebene Vergleichsform, darf
            # »Sony 6600« sie ersetzen. Umgekehrt nicht - sonst macht
            # ein späterer Aufruf mit kleingeschriebenem Begriff die
            # gute Schreibweise wieder kaputt.
            if zeile["anzeige"] in ("", schluessel) and de.strip() != schluessel:
                self.verbindung.execute(
                    f"UPDATE {tabelle} SET anzeige = ? WHERE id = ?",  # noqa: S608
                    (de.strip(), int(zeile["id"])),
                )
            en_schluessel = en.strip().casefold()
            if (
                zeile["anzeige_en"] in ("", en_schluessel)
                and en.strip() != en_schluessel
            ):
                self.verbindung.execute(
                    f"UPDATE {tabelle} SET anzeige_en = ? WHERE id = ?",  # noqa: S608
                    (en.strip(), int(zeile["id"])),
                )
            return int(zeile["id"])
        zeiger = self.verbindung.execute(
            f"INSERT INTO {tabelle} (de, en, anzeige, anzeige_en) "  # noqa: S608
            "VALUES (?, ?, ?, ?)",
            (schluessel, en.strip().casefold(), de.strip(), en.strip()),
        )
        return int(zeiger.lastrowid)

    def _hauptform(self, tabelle: str, begriff_id: int) -> int:
        """Der Kette von Zusammenlegungen bis zur Hauptform folgen.

        Mit Deckel: Ein Ring (A zeigt auf B, B auf A) würde sonst ewig
        laufen. Entstehen kann er durch zwei Zusammenlegungen in falscher
        Reihenfolge; das ist unwahrscheinlich, aber eine Endlosschleife in
        einem Suchvorgang sieht wie ein abgestürztes Programm aus.
        """
        gesehen = {begriff_id}
        aktuell = begriff_id
        for _ in range(16):
            zeile = self.verbindung.execute(
                f"SELECT haupt_id FROM {tabelle} WHERE id = ?", (aktuell,)  # noqa: S608
            ).fetchone()
            if zeile is None or zeile["haupt_id"] is None:
                return aktuell
            aktuell = int(zeile["haupt_id"])
            if aktuell in gesehen:
                return begriff_id
            gesehen.add(aktuell)
        return aktuell

    def zusammenlegen(self, tabelle: str, von_de: str, auf_de: str) -> int:
        """Zwei Schlagwörter zu einem machen, ohne eines zu verlieren.

        »gebirge« wird zu »berg«, aber »gebirge« bleibt als Verweis
        stehen: Wer danach sucht, soll weiter fündig werden, und wer die
        Zusammenlegung rückgängig machen will, braucht den alten Begriff.

        **Bestehende Zuordnungen wandern mit.** Das war im ersten Entwurf
        nicht so, und die Funktion trug damit einen Namen, den sie nicht
        einlöste: Sie legte nur *künftige* Verschlagwortungen zusammen,
        während die vorhandenen Bilder am alten Begriff hängen blieben.
        Bei einem Archiv, das längst verschlagwortet ist – also im
        eigentlichen Anwendungsfall – bewirkte sie damit gar nichts.

        Gibt zurück, wie viele Bilder umgehängt wurden.
        """
        if tabelle not in ("tag", "kategorie"):
            raise ValueError(f"Unbekannte Tabelle: {tabelle!r}")
        von = self._begriff_id(tabelle, von_de, von_de)
        auf = self._hauptform(tabelle, self._begriff_id(tabelle, auf_de, auf_de))
        if von == auf:
            return 0

        with self.verbindung:
            self.verbindung.execute("BEGIN")
            self.verbindung.execute(
                f"UPDATE {tabelle} SET haupt_id = ? WHERE id = ?",  # noqa: S608
                (auf, von),
            )
            if tabelle == "tag":
                # Bilder, die beide Begriffe tragen, bekämen sonst denselben
                # Eintrag zweimal - deshalb erst die Dubletten wegräumen,
                # dann umhängen.
                self.verbindung.execute(
                    "DELETE FROM bild_tag WHERE tag_id = ? AND bild_id IN "
                    "(SELECT bild_id FROM bild_tag WHERE tag_id = ?)",
                    (von, auf),
                )
                zeiger = self.verbindung.execute(
                    "UPDATE bild_tag SET tag_id = ? WHERE tag_id = ?", (auf, von)
                )
            else:
                zeiger = self.verbindung.execute(
                    "UPDATE bild SET kategorie_id = ? WHERE kategorie_id = ?",
                    (auf, von),
                )
            # Was auf den alten Begriff zeigte, zeigt jetzt auf denselben
            # neuen - sonst entstünde eine Kette, die bei jeder Suche
            # entlanggelaufen werden müsste.
            self.verbindung.execute(
                f"UPDATE {tabelle} SET haupt_id = ? WHERE haupt_id = ?",  # noqa: S608
                (auf, von),
            )
            return zeiger.rowcount or 0

    def alle_tags(self) -> list[sqlite3.Row]:
        """Alle Hauptformen mit ihrer Häufigkeit – Grundlage fürs Aufräumen.

        Aliasse bleiben draußen: Sie sind schon zusammengelegt, und sie
        erneut zur Prüfung zu schicken würde Vorschläge erzeugen, die
        nichts bewirken.
        """
        return list(
            self.verbindung.execute(
                "SELECT t.id, t.de, t.en, COUNT(bt.bild_id) AS anzahl "
                "FROM tag t LEFT JOIN bild_tag bt ON bt.tag_id = t.id "
                "WHERE t.haupt_id IS NULL "
                "GROUP BY t.id ORDER BY anzahl DESC, t.de"
            )
        )

    def _tags_setzen(
        self, bild_id: int, tags: list[tuple[str, str]], herkunft: str = "modell"
    ) -> None:
        """Schlagwörter zuordnen, jeweils an ihrer Hauptform.

        `herkunft` hält fest, wer das Schlagwort vergeben hat – davon
        hängt ab, ob eine erneute Verschlagwortung es wegräumen darf.
        """
        if herkunft not in ("modell", "datei", "hand"):
            raise ValueError(f"Unbekannte Herkunft: {herkunft!r}")
        for de, en in tags:
            if not de.strip():
                continue
            tag_id = self._hauptform("tag", self._begriff_id("tag", de, en))
            # Was von Hand weggenommen wurde, kommt nicht zurück - auch
            # nicht, wenn das Modell es erneut vorschlägt oder die
            # EXIF-Felder es erneut hergeben.
            gesperrt = self.verbindung.execute(
                "SELECT 1 FROM bild_tag_entfernt WHERE bild_id = ? AND tag_id = ?",
                (bild_id, tag_id),
            ).fetchone()
            if gesperrt:
                continue
            self.verbindung.execute(
                "INSERT OR IGNORE INTO bild_tag (bild_id, tag_id, herkunft) "
                "VALUES (?, ?, ?)",
                (bild_id, tag_id, herkunft),
            )
            # Eine schon vorhandene Zuordnung behält ihre Herkunft -
            # außer sie rückt auf: Was der Anwender selbst vergibt,
            # darf eine spätere Verschlagwortung nicht mehr wegräumen.
            if herkunft != "modell":
                self.verbindung.execute(
                    "UPDATE bild_tag SET herkunft = ? WHERE bild_id = ? "
                    "AND tag_id = ? AND herkunft = 'modell'",
                    (herkunft, bild_id, tag_id),
                )

    def farb_tag_setzen(self, bild_id: int, unbunt: bool | None) -> bool:
        """»farbig« oder »schwarzweiß« an das Bild hängen.

        Bei `None` geschieht nichts: Ein Bild, dessen Farbigkeit sich
        nicht messen ließ, bekommt lieber kein Schlagwort als ein
        geratenes.

        **Das jeweils andere wird vorher weggenommen.** Sonst trüge
        ein Bild nach einer Neubewertung beide – und beide sind nie
        zugleich wahr. Von Hand entfernte Schlagwörter bleiben
        entfernt, darum geht es über `_tags_setzen`.
        """
        if unbunt is None:
            return False
        richtig = ("schwarzweiß", "black and white") if unbunt else ("farbig", "colour")
        falsch = ("farbig", "colour") if unbunt else ("schwarzweiß", "black and white")
        with self.verbindung:
            alt = self.verbindung.execute(
                "SELECT id FROM tag WHERE de = ?", (falsch[0],)
            ).fetchone()
            if alt is not None:
                self.verbindung.execute(
                    "DELETE FROM bild_tag WHERE bild_id = ? AND tag_id = ?",
                    (bild_id, int(alt["id"])),
                )
            self._tags_setzen(bild_id, [richtig], herkunft="datei")
        return True

    def tag_hinzufuegen(self, bild_id: int, de: str, en: str = "") -> bool:
        """Ein Schlagwort von Hand an ein Bild hängen.

        `True`, wenn es neu dazukam; `False`, wenn das Bild es schon
        trug. Gibt es den Begriff in der Kartei noch nicht, entsteht er
        – mit der Schreibweise, die eingetippt wurde.

        Ohne englische Form wird die deutsche übernommen. Das ist
        ehrlicher als eine geratene Übersetzung: Ein falsches englisches
        Schlagwort fällt niemandem auf, der deutsch sucht, und
        verfälscht die Kartei still.

        **Eine Hinzufügung hebt ein früheres Entfernen auf.** Sonst
        stünde das Schlagwort da und wäre beim nächsten Durchlauf
        wieder weg, weil die Sperre noch gilt.
        """
        if not de.strip():
            return False
        with self.verbindung:
            tag_id = self._hauptform("tag", self._begriff_id("tag", de, en or de))
            self.verbindung.execute(
                "DELETE FROM bild_tag_entfernt WHERE bild_id = ? AND tag_id = ?",
                (bild_id, tag_id),
            )
            zeiger = self.verbindung.execute(
                "INSERT OR IGNORE INTO bild_tag (bild_id, tag_id, herkunft) "
                "VALUES (?, ?, 'hand')",
                (bild_id, tag_id),
            )
            # Hat das Modell dasselbe Schlagwort schon vergeben, rückt
            # es jetzt auf »hand« auf: Der Anwender hat es bestätigt,
            # und eine erneute Verschlagwortung soll es nicht mehr
            # wegräumen.
            self.verbindung.execute(
                "UPDATE bild_tag SET herkunft = 'hand' WHERE bild_id = ? "
                "AND tag_id = ?",
                (bild_id, tag_id),
            )
            return bool(zeiger.rowcount)

    def tag_entfernen(self, bild_id: int, de: str) -> bool:
        """Ein Schlagwort von diesem Bild wegnehmen.

        **Nur von diesem Bild.** Der Begriff selbst bleibt in der
        Kartei und an allen anderen Bildern – das ist die harmlose der
        beiden möglichen Bedeutungen und die, die sich zurücknehmen
        lässt. Wer ein Schlagwort überall loswerden will, legt es über
        `zusammenlegen()` auf ein anderes.

        Vermerkt wird die Wegnahme in `bild_tag_entfernt`, damit kein
        späterer Durchlauf sie zurücknimmt.
        """
        schluessel = de.strip().casefold()
        if not schluessel:
            return False
        zeile = self.verbindung.execute(
            "SELECT t.id FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id "
            "WHERE bt.bild_id = ? AND (t.de = ? OR LOWER(t.anzeige) = ?)",
            (bild_id, schluessel, schluessel),
        ).fetchone()
        if zeile is None:
            return False
        tag_id = int(zeile["id"])
        with self.verbindung:
            self.verbindung.execute(
                "DELETE FROM bild_tag WHERE bild_id = ? AND tag_id = ?",
                (bild_id, tag_id),
            )
            self.verbindung.execute(
                "INSERT OR REPLACE INTO bild_tag_entfernt "
                "(bild_id, tag_id, wann) VALUES (?, ?, ?)",
                (bild_id, tag_id, _jetzt()),
            )
        return True

    def entfernte_tags(self, bild_id: int) -> list[str]:
        """Welche Schlagwörter an diesem Bild von Hand weggenommen wurden."""
        return [
            r[0]
            for r in self.verbindung.execute(
                f"SELECT {anzeigespalte()} FROM bild_tag_entfernt e "  # noqa: S608
                "JOIN tag t ON t.id = e.tag_id WHERE e.bild_id = ? ORDER BY t.de",
                (bild_id,),
            )
        ]

    def verschlagwortung_schreiben(
        self,
        bild_id: int,
        kategorie: tuple[str, str],
        tags: list[tuple[str, str]],
        beschreibung_de: str = "",
        beschreibung_en: str = "",
        enthaelt_personen: bool | None = None,
        text_im_bild: str | None = None,
        modell: str = "",
    ) -> None:
        """Das Ergebnis eines Durchgangs ablegen.

        Alles in einem Vorgang: Entweder steht die Verschlagwortung
        vollständig da, oder gar nicht. Ein Bild mit Kategorie, aber ohne
        Tags sähe aus wie ein Bild, das Claude nichts eingefallen ist - und
        würde nie wieder angefasst.
        """
        with self.verbindung:  # öffnet eine Transaktion, schließt sie sauber
            self.verbindung.execute("BEGIN")
            kategorie_id = self._hauptform(
                "kategorie", self._begriff_id("kategorie", *kategorie)
            )
            self.verbindung.execute(
                "UPDATE bild SET kategorie_id = ?, beschreibung_de = ?, "
                "  beschreibung_en = ?, enthaelt_personen = ?, text_im_bild = ?, "
                "  verschlagwortet = ?, modell = ? "
                "WHERE id = ?",
                (
                    kategorie_id,
                    beschreibung_de,
                    beschreibung_en,
                    None if enthaelt_personen is None else int(enthaelt_personen),
                    text_im_bild,
                    _jetzt(),
                    modell,
                    bild_id,
                ),
            )
            # Nur die alten Schlagwörter des Modells. Was aus der
            # Datei stammt oder von Hand kam, bleibt stehen – früher
            # löschte diese Zeile alles und holte danach die
            # Zeit-Schlagwörter einzeln zurück. Die Farbschlagwörter
            # fielen dabei durch, 3671 Stück beim Lauf am 30.11.2026.
            self.verbindung.execute(
                "DELETE FROM bild_tag WHERE bild_id = ? AND herkunft = 'modell'",
                (bild_id,),
            )
            # Schlagwörter des Modells klein, auch wenn es groß
            # geliefert hat. Der Systemprompt verlangt Kleinschreibung,
            # aber verlassen sollte man sich darauf nicht: In der
            # Stichprobe kamen 28 großgeschriebene zurück, und in der
            # Liste stand dann »Wald« neben »wiese«. Verglichen wird
            # ohnehin kleingeschrieben – es ging nur um die Anzeige.
            #
            # Von Hand eingetippte Schlagwörter behalten ihre
            # Schreibweise; die gehen über tag_hinzufuegen.
            self._tags_setzen(bild_id, [(de.lower(), en.lower()) for de, en in tags])
            # Zeit und Kamera noch einmal nachziehen: Bei einem Bild,
            # das vor dieser Erweiterung in die Kartei kam, fehlen sie
            # sonst. Sie stehen als »datei« da und werden vom Löschen
            # oben nicht mehr berührt.
            zeile = self.verbindung.execute(
                "SELECT aufnahme_zeit, kamera FROM bild WHERE id = ?", (bild_id,)
            ).fetchone()
            if zeile:
                self._tags_setzen(
                    bild_id,
                    zeit_tags(zeile["aufnahme_zeit"] or "")
                    + kamera_tag(zeile["kamera"] or ""),
                    herkunft="datei",
                )

    # -- Suchen ------------------------------------------------------------

    def suchen(self, ausdruck: str, grenze: int = 500) -> list[sqlite3.Row]:
        """Über Schlagwörter, Kategorie und Beschreibung suchen.

        Ein Suchwort trifft ein Bild, wenn es in einem Schlagwort steckt,
        in der Kategorie oder in einem der Beschreibungstexte - in beiden
        Sprachen. Wer »mountain« eingibt, findet dieselben Bilder wie bei
        »berge«; das ist der ganze Sinn der zweisprachigen Tagpaare.
        """
        wort = ausdruck.strip().casefold()
        if not wort:
            return []
        muster = f"%{wort}%"
        return list(
            self.verbindung.execute(
                "SELECT DISTINCT b.id, b.dateityp, b.ist_roh, b.beschreibung_de, "
                f"  {anzeigespalte('k')} AS kategorie_de, k.en AS kategorie_en, "  # noqa: S608
                "  (SELECT f.pfad FROM fundort f WHERE f.bild_id = b.id "
                "    ORDER BY f.fehlt_seit IS NOT NULL, f.id LIMIT 1) AS pfad, "
                "  (SELECT COUNT(*) FROM fundort f WHERE f.bild_id = b.id) AS orte "
                "FROM bild b "
                "LEFT JOIN kategorie k ON k.id = b.kategorie_id "
                "LEFT JOIN bild_tag bt ON bt.bild_id = b.id "
                "LEFT JOIN tag t ON t.id = bt.tag_id "
                "WHERE t.de LIKE ? OR t.en LIKE ? "
                "   OR k.de LIKE ? OR k.en LIKE ? "
                "   OR b.beschreibung_de LIKE ? OR b.beschreibung_en LIKE ? "
                "   OR b.text_im_bild LIKE ? "
                # Zusammengelegte Begriffe bleiben auffindbar: Wer nach
                # »gebirge« sucht, findet die Bilder, die inzwischen
                # unter »berg« stehen. Ohne das wäre jede Zusammenlegung
                # ein stiller Verlust an Suchwörtern.
                "   OR EXISTS (SELECT 1 FROM tag a WHERE a.haupt_id = t.id "
                "              AND (a.de LIKE ? OR a.en LIKE ?)) "
                "   OR EXISTS (SELECT 1 FROM kategorie a WHERE a.haupt_id = k.id "
                "              AND (a.de LIKE ? OR a.en LIKE ?)) "
                "ORDER BY b.id DESC LIMIT ?",
                (muster,) * 11 + (grenze,),
            )
        )

    def suchen_alle(self, grenze: int = 500) -> list[sqlite3.Row]:
        """Die zuletzt aufgenommenen Bilder, ohne Suchbegriff.

        Was das Fenster zeigt, solange niemand etwas eingetippt hat. Die
        Spalten sind dieselben wie bei `suchen()` – die Liste soll nicht
        zwei Fälle unterscheiden müssen.
        """
        return list(
            self.verbindung.execute(
                "SELECT b.id, b.dateityp, b.ist_roh, b.beschreibung_de, "
                f"  {anzeigespalte('k')} AS kategorie_de, k.en AS kategorie_en, "  # noqa: S608
                "  (SELECT f.pfad FROM fundort f WHERE f.bild_id = b.id "
                "    ORDER BY f.fehlt_seit IS NOT NULL, f.id LIMIT 1) AS pfad, "
                "  (SELECT COUNT(*) FROM fundort f WHERE f.bild_id = b.id) AS orte "
                "FROM bild b "
                "LEFT JOIN kategorie k ON k.id = b.kategorie_id "
                "ORDER BY b.id DESC LIMIT ?",
                (grenze,),
            )
        )

    def suchen_mehrere(self, woerter: list[str], grenze: int = 500) -> list[sqlite3.Row]:
        """Bilder, auf die **alle** Begriffe zutreffen.

        Jeder Begriff wird wie bei `suchen()` überall gesucht – in
        Schlagwörtern, Kategorie, Beschreibung und erkanntem Text – und
        die Treffer werden geschnitten. »berg, 2026« findet also die
        Bergbilder aus 2026.

        Damit liefern beide Wege dasselbe: die Komma-Eingabe im Suchfeld
        und das Anklicken mehrerer Schlagwörter links. Zwei Bedienwege,
        die verschiedene Ergebnisse brächten, wären schlimmer als einer.
        """
        sauber = [w.strip().casefold() for w in woerter if w.strip()]
        if not sauber:
            return []
        if len(sauber) == 1:
            return self.suchen(sauber[0], grenze)

        teil = (
            "EXISTS (SELECT 1 FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id "
            "        LEFT JOIN tag a ON a.haupt_id = t.id "
            "        WHERE bt.bild_id = b.id "
            "          AND (t.de LIKE ? OR t.en LIKE ? OR a.de LIKE ? OR a.en LIKE ?)) "
            "OR k.de LIKE ? OR k.en LIKE ? "
            "OR b.beschreibung_de LIKE ? OR b.beschreibung_en LIKE ? "
            "OR b.text_im_bild LIKE ?"
        )
        bedingung = " AND ".join(f"({teil})" for _ in sauber)
        werte: list = []
        for wort in sauber:
            werte.extend([f"%{wort}%"] * 9)
        return list(
            self.verbindung.execute(
                "SELECT b.id, b.dateityp, b.ist_roh, b.beschreibung_de, "
                f"  {anzeigespalte('k')} AS kategorie_de, k.en AS kategorie_en, "  # noqa: S608
                "  (SELECT f.pfad FROM fundort f WHERE f.bild_id = b.id "
                "    ORDER BY f.fehlt_seit IS NOT NULL, f.id LIMIT 1) AS pfad, "
                "  (SELECT COUNT(*) FROM fundort f WHERE f.bild_id = b.id) AS orte "
                "FROM bild b LEFT JOIN kategorie k ON k.id = b.kategorie_id "
                f"WHERE {bedingung} "
                "ORDER BY b.aufnahme_zeit DESC, b.id DESC LIMIT ?",
                (*werte, grenze),
            )
        )

    def suchen_nach_tags(self, woerter: list[str], grenze: int = 500) -> list[sqlite3.Row]:
        """Bilder, die **alle** genannten Schlagwörter tragen.

        Und nicht »eines davon«: Wer »oktober« und »2026« anklickt, will
        die Oktoberbilder aus 2026 – nicht alle Oktober plus alle 2026.
        Genau dafür sind Monat und Jahr getrennte Schlagwörter.

        Aliasse zählen mit: Ein zusammengelegter Begriff findet die
        Bilder, die inzwischen unter der Hauptform stehen.
        """
        sauber = [w.strip().casefold() for w in woerter if w.strip()]
        if not sauber:
            return []
        # Je Schlagwort eine Bedingung, die erfüllt sein muss. Ein
        # einzelnes IN mit COUNT wäre kürzer, träfe aber »eines davon«.
        bedingung = " AND ".join(
            "EXISTS (SELECT 1 FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id "
            "        LEFT JOIN tag a ON a.haupt_id = t.id "
            "        WHERE bt.bild_id = b.id AND ("
            "              t.de = ? OR t.en = ? OR a.de = ? OR a.en = ?))"
            for _ in sauber
        )
        werte: list = []
        for wort in sauber:
            werte.extend((wort, wort, wort, wort))
        return list(
            self.verbindung.execute(
                "SELECT b.id, b.dateityp, b.ist_roh, b.beschreibung_de, "
                f"  {anzeigespalte('k')} AS kategorie_de, k.en AS kategorie_en, "  # noqa: S608
                "  (SELECT f.pfad FROM fundort f WHERE f.bild_id = b.id "
                "    ORDER BY f.fehlt_seit IS NOT NULL, f.id LIMIT 1) AS pfad, "
                "  (SELECT COUNT(*) FROM fundort f WHERE f.bild_id = b.id) AS orte "
                "FROM bild b LEFT JOIN kategorie k ON k.id = b.kategorie_id "
                f"WHERE {bedingung} ORDER BY b.aufnahme_zeit DESC, b.id DESC LIMIT ?",
                (*werte, grenze),
            )
        )

    def tags_von(self, bild_id: int) -> list[tuple[str, str]]:
        """Die Schlagwörter eines Bildes, deutsch und englisch."""
        return [
            (z["de"], z["en"])
            for z in self.verbindung.execute(
                f"SELECT {anzeigespalte()} AS de, t.en "  # noqa: S608
                "FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id "
                "WHERE bt.bild_id = ? ORDER BY t.de",
                (bild_id,),
            )
        ]

    def haeufige_tags(self, grenze: int = 50) -> list[sqlite3.Row]:
        """Die meistvergebenen Schlagwörter – für die Seitenleiste."""
        return list(
            self.verbindung.execute(
                f"SELECT {anzeigespalte()} AS de, t.en, "  # noqa: S608
                "COUNT(*) AS anzahl FROM bild_tag bt "
                "JOIN tag t ON t.id = bt.tag_id "
                "GROUP BY t.id ORDER BY anzahl DESC, t.de LIMIT ?",
                (grenze,),
            )
        )

    def tags_fuer_leiste(self) -> list[tuple[str, list[sqlite3.Row]]]:
        """Alle Schlagwörter, gruppiert und sortiert – für die Seitenleiste.

        Nach Häufigkeit sortiert war die Liste bei dreitausend
        Schlagwörtern nicht mehr benutzbar: Wer »nebel« sucht, weiß
        nicht, ob es auf Platz 40 oder 400 steht. Alphabetisch findet
        man es, ohne zu suchen.

        **Vier Gruppen stehen oben, in ihrer eigenen Ordnung.** Jahre
        und Monate alphabetisch zu sortieren hieße, April vor Januar
        zu stellen – sie haben eine natürliche Reihenfolge, und die
        ist die nützliche. Die Aufnahmegeräte und die Farbe stehen
        dabei, weil sie wie Jahr und Monat aus der Datei stammen und
        nicht aus dem Bildinhalt; es sind eine Handvoll Einträge, die
        man ständig braucht und nicht zwischen dreitausend suchen
        will.

        Darunter der Rest alphabetisch, mit Umlauten an der richtigen
        Stelle: »Übergang« gehört zu U und nicht hinter Z.
        """
        reihen = list(
            self.verbindung.execute(
                f"SELECT {anzeigespalte()} AS de, t.en, t.de AS roh, "  # noqa: S608
                "MAX(bt.herkunft) AS herkunft, COUNT(*) AS anzahl "
                "FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id GROUP BY t.id"
            )
        )
        monate = {de.casefold(): nr for nr, (de, _) in MONATE.items()}
        # casefold() macht aus »schwarzweiß« ein »schwarzweiss« – und
        # genau so steht es in der Vergleichsspalte. Mit dem ß
        # geschrieben traf der Vergleich nie, und die Farbe landete
        # bei den Aufnahmegeräten.
        farben = {"schwarzweiß".casefold(), "farbig".casefold()}

        jahre, monatsliste, geraete, farbliste, rest = [], [], [], [], []
        for zeile in reihen:
            roh = zeile["roh"]
            if len(roh) == 4 and roh.isdigit():
                jahre.append(zeile)
            elif roh in monate:
                monatsliste.append(zeile)
            elif roh in farben:
                farbliste.append(zeile)
            elif zeile["herkunft"] == "datei":
                geraete.append(zeile)
            else:
                rest.append(zeile)

        jahre.sort(key=lambda z: z["roh"], reverse=True)
        monatsliste.sort(key=lambda z: monate[z["roh"]])
        geraete.sort(key=lambda z: sortierschluessel(z["de"]))
        farbliste.sort(key=lambda z: sortierschluessel(z["de"]))
        rest.sort(key=lambda z: sortierschluessel(z["de"]))

        return [
            ("Jahr", jahre),
            ("Monat", monatsliste),
            ("Aufnahmegerät", geraete),
            ("Farbe", farbliste),
            ("Schlagwörter", rest),
        ]

    # -- Ordner und Zahlen -------------------------------------------------

    def ordner_merken(self, pfad: Path, mit_unterordnern: bool = True) -> None:
        self.verbindung.execute(
            "INSERT INTO ordner (pfad, mit_unterordnern) VALUES (?, ?) "
            "ON CONFLICT(pfad) DO UPDATE SET mit_unterordnern = excluded.mit_unterordnern",
            (str(pfad), int(mit_unterordnern)),
        )

    def ordner(self) -> list[sqlite3.Row]:
        return list(self.verbindung.execute("SELECT * FROM ordner ORDER BY pfad"))

    def ordner_mit_zahlen(self) -> list[sqlite3.Row]:
        """Jeder aufgenommene Ordner samt seiner Dateizahl.

        Gezählt werden **Fundorte unterhalb des Ordners**, nicht Bilder:
        Liegt dieselbe Aufnahme zweimal in einem Ordner, sind das zwei
        Dateien, und genau die will jemand gezählt sehen, der den Ordner
        im Dateimanager vor sich hat. Die Zahl soll mit dem übereinstimmen,
        was dort steht.

        Daneben steht, wie viele davon schon beschrieben sind - sonst
        lässt sich nicht erkennen, wofür noch zu zahlen wäre.

        Die Spalte hieß »bilder« und zählte Dateien. Solange jede
        Aufnahme genau eine Datei hatte, fiel das nicht auf; seit
        Rohdatei und JPEG zusammengeführt werden, stehen 3778 Bildern
        5405 Dateien gegenüber, und die Oberfläche schrieb »5405
        Bilder«. Ein Spaltenname, der etwas anderes sagt als sein
        Inhalt, wird früher oder später geglaubt.
        """
        return list(
            self.verbindung.execute(
                "SELECT o.pfad, o.mit_unterordnern, o.zuletzt_gelesen, "
                "  (SELECT COUNT(*) FROM fundort f "
                "    WHERE f.pfad LIKE o.pfad || '/%') AS dateien, "
                "  (SELECT COUNT(*) FROM fundort f JOIN bild b ON b.id = f.bild_id "
                "    WHERE f.pfad LIKE o.pfad || '/%' "
                "      AND b.verschlagwortet IS NOT NULL) AS beschrieben, "
                "  (SELECT COUNT(*) FROM fundort f "
                "    WHERE f.pfad LIKE o.pfad || '/%' "
                "      AND f.fehlt_seit IS NOT NULL) AS fehlend "
                "FROM ordner o ORDER BY o.pfad"
            )
        )

    def suchen_in_ordner(self, ordner: str, grenze: int = 500) -> list[sqlite3.Row]:
        """Alles, was unter einem Ordner liegt."""
        return list(
            self.verbindung.execute(
                "SELECT DISTINCT b.id, b.dateityp, b.ist_roh, b.beschreibung_de, "
                "  k.de AS kategorie_de, k.en AS kategorie_en, f.pfad, "
                "  (SELECT COUNT(*) FROM fundort f2 WHERE f2.bild_id = b.id) AS orte "
                "FROM fundort f "
                "JOIN bild b ON b.id = f.bild_id "
                "LEFT JOIN kategorie k ON k.id = b.kategorie_id "
                "WHERE f.pfad LIKE ? || '/%' "
                "ORDER BY f.pfad LIMIT ?",
                (ordner, grenze),
            )
        )

    def zahlen(self) -> Zahlen:
        """Alles, was die Statuszeile braucht – in einer Abfrage."""
        z = self.verbindung.execute(
            "SELECT "
            " (SELECT COUNT(*) FROM bild) AS bilder, "
            " (SELECT COUNT(*) FROM fundort) AS fundorte, "
            " (SELECT COUNT(*) FROM bild WHERE verschlagwortet IS NOT NULL) AS fertig, "
            " (SELECT COUNT(*) FROM bild WHERE verschlagwortet IS NULL) AS offen, "
            " (SELECT COUNT(*) FROM fundort WHERE fehlt_seit IS NOT NULL) AS fehlend, "
            " (SELECT COUNT(*) FROM tag) AS tags, "
            " (SELECT COUNT(*) FROM kategorie) AS kategorien"
        ).fetchone()
        return Zahlen(
            bilder=z["bilder"],
            fundorte=z["fundorte"],
            verschlagwortet=z["fertig"],
            offen=z["offen"],
            fehlend=z["fehlend"],
            tags=z["tags"],
            kategorien=z["kategorien"],
        )


def kurz_oeffnen(ort: Path | None = None) -> "Kartei":
    """Für einzelne Abfragen: `with kurz_oeffnen() as kartei: ...`

    Lag zuvor auf `contextlib.closing` – das ruft `close()`, die Kartei
    heißt aber `schliessen()`. Jeder Aufruf endete deshalb beim
    Verlassen des Blocks in einem `AttributeError`, und zwar erst dann:
    Die Abfrage selbst lief durch, der Fehler kam nach dem Ergebnis.
    `Kartei` ist längst selbst ein Kontextverwalter.
    """
    return Kartei.oeffnen(ort)
