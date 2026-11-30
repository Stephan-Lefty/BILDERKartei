#!/usr/bin/env python3
"""Einzahl und Mehrzahl zu einem Schlagwort machen.

Wer nach »berg« sucht, soll die 271 Bilder unter »berge« mitbekommen.
Behalten wird die **Einzahl** – Stephans Vorgabe vom 30.11.2026, und
sie ist die Form, die jemand eintippt.

Drei Schritte, und der mittlere ist der Grund für dieses Werkzeug:

1. Regeln sammeln Kandidaten (`bilderkartei/mehrzahl.py`).
2. Das Bildmodell urteilt, welche davon wirklich zusammengehören.
3. Zusammengelegt wird erst mit `--schreiben`.

**Warum nicht gleich nach Regeln zusammenlegen?** Weil deutsche
Pluralbildung nicht umkehrbar ist. In Stephans Kartei fanden die
Regeln 136 Paare, darunter »blut«/»blüte«, »buch«/»buche«,
»eis«/»eisen« und »gras«/»grasen«. Das letzte ist ein Verb. Blind
zusammengelegt hätten allein beim ersten Paar 98 Blütenbilder ihr
Schlagwort verloren, und zwar unwiderruflich.

Die Prüfung kostet ein paar Cent – ein Durchgang über alle Paare auf
einmal, kein Bild im Spiel.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import datenbank, dienst, mehrzahl, sicherung, zugang  # noqa: E402
from bilderkartei import verschlagwortung as vw  # noqa: E402

#: So viele Paare je Anfrage. Alle auf einmal wäre ein langer Text,
#: und je länger er wird, desto eher fällt das Modell beim Schema
#: durch.
PAKET = 40


def _urteilen(paare: list[tuple[str, str]]) -> dict[tuple[str, str], bool]:
    """Das Modell fragen, welche Paare wirklich zusammengehören."""
    zugang.in_umgebung_legen()
    werk = dienst.werk()
    urteile: dict[tuple[str, str], bool] = {}

    for anfang in range(0, len(paare), PAKET):
        teil = paare[anfang : anfang + PAKET]
        antwort = werk.client.messages.create(
            model=werk.modell,
            max_tokens=4000,
            system=mehrzahl.PRUEF_SYSTEM,
            output_config={
                "format": {"type": "json_schema", "schema": mehrzahl.PRUEF_SCHEMA}
            },
            messages=[{"role": "user", "content": mehrzahl.pruefauftrag(teil)}],
        )
        text = "".join(b.text for b in antwort.content if getattr(b, "text", ""))
        for eintrag in json.loads(text).get("paare", []):
            schluessel = (
                str(eintrag.get("einzahl", "")).casefold(),
                str(eintrag.get("mehrzahl", "")).casefold(),
            )
            urteile[schluessel] = bool(eintrag.get("gehoert_zusammen"))
        print(f"  … {min(anfang + PAKET, len(paare))}/{len(paare)} geprüft")
    return urteile


def main(argumente: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument("--schreiben", action="store_true")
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
        woerter = {
            r[0]: r[1]
            for r in kartei.verbindung.execute(
                "SELECT t.de, COUNT(*) FROM bild_tag bt JOIN tag t ON t.id = bt.tag_id "
                "WHERE t.haupt_id IS NULL GROUP BY t.id"
            )
        }
        # Zuerst die Umlaut-Varianten: Sie brauchen kein Urteil, und
        # ohne sie stünde »gebaeude« weiter neben »gebäude«.
        umlaute = mehrzahl.umlautvarianten(woerter)
        if umlaute:
            print(f"\n{len(umlaute)} Umlaut-Schreibweisen:")
            for behalten, aufgeben in umlaute:
                print(f"  {aufgeben} ({woerter[aufgeben]})"
                      f"  ->  {behalten} ({woerter[behalten]})")
            if werte.schreiben:
                getan = sum(
                    kartei.zusammenlegen("tag", aufgeben, behalten)
                    for behalten, aufgeben in umlaute
                )
                print(f"  {getan} Zuordnungen umgehängt.")

        paare = mehrzahl.paare_finden(woerter)
        print(f"\n{len(woerter)} Schlagwörter, {len(paare)} Kandidaten.\n")
        if not paare:
            return 0

        urteile = _urteilen(paare)
        echt = [p for p in paare if urteile.get(p)]
        verworfen = [p for p in paare if not urteile.get(p)]

        print(f"\n{len(echt)} Paare gehören zusammen:\n")
        betroffen = 0
        for einzahl, mehrzahlform in echt:
            betroffen += woerter[mehrzahlform]
            print(f"  {mehrzahlform} ({woerter[mehrzahlform]})"
                  f"  ->  {einzahl} ({woerter[einzahl]})")

        print(f"\n{len(verworfen)} verworfen – hier ein Teil davon:")
        for einzahl, mehrzahlform in verworfen[:12]:
            print(f"  {einzahl} / {mehrzahlform}")
        if len(verworfen) > 12:
            print(f"  … und {len(verworfen) - 12} weitere")

        if werte.schreiben:
            getan = 0
            for einzahl, mehrzahlform in echt:
                getan += kartei.zusammenlegen("tag", mehrzahlform, einzahl)
            print(f"\n{getan} Zuordnungen umgehängt.")
        else:
            print(f"\n{betroffen} Zuordnungen wären umzuhängen.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
