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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import datenbank, sicherung  # noqa: E402
from bilderkartei.zwillinge import gruppen_finden  # noqa: E402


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
