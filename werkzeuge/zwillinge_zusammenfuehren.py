#!/usr/bin/env python3
"""Rohdatei und JPEG desselben Fotos zu einem Eintrag machen.

Eine `.ARW` und die daraus entwickelte `.jpg` sind zwei Dateien mit
verschiedenem Inhalt – der Fingerabdruck kann sie nicht
zusammenbringen, und das ist richtig so. Dasselbe Foto sind sie
trotzdem. In Stephans Archiv betraf das 1650 von 5405 Einträgen: jedes
Motiv zweimal in der Trefferliste, zweimal verschlagwortet, zweimal
bezahlt – und mit abweichendem Ergebnis, weil zwei Anfragen zu
demselben Bild nicht dasselbe antworten müssen.

**Woran sie erkannt werden: am Dateinamen ohne Endung, und nur wenn
die Aufnahmezeit nicht widerspricht.** Der Name allein wäre zu wenig –
zwei Kameras können beide eine `IMG_0001` liefern. Die Aufnahmezeit
allein ebenso: Eine Serie mit zehn Bildern je Sekunde teilt sie sich.
Zusammen sind sie belastbar.

Fehlt die Zeit bei einer der beiden, zählt das **nicht** als
Widerspruch. In Stephans Archiv ist das 112-mal der Fall, immer beim
exportierten JPEG, dem die Bearbeitung das Feld genommen hat.

**Behalten wird das JPEG**, wenn es eines gibt: Seine Vorschau
entsteht ohne Umweg über exiftool, und es ist die Fassung, die der
Anwender selbst ansieht. Die Rohdatei bleibt als zweiter Fundort
erhalten – keine Datei wird angefasst, nur die Kartei umsortiert.

**Ohne `--schreiben` passiert nichts.**
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import datenbank, sicherung  # noqa: E402


def gruppen_finden(kartei: datenbank.Kartei) -> list[list[dict]]:
    """Welche Einträge dasselbe Foto meinen.

    Gibt je Gruppe eine Liste zurück, in der das zu behaltende Bild
    vorn steht.
    """
    nach_stamm: dict[str, list[dict]] = defaultdict(list)
    for zeile in kartei.verbindung.execute(
        """
        SELECT b.id, b.ist_roh, b.dateityp, b.aufnahme_zeit, b.verschlagwortet,
               MIN(f.pfad) AS pfad, COUNT(f.id) AS orte
        FROM bild b JOIN fundort f ON f.bild_id = b.id
        GROUP BY b.id
        """
    ):
        eintrag = dict(zeile)
        nach_stamm[Path(eintrag["pfad"]).stem.casefold()].append(eintrag)

    gruppen = []
    for eintraege in nach_stamm.values():
        if len(eintraege) < 2:
            continue
        zeiten = {e["aufnahme_zeit"] for e in eintraege if e["aufnahme_zeit"]}
        if len(zeiten) > 1:
            # Verschiedene Aufnahmezeiten heißt: verschiedene Fotos,
            # die zufällig gleich heißen – Drohnen und Kameras
            # nummerieren zyklisch, »DJI_0257« gibt es in diesem
            # Archiv zweimal.
            #
            # **Die Gruppe deshalb ganz zu verwerfen wäre zu grob.**
            # Genau das tat der erste Entwurf, und 19 Stämme blieben
            # getrennt: Unter dem Namen lagen drei Dateien, und zwei
            # davon – die Rohdatei und ihr JPEG aus demselben Moment –
            # gehörten sehr wohl zusammen. Also nach Aufnahmezeit
            # weiter unterteilen statt aufzugeben.
            for zeit in zeiten:
                teil = [e for e in eintraege if e["aufnahme_zeit"] == zeit]
                if len(teil) > 1:
                    teil.sort(
                        key=lambda e: (
                            bool(e["ist_roh"]),
                            e["verschlagwortet"] is None,
                            e["id"],
                        )
                    )
                    gruppen.append(teil)
            continue
        # Das JPEG nach vorn, darunter das schon verschlagwortete –
        # dessen Beschreibung hat der Anwender womöglich schon gelesen.
        eintraege.sort(
            key=lambda e: (bool(e["ist_roh"]), e["verschlagwortet"] is None, e["id"])
        )
        gruppen.append(eintraege)
    return gruppen


def main(argumente: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument("--schreiben", action="store_true")
    zerleger.add_argument(
        "--zeigen", type=int, default=10, help="So viele Gruppen auflisten"
    )
    werte = zerleger.parse_args(argumente)

    if werte.schreiben:
        e = sicherung.anlegen()
        print(f"Sicherung: {e.datei.name} ({e.bilder} Bilder, geprüft: {e.geprueft})")
        if not e.geprueft:
            print("Die Sicherung ließ sich nicht prüfen – abgebrochen.")
            return 1
    else:
        print("Probelauf – es wird nichts geändert. Mit --schreiben ausführen.")

    with datenbank.Kartei.oeffnen() as kartei:
        vorher = kartei.zahlen().bilder
        gruppen = gruppen_finden(kartei)
        wegfallend = sum(len(g) - 1 for g in gruppen)
        print(f"\n{len(gruppen)} Gruppen, {wegfallend} Einträge fallen weg "
              f"({vorher} Bilder vorher).\n")

        for gruppe in gruppen[: werte.zeigen]:
            behalten, *rest = gruppe
            print(f"  behalten: {Path(behalten['pfad']).name}"
                  f" ({'RAW' if behalten['ist_roh'] else 'JPEG'}"
                  f"{', verschlagwortet' if behalten['verschlagwortet'] else ''})")
            for weg in rest:
                print(f"    dazu:   {Path(weg['pfad']).name}"
                      f" ({'RAW' if weg['ist_roh'] else 'JPEG'}"
                      f"{', verschlagwortet' if weg['verschlagwortet'] else ''})")
        if len(gruppen) > werte.zeigen:
            print(f"  … und {len(gruppen) - werte.zeigen} weitere Gruppen")

        if werte.schreiben:
            getan = 0
            for gruppe in gruppen:
                behalten, *rest = gruppe
                for weg in rest:
                    if kartei.zusammenfuehren(behalten["id"], weg["id"]):
                        getan += 1
            nachher = kartei.zahlen().bilder
            print(f"\n{getan} Einträge zusammengeführt. "
                  f"{vorher} -> {nachher} Bilder.")
        else:
            print(f"\n{vorher} -> {vorher - wegfallend} Bilder wären es danach.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
