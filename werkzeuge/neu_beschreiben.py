#!/usr/bin/env python3
"""Ausgewählte Bilder noch einmal beschreiben lassen.

Gebraucht, wenn das Modell beim ersten Mal etwas anderes gesehen hat,
als im Bild steht. Der Anlass: Bis zum 30.11.2026 lag jedes hochkant
aufgenommene Foto mit Rohdatei auf der Seite – auch vor der
Bilderkennung, die es entsprechend beschrieb. 144 Bilder in Stephans
Archiv.

**Nur die Schlagwörter des Modells werden ersetzt.** Was aus der Datei
stammt (Monat, Jahr, Kamera, farbig) und was von Hand kam, bleibt –
dafür sorgt die Herkunft am Schlagwort. Auch ein von Hand entferntes
Schlagwort kommt nicht zurück.

**Ohne `--schreiben` passiert nichts.**
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import datenbank, dienst, sicherung, vorschau, zugang  # noqa: E402


def main(argumente: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument(
        "liste", type=Path, help="JSON-Datei mit den Bildnummern"
    )
    zerleger.add_argument("--schreiben", action="store_true")
    werte = zerleger.parse_args(argumente)

    kennungen = json.loads(werte.liste.read_text(encoding="utf-8"))
    print(f"{len(kennungen)} Bilder stehen auf der Liste.")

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
        print("Probelauf – es wird nichts geändert. Mit --schreiben ausführen.")

    with datenbank.Kartei.oeffnen() as kartei:
        werk = dienst.werk()
        start = time.time()
        gut = fehler = 0
        for nr, bild_id in enumerate(kennungen, 1):
            zeile = kartei.verbindung.execute(
                "SELECT b.ist_roh, b.dateityp, MIN(f.pfad) AS pfad FROM bild b "
                "JOIN fundort f ON f.bild_id = b.id WHERE b.id = ? GROUP BY b.id",
                (bild_id,),
            ).fetchone()
            if zeile is None or not zeile["pfad"]:
                print(f"  {nr:>3}. Bild {bild_id} gibt es nicht mehr")
                fehler += 1
                continue
            pfad = Path(zeile["pfad"])
            try:
                bild = vorschau.erzeugen(
                    pfad, bool(zeile["ist_roh"]), zeile["dateityp"] or ""
                )
                ergebnis = werk.einzeln(bild)
            except Exception as f:  # noqa: BLE001
                fehler += 1
                print(f"  {nr:>3}. FEHLER {pfad.name}: {type(f).__name__}: {str(f)[:70]}")
                continue
            gut += 1
            if werte.schreiben:
                kartei.verschlagwortung_schreiben(
                    bild_id,
                    kategorie=ergebnis.kategorie,
                    tags=ergebnis.tags,
                    beschreibung_de=ergebnis.beschreibung_de,
                    beschreibung_en=ergebnis.beschreibung_en,
                    enthaelt_personen=ergebnis.enthaelt_personen,
                    text_im_bild=ergebnis.text_im_bild,
                    modell=ergebnis.modell,
                )
            if nr <= 6 or nr % 25 == 0:
                print(f"  {nr:>3}. {pfad.name[:22]:<22} [{ergebnis.kategorie[0][:11]:<11}] "
                      f"{', '.join(de for de, _ in ergebnis.tags[:6])}")

        dauer = time.time() - start
        print(f"\n{gut} beschrieben, {fehler} Fehler, {dauer:.0f} s")
        print(f"Kosten: {werk.kosten_bisher()*100:.1f} Cent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
