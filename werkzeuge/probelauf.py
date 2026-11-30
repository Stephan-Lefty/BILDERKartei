#!/usr/bin/env python3
"""Eine kleine Stichprobe wirklich verschlagworten lassen – und zeigen, was kam.

Vor dem großen Lauf. Vier Pakete à 1000 Bilder laufen bis zu einen Tag;
stellt sich danach heraus, dass die Schlagwörter nicht taugen, sind
der Tag und das Geld weg. Eine Stichprobe kostet Cents und eine
Minute.

**Gemischt statt der Reihe nach.** Dreißig Bilder aus einer Serie
beantworten nur, wie gut das Modell diese eine Szene beschreibt. Die
Auswahl nimmt deshalb reihum je Kamera und Dateityp – damit Rohdaten,
Handyfotos und Drohnenaufnahmen alle vorkommen.

**Geschrieben wird mit.** Die Antworten sind bezahlt; sie wegzuwerfen
wäre Verschwendung, und in der Kartei lassen sie sich in Ruhe ansehen.
Vorher wird gesichert.
"""

from __future__ import annotations

import argparse
import sys
import time
import warnings
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import datenbank, dienst, sicherung, vorschau, zugang  # noqa: E402

warnings.filterwarnings("ignore", message=".*MPO.*")


def _gemischt(kartei: datenbank.Kartei, wieviel: int) -> list:
    """Reihum je Kamera und Dateityp auswählen.

    `ROW_NUMBER` zählt innerhalb jeder Gruppe; nach dieser Zahl
    sortiert, kommt erst aus jeder Gruppe das erste Bild, dann aus
    jeder das zweite. So ist die Stichprobe auch dann gemischt, wenn
    eine Kamera neun Zehntel des Archivs stellt.
    """
    reihen = list(
        kartei.verbindung.execute(
            """
            SELECT b.id, b.ist_roh, b.dateityp, b.kamera, MIN(f.pfad) AS pfad,
                   ROW_NUMBER() OVER (
                       PARTITION BY b.kamera, b.ist_roh ORDER BY b.id
                   ) AS platz
            FROM bild b JOIN fundort f ON f.bild_id = b.id
            WHERE b.kategorie_id IS NULL
            GROUP BY b.id
            """
        )
    )
    reihen.sort(key=lambda z: (z["platz"], z["kamera"] or ""))
    return reihen[:wieviel]


def main(argumente: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument("--anzahl", type=int, default=30)
    zerleger.add_argument(
        "--schreiben",
        action="store_true",
        help="Ergebnisse in die Kartei eintragen (sonst nur anzeigen)",
    )
    werte = zerleger.parse_args(argumente)

    zugang.in_umgebung_legen()
    bereit, grund = dienst.bereit()
    if not bereit:
        print(f"Der Dienst ist nicht bereit: {grund}")
        return 1

    if werte.schreiben:
        e = sicherung.anlegen()
        print(f"Sicherung: {e.datei.name} ({e.bilder} Bilder, geprüft: {e.geprueft})")
        if not e.geprueft:
            print("Die Sicherung ließ sich nicht prüfen – abgebrochen.")
            return 1
    else:
        print("Probelauf – die Antworten werden nicht gespeichert.")

    with datenbank.Kartei.oeffnen() as kartei:
        auswahl = _gemischt(kartei, werte.anzahl)
        verteilung = Counter(
            f"{z['kamera'] or '?'} {'RAW' if z['ist_roh'] else 'JPEG'}" for z in auswahl
        )
        print(f"\n{len(auswahl)} Bilder, gemischt über:")
        for was, wieviel in verteilung.most_common():
            print(f"  {wieviel:>3} × {was}")
        print()

        werk = dienst.werk()
        start = time.time()
        gut = fehler = 0
        alle_tags: Counter[str] = Counter()
        for i, z in enumerate(auswahl, 1):
            pfad = Path(z["pfad"])
            if not pfad.is_file():
                print(f"  {i:>2}. Datei fehlt: {pfad.name}")
                fehler += 1
                continue
            try:
                bild = vorschau.erzeugen(pfad, bool(z["ist_roh"]), z["dateityp"] or "")
                erg = werk.einzeln(bild)
            except Exception as f:
                fehler += 1
                print(f"  {i:>2}. FEHLER {pfad.name}: {type(f).__name__}: {str(f)[:80]}")
                continue
            gut += 1
            alle_tags.update(de for de, _ in erg.tags)
            if werte.schreiben:
                kartei.farb_tag_setzen(z["id"], bild.ist_unbunt)
                kartei.verschlagwortung_schreiben(
                    z["id"],
                    kategorie=erg.kategorie,
                    tags=erg.tags,
                    beschreibung_de=erg.beschreibung_de,
                    beschreibung_en=erg.beschreibung_en,
                    enthaelt_personen=erg.enthaelt_personen,
                    text_im_bild=erg.text_im_bild,
                    modell=erg.modell,
                )
            print(f"  {i:>2}. {pfad.name[:24]:<24} [{erg.kategorie[0][:12]:<12}] "
                  f"{', '.join(de for de, _ in erg.tags[:7])}")

        dauer = time.time() - start
        kosten = werk.kosten_bisher()
        print(f"\n{gut} verschlagwortet, {fehler} Fehler, {dauer:.0f} s "
              f"({dauer/max(gut,1):.1f} s je Bild)")
        if gut:
            offen = len(kartei.offene_bilder())
            print(f"Kosten: {kosten*100:.1f} Cent für {gut} Bilder "
                  f"({kosten/gut*100:.3f} Cent je Bild)")
            print(f"Hochgerechnet auf die verbliebenen {offen}: "
                  f"{kosten/gut*offen:.2f} US-Dollar sofort, "
                  f"{kosten/gut*offen/2:.2f} im Stapel")
            print("\nDie häufigsten Schlagwörter der Stichprobe:")
            for wort, wieviel in alle_tags.most_common(18):
                print(f"  {wieviel:>3} × {wort}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
