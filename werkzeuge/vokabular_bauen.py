#!/usr/bin/env python3
"""Aus einer gewachsenen Kartei ein geordnetes Vokabular machen.

Der Anlass ist ein Konstruktionsfehler: Bei den Kategorien und
Gattungen gibt BILDERKartei eine feste Liste vor, bei den
Schlagwörtern nicht. Über 3778 Bilder erfindet das Modell dann jedes
Mal neue Wörter – zwölf Namen für ein Futterhaus, sechs Varianten von
»abblätternd«. 3206 Schlagwörter, von denen 70 Prozent an höchstens
drei Bildern hängen. Stephan nannte das Ergebnis chaotisch, und er
hatte recht.

**Das Vokabular entsteht aus den eigenen Daten, nicht aus einer
fremden Liste.** Was in diesem Archiv vorkommt, weiß das Archiv am
besten; eine Taxonomie von anderswo träfe an den Rändern daneben und
in der Mitte zu grob.

**Genommen wird, was trägt.** Schlagwörter ab einer Mindestzahl von
Bildern – in Stephans Kartei decken 782 Wörter 93 Prozent aller
Zuordnungen ab. Die 2424 Einzelgänger darunter sind keine fehlende
Information, sondern dieselbe Information in jeweils eigener
Formulierung.

**Das Verdichten macht das Modell, nicht eine Regel.** Ob
»bergkette« und »gebirge« dasselbe meinen, ist Sprachwissen – und
die Erfahrung mit Einzahl und Mehrzahl hat gezeigt, wohin Regeln
ohne Urteil führen: »blut« und »blüte« sahen für sie gleich aus.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import datenbank, dienst, zugang  # noqa: E402

#: So viele Wörter je Anfrage. Alles auf einmal wäre ein sehr langer
#: Text, und je länger er wird, desto eher hält sich das Modell nicht
#: mehr ans Schema.
PAKET = 120

#: Geordnet wird **alphabetisch**, nicht nach Häufigkeit.
#:
#: Der erste Entwurf sortierte nach Häufigkeit – und fand bei 782
#: Wörtern ganze sieben Zusammenfassungen. Kein Wunder: »baum« stand
#: im ersten Paket, »bäume« im fünften, und keines sah das andere. Mit
#: alphabetischer Ordnung landen Verwandte beieinander, und genau
#: darum geht es.

#: Was nicht zur Abstimmung steht.
#:
#: »farbig« und »schwarzweiß« werden gemessen, nicht geraten, und
#: Monat, Jahr und Kameraname stehen in der Datei. Das Modell hat
#: »farbig« im ersten Durchgang zum Wegwerfen vorgeschlagen – es
#: kennt ihre Herkunft nicht, und für ein Schlagwort, das auf drei
#: Viertel aller Bilder passt, ist das ein naheliegender Schluss.
def _gesetzte() -> frozenset[str]:
    """Begriffe, die das Modell nicht zur Abstimmung stellen darf.

    Die Farben werden gemessen, die Gattungen stehen als feste Liste
    im Schema, Monate und Kameranamen kommen aus der Datei. Das
    Modell kennt ihre Herkunft nicht und hat im ersten Durchgang
    »farbig« und »innenaufnahme« zum Wegwerfen vorgeschlagen – für
    Wörter, die auf einen großen Teil aller Bilder passen, ist das
    ein naheliegender Schluss und hier trotzdem falsch.
    """
    from bilderkartei import farbpruefung, kameranamen, verschlagwortung
    from bilderkartei.datenbank import MONATE

    fest = set(farbpruefung.VERGLEICHSFORMEN)
    fest |= {g.casefold() for g in verschlagwortung.GATTUNGEN}
    fest |= {de.casefold() for de, _ in MONATE.values()}
    fest |= {de.casefold() for de, _ in kameranamen.KLARNAMEN.values()}
    return frozenset(fest)


GESETZT = _gesetzte()

SYSTEM = (
    "Du ordnest die Schlagwortliste eines privaten Bildarchivs.\n\n"
    "Zu jedem Wort ist zu entscheiden, ob es in ein festes Vokabular "
    "gehört, mit dem künftig alle Bilder beschrieben werden.\n\n"
    "**Aufnehmen**, was ein Mensch beim Suchen eintippen würde und "
    "was mehr als ein Bild betreffen kann: »buchenrinde«, »futterhaus«, "
    "»nebel«.\n\n"
    "**Weglassen** – und zwar sparsam, im Zweifel aufnehmen:\n"
    "- Wörter, die auf fast jedes Bild passen: »foto«, »detail«, "
    "»aufnahme«, »hintergrund«, »oberfläche«\n"
    "- umständliche Beschreibungen statt Begriffe: »kleiner "
    "steinhaufen«, »unscharf im hintergrund«\n"
    "- Wertungen und Stimmungen: »schön«, »friedlich«, »malerisch«\n\n"
    "**Nicht** weglassen, was ein benennbares Ding oder eine "
    "benennbare Eigenschaft ist, auch wenn es häufig vorkommt: "
    "»holzbank«, »baumrinde«, »kopfsteinpflaster«, »blauer himmel« "
    "gehören hinein. Häufig heißt nützlich, nicht beliebig.\n\n"
    "**Zusammenfassen**, was dasselbe meint: Gib dann als »hauptform« "
    "das Wort an, das jemand am ehesten sucht. »bergkette« und "
    "»gebirgskette« gehören unter »gebirge«.\n\n"
    "Vorsicht bei Wörtern, die nur ähnlich klingen: »fels« und "
    "»stein« sind verschiedene Dinge, ebenso »ast« und »zweig«. Im "
    "Zweifel getrennt lassen."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "woerter": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "wort": {"type": "string"},
                    "aufnehmen": {"type": "boolean"},
                    "hauptform": {
                        "type": ["string", "null"],
                        "description": (
                            "Nur gesetzt, wenn das Wort unter einem anderen "
                            "aufgehen soll."
                        ),
                    },
                },
                "required": ["wort", "aufnehmen", "hauptform"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["woerter"],
    "additionalProperties": False,
}


def main(argumente: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument(
        "--mindestens", type=int, default=5,
        help="Nur Schlagwörter ab so vielen Bildern (Vorgabe 5)",
    )
    zerleger.add_argument(
        "--ziel", type=Path,
        default=Path("bilderkartei/vokabular.py"),
        help="Wohin die fertige Liste geschrieben wird",
    )
    zerleger.add_argument("--schreiben", action="store_true")
    werte = zerleger.parse_args(argumente)

    zugang.in_umgebung_legen()
    bereit, grund = dienst.bereit()
    if not bereit:
        print(f"Der Dienst ist nicht bereit: {grund}")
        return 1

    with datenbank.Kartei.oeffnen() as kartei:
        haeufigkeit = {
            r[0]: r[1]
            for r in kartei.verbindung.execute(
                "SELECT t.de, COUNT(*) FROM bild_tag bt "
                "JOIN tag t ON t.id = bt.tag_id "
                "WHERE t.haupt_id IS NULL GROUP BY t.id"
            )
        }
    from bilderkartei.verschlagwortung import GESPERRT

    kandidaten = sorted(
        w for w, c in haeufigkeit.items()
        if c >= werte.mindestens
        and w not in GESETZT
        # Was die Verschlagwortung ohnehin verwirft, gehört nicht in
        # das Vokabular – zwei Listen, die sich widersprechen, sind
        # schlimmer als eine unvollständige. Ein Test hält das fest.
        and w not in GESPERRT
        # Jahreszahlen stehen in der Datei, nicht im Bild.
        and not (len(w) == 4 and w.isdigit())
    )
    gesamt = sum(haeufigkeit.values())
    gedeckt = sum(haeufigkeit[w] for w in kandidaten)
    print(f"{len(haeufigkeit)} Schlagwörter, davon {len(kandidaten)} ab "
          f"{werte.mindestens} Bildern – sie decken {gedeckt*100//gesamt} % "
          f"aller Zuordnungen.\n")

    werk = dienst.werk()
    aufgenommen: dict[str, int] = {}
    verworfen: list[str] = []
    zusammen: dict[str, str] = {}

    for anfang in range(0, len(kandidaten), PAKET):
        teil = kandidaten[anfang : anfang + PAKET]
        liste = "\n".join(f"- {w} ({haeufigkeit[w]} Bilder)" for w in teil)
        antwort = werk.client.messages.create(
            model=werk.modell,
            max_tokens=8000,
            system=SYSTEM,
            output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{
                "role": "user",
                "content": f"Ordne diese Schlagwörter:\n\n{liste}",
            }],
        )
        text = "".join(b.text for b in antwort.content if getattr(b, "text", ""))
        for eintrag in json.loads(text).get("woerter", []):
            wort = str(eintrag.get("wort", "")).strip().casefold()
            if wort not in haeufigkeit:
                continue
            haupt = (eintrag.get("hauptform") or "").strip().casefold()
            if not eintrag.get("aufnehmen"):
                verworfen.append(wort)
            elif haupt and haupt != wort:
                zusammen[wort] = haupt
            else:
                aufgenommen[wort] = haeufigkeit[wort]
        print(f"  … {min(anfang + PAKET, len(kandidaten))}/{len(kandidaten)} geordnet")

    for wort in GESETZT:
        if wort in haeufigkeit:
            aufgenommen[wort] = haeufigkeit[wort]

    print(f"\n{len(aufgenommen)} Wörter im Vokabular")
    print(f"{len(zusammen)} gehen in einem anderen auf")
    print(f"{len(verworfen)} werden verworfen\n")
    print("Verworfen (Auszug):", ", ".join(verworfen[:14]))
    print("Zusammengefasst (Auszug):",
          ", ".join(f"{a}→{b}" for a, b in list(zusammen.items())[:10]))

    if not werte.schreiben:
        print("\nProbelauf – nichts geschrieben. Mit --schreiben ausführen.")
        return 0

    _schreiben(werte.ziel, aufgenommen, zusammen, werte.mindestens)
    print(f"\n{werte.ziel} geschrieben.")
    return 0


def _schreiben(ziel: Path, woerter: dict[str, int], zusammen: dict[str, str],
               mindestens: int) -> None:
    """Das Vokabular als Python-Modul ablegen."""
    geordnet = sorted(woerter, key=lambda w: (-woerter[w], w))
    zeilen = "\n".join(f'    "{w}",' for w in geordnet)
    verweise = "\n".join(
        f'    "{a}": "{b}",' for a, b in sorted(zusammen.items())
    )
    ziel.write_text(
        '"""Das Vokabular: die Schlagwörter, aus denen gewählt wird.\n'
        "\n"
        "**Erzeugt von `werkzeuge/vokabular_bauen.py`** aus der Kartei\n"
        "selbst – von Hand geändert werden darf es trotzdem, das Werkzeug\n"
        "überschreibt nur auf ausdrückliche Anweisung.\n"
        "\n"
        "Warum überhaupt eine feste Liste: Ohne sie erfindet das Modell\n"
        "bei jedem Bild neue Wörter. In einem Archiv mit 3778 Bildern\n"
        "wurden daraus zwölf Namen für ein Futterhaus und sechs\n"
        "Varianten von »abblätternd« – 3206 Schlagwörter, von denen 70\n"
        "Prozent an höchstens drei Bildern hingen.\n"
        "\n"
        "Die Liste ist eine **Vorgabe, kein Zaun**: Das Modell soll\n"
        "bevorzugt hieraus wählen und nur dann ein eigenes Wort nehmen,\n"
        "wenn nichts passt. Sonst fehlte dem Seltenen die Sprache.\n"
        '"""\n'
        "\n"
        "from __future__ import annotations\n"
        "\n"
        f"#: Aus Schlagwörtern ab {mindestens} Bildern gewonnen.\n"
        "BEGRIFFE: tuple[str, ...] = (\n"
        f"{zeilen}\n"
        ")\n"
        "\n"
        "#: Was unter einem anderen Begriff aufgeht. Für das Aufräumen\n"
        "#: einer bestehenden Kartei – im Vokabular selbst steht nur die\n"
        "#: Hauptform.\n"
        "VERWEISE: dict[str, str] = {\n"
        f"{verweise}\n"
        "}\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    sys.exit(main())
