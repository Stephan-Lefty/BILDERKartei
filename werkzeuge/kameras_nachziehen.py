#!/usr/bin/env python3
"""Die Kamera-Schlagwörter einer bestehenden Kartei auf die Klarnamen ziehen.

Wird gebraucht, wenn `bilderkartei/kameranamen.py` eine Zeile dazubekommt
oder sich eine ändert: Die Tags, die vorher entstanden sind, stehen
weiterhin unter dem alten Namen. Ein Archiv neu einzulesen wäre der
umständlichere Weg und würde die Verschlagwortung nicht anfassen – dies
hier reicht.

**Ohne `--schreiben` passiert nichts.** Der Lauf zeigt nur, was er täte.
Eine Zusammenlegung ist nicht umkehrbar, ohne die alten Begriffe
einzeln zurückzuhängen; wer das Ergebnis vorher sieht, merkt einen
falschen Tabelleneintrag, bevor er 2359 Bilder betrifft.

**Gesichert wird vorher, nicht hinterher.** `sicherung.anlegen()`
schreibt über `Connection.backup()` einen geprüften Stand.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import datenbank, kameranamen, sicherung  # noqa: E402


def _alte_kameratags(kartei: datenbank.Kartei) -> dict[str, tuple[str, str]]:
    """Welche vorhandenen Tags Kameranamen sind, und wie sie heißen sollen.

    Erkannt werden sie über die Spalte `bild.kamera`: Was dort steht,
    ist einmal durch `kamera_tag()` gegangen und liegt als Tag vor. Ein
    Abgleich gegen die Schlagwortliste allein könnte das nicht leisten –
    »Osmo Action« sieht aus wie ein Begriff wie jeder andere.

    **Der Schlüssel ist der Tag-Name, wie er wirklich in der Tabelle
    steht – nicht seine aufgeräumte Form.** Das klingt pedantisch und
    war der Unterschied zwischen 3863 und 4379 umgehängten Bildern: Die
    alten Tags tragen die Nullbytes des EXIF-Feldes im Namen, und ein
    `UPDATE ... WHERE de = 'dji dji osmo action'` findet sie nicht. Der
    Probelauf zeigte sie als »0 Bilder« – sichtbar nur, weil daneben
    stand, dass es 331 sein müssten.
    """
    gesucht = {
        kameranamen.aufraeumen(wert).casefold()
        for (wert,) in kartei.verbindung.execute(
            "SELECT DISTINCT kamera FROM bild WHERE kamera <> ''"
        )
        if kameranamen.aufraeumen(wert)
    }
    zuordnung: dict[str, tuple[str, str]] = {}
    # `haupt_id IS NULL` heißt Hauptform – nicht `haupt_id = id`. Mit
    # dem falschen Vergleich lief die Abfrage ohne Fehler durch und
    # ergab null Zeilen, und das Werkzeug meldete zufrieden, es sei
    # schon alles aufgeräumt.
    for name in kartei.verbindung.execute(
        "SELECT de FROM tag WHERE haupt_id IS NULL"
    ):
        (name,) = name
        sauber = kameranamen.aufraeumen(name).casefold()
        # Zwei Arten, einen Kamera-Tag zu erkennen, und die zweite
        # fehlte zunächst: Ein Tag kann wörtlich dem Kamerawert
        # entsprechen (`ilce-6600`) **oder** ein früherer Klarname sein
        # (`motorola edge 50 neo`, als dieser Name noch so hieß). Ohne
        # den zweiten Fall bleibt bei jeder Umbenennung der alte Tag
        # stehen, und die Bilder tragen fortan beide – aufgefallen beim
        # Umstellen auf »Edge 50«, wo 166 Bilder doppelt beschriftet
        # waren. Ein Erkennungswort der Tabelle im Tag-Namen genügt;
        # inhaltliche Schlagwörter wie »baum« enthalten keines.
        ist_kameraname = sauber in gesucht or any(
            wort in sauber for wort in kameranamen.KLARNAMEN
        )
        if not ist_kameraname:
            continue
        neu = kameranamen.aus_gespeichertem(name)
        # Verglichen wird aufgeräumt und kleingeschrieben: Tags liegen
        # in der Tabelle casefold vor, Klarnamen sind groß geschrieben.
        # Ein Vergleich der Rohformen hielte »osmo action« und »Osmo
        # Action« für verschieden und hängte 583 Bilder bei jedem Lauf
        # erneut um – ohne Wirkung, aber mit einer Zahl, die Arbeit
        # behauptet.
        if neu is None or sauber == neu[0].casefold():
            continue
        zuordnung[name] = neu
    return zuordnung


def _spalte_aufraeumen(kartei: datenbank.Kartei, schreiben: bool) -> int:
    """Nullbytes und Doppelungen aus `bild.kamera` entfernen.

    Der Tag ist das, wonach gesucht wird; die Spalte ist das, was in der
    Datei stand. Beides gehört aufgeräumt, sonst steht in der
    Einzelansicht weiter `DJI\\x00\\x00…`, und der nächste Durchlauf
    rechnet wieder mit dem Rohwert.
    """
    aenderungen = [
        (sauber, wert)
        for (wert,) in kartei.verbindung.execute(
            "SELECT DISTINCT kamera FROM bild WHERE kamera <> ''"
        )
        if (sauber := kameranamen.aufraeumen(wert)) != wert
    ]
    if not aenderungen:
        return 0
    for sauber, wert in aenderungen:
        print(f"  Spalte: {wert!r}\n       -> {sauber!r}")
    if schreiben:
        with kartei.verbindung:
            kartei.verbindung.executemany(
                "UPDATE bild SET kamera = ? WHERE kamera = ?", aenderungen
            )
    return len(aenderungen)


def _fehlende_nachtragen(kartei: datenbank.Kartei, schreiben: bool) -> int:
    """Bilder, die eine Kamera haben, aber kein Kamera-Schlagwort.

    Umhängen allein greift zu kurz, und das war kein theoretischer
    Fall: 5259 Bilder trugen einen Kamerawert, aber nur 4213 hingen an
    einem Tag. Zwei Gründe liefen zusammen.

    **Die Längengrenze schlug zu.** `motorola` + 23 Nullbytes +
    `motorola edge 50 neo` + 11 Nullbytes sind 63 Zeichen – mehr als
    die 60, ab denen `kamera_tag()` lieber nichts liefert als Unsinn.
    Aufgeräumt sind es 29. Die Grenze war richtig, sie traf nur den
    Falschen, weil vor ihr nicht aufgeräumt wurde.

    **Und Bilder aus der Zeit vor den Kamera-Tags** haben nie eines
    bekommen; nachgetragen wurde damals nur die Aufnahmezeit.
    """
    offen: dict[tuple[str, str], list[int]] = {}
    for bild_id, kamera in kartei.verbindung.execute(
        "SELECT id, kamera FROM bild WHERE kamera <> ''"
    ):
        if (namen := kameranamen.aus_gespeichertem(kamera)) is None:
            continue
        offen.setdefault(namen, []).append(bild_id)

    nachgetragen = 0
    for (neu_de, neu_en), bilder in sorted(offen.items()):
        kennung = (
            kartei._begriff_id("tag", neu_de, neu_en)
            if schreiben
            else kartei.verbindung.execute(
                "SELECT id FROM tag WHERE de = ?", (neu_de.strip().casefold(),)
            ).fetchone()
        )
        if not schreiben:
            if kennung is None:
                fehlt = len(bilder)
            else:
                vorhanden = {
                    r[0]
                    for r in kartei.verbindung.execute(
                        "SELECT bild_id FROM bild_tag WHERE tag_id = ?", (kennung[0],)
                    )
                }
                fehlt = sum(1 for b in bilder if b not in vorhanden)
        else:
            zeiger = kartei.verbindung.executemany(
                "INSERT OR IGNORE INTO bild_tag (bild_id, tag_id) VALUES (?, ?)",
                [(b, kennung) for b in bilder],
            )
            fehlt = zeiger.rowcount or 0
        if fehlt:
            print(f"  {fehlt:>5} Bilder bekommen {neu_de!r} nachgetragen")
        nachgetragen += fehlt
    if schreiben:
        kartei.verbindung.commit()
    return nachgetragen


def main(argumente: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument(
        "--schreiben",
        action="store_true",
        help="Änderungen wirklich ausführen (ohne das nur anzeigen)",
    )
    werte = zerleger.parse_args(argumente)

    if werte.schreiben:
        ergebnis = sicherung.anlegen()
        print(
            f"Sicherung: {ergebnis.datei.name} "
            f"({ergebnis.bilder} Bilder, geprüft: {ergebnis.geprueft})"
        )
        if not ergebnis.geprueft:
            print("Die Sicherung ließ sich nicht prüfen – abgebrochen.")
            return 1
    else:
        print("Probelauf – es wird nichts geändert. Mit --schreiben ausführen.\n")

    with datenbank.Kartei.oeffnen() as kartei:
        _spalte_aufraeumen(kartei, werte.schreiben)
        zuordnung = _alte_kameratags(kartei)
        if not zuordnung:
            print("\nKein Schlagwort ist umzuhängen.")

        print()
        umgehaengt = 0
        for alt, (neu_de, neu_en) in sorted(zuordnung.items()):
            if werte.schreiben:
                # Erst den Ziel-Begriff mit seiner englischen Seite
                # anlegen: `zusammenlegen` würde ihn mit en = de
                # erzeugen, und »Drohnenaufnahme« stünde dann auch in
                # der englischen Spalte.
                kartei._begriff_id("tag", neu_de, neu_en)
                anzahl = kartei.zusammenlegen("tag", alt, neu_de)
            else:
                anzahl = kartei.verbindung.execute(
                    "SELECT COUNT(*) FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id "
                    "WHERE t.de = ?",
                    (alt,),
                ).fetchone()[0]
                if anzahl == 0:
                    print("  ACHTUNG: kein Bild gefunden – Name stimmt nicht")
            umgehaengt += anzahl
            print(
                f"  {anzahl:>5} Bilder: "
                f"{kameranamen.aufraeumen(alt)!r} -> {neu_de!r} / {neu_en!r}"
            )

        wort = "umgehängt" if werte.schreiben else "wären umzuhängen"
        print(f"\n{umgehaengt} Zuordnungen {wort}.")

        print()
        fehlend = _fehlende_nachtragen(kartei, werte.schreiben)
        if werte.schreiben:
            print(f"\n{fehlend} Zuordnungen nachgetragen.")
        else:
            # Die Zahl ist zu hoch, und das soll dastehen. Im Probelauf
            # gibt es »Sony 6600« noch nicht, also gelten alle 4450
            # Bilder als ohne Tag - obwohl das Umhängen sie vorher
            # anlegt. Eine Zahl, die zu hoch ist und wie eine Messung
            # aussieht, ist schlimmer als eine mit Hinweis.
            print(
                f"\nHöchstens {fehlend} wären nachzutragen – die Zahl ist "
                "zu hoch, weil\ndas Umhängen hier noch nicht gelaufen "
                "ist und die Zielbegriffe\ndeshalb fehlen."
            )

        ohne = kartei.verbindung.execute(
            "SELECT COUNT(*) FROM bild WHERE kamera <> '' AND id NOT IN "
            "(SELECT bild_id FROM bild_tag)"
        ).fetchone()[0]
        print(f"Bilder mit Kamera, aber ohne jedes Schlagwort: {ohne}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
