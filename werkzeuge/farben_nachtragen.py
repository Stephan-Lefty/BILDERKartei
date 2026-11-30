#!/usr/bin/env python3
"""»farbig« und »schwarzweiß« für eine bestehende Kartei nachtragen.

Bei künftigen Durchläufen fällt das Schlagwort beim Erzeugen der
Vorschau von selbst ab. Bilder, die schon in der Kartei stehen, haben
es nicht – dafür ist dies hier da.

**Das kostet nichts außer Zeit.** Gemessen wird am eigenen Rechner,
nicht gefragt: rund 0,1 Sekunden je Bild, bei Rohdaten etwas mehr,
weil erst die eingebettete Vorschau geholt wird.

**Ohne `--schreiben` passiert nichts.** Wie beim Nachziehen der
Kameranamen – wer das Ergebnis vorher sieht, merkt eine schiefe Grenze,
bevor sie an mehreren tausend Bildern hängt.
"""

from __future__ import annotations

import argparse
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import datenbank, farbpruefung, sicherung, vorschau  # noqa: E402

# Eine MPO-Datei, die Pillow als JPEG liest, ist für diesen Zweck
# unbedenklich; die Warnung je Bild macht die Ausgabe unlesbar.
warnings.filterwarnings("ignore", message=".*MPO.*")


def main(argumente: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument(
        "--schreiben", action="store_true", help="Schlagwörter wirklich setzen"
    )
    zerleger.add_argument(
        "--grenze", type=int, default=0, help="Nur so viele Bilder ansehen (0 = alle)"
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
        # Bilder, die noch kein Farbschlagwort tragen. Ein zweiter Lauf
        # soll nicht alles erneut messen - das dauert Minuten und
        # ändert nichts.
        reihen = list(
            kartei.verbindung.execute(
                """
                SELECT b.id, b.ist_roh, b.dateityp, MIN(f.pfad) AS pfad
                FROM bild b JOIN fundort f ON f.bild_id = b.id
                WHERE b.id NOT IN (
                    SELECT bt.bild_id FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id
                    WHERE t.de IN (?, ?)
                )
                GROUP BY b.id
                """,
                farbpruefung.VERGLEICHSFORMEN,
            )
        )
        if werte.grenze:
            reihen = reihen[: werte.grenze]
        print(f"{len(reihen)} Bilder ohne Farbschlagwort.\n")

        start = time.time()
        bunt = unbunt = fehlt = unlesbar = 0
        for i, z in enumerate(reihen, 1):
            pfad = Path(z["pfad"])
            if not pfad.is_file():
                fehlt += 1
                continue
            try:
                bild = vorschau.erzeugen(pfad, bool(z["ist_roh"]), z["dateityp"] or "")
            except Exception:
                unlesbar += 1
                continue
            if bild.ist_unbunt is None:
                unlesbar += 1
                continue
            if bild.ist_unbunt:
                unbunt += 1
                if not werte.schreiben:
                    print(f"  schwarzweiß: {pfad.name}")
            else:
                bunt += 1
            if werte.schreiben:
                kartei.farb_tag_setzen(z["id"], bild.ist_unbunt)
            if i % 500 == 0:
                print(f"  … {i}/{len(reihen)} ({time.time()-start:.0f} s)")

        dauer = time.time() - start
        wort = "gesetzt" if werte.schreiben else "wären zu setzen"
        print(
            f"\n{bunt} farbig, {unbunt} schwarzweiß {wort}. "
            f"{fehlt} Dateien fehlen, {unlesbar} nicht messbar. {dauer:.0f} s"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
