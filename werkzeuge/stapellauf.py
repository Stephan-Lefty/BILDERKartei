#!/usr/bin/env python3
"""Die Kartei über die Stapelverarbeitung verschlagworten lassen.

Drei Unterbefehle, weil ein Stapel bis zu 24 Stunden läuft und dabei
das Programm überlebt:

    einreichen   Bilder aufgeben (mehrere Pakete)
    nachsehen    Wie weit sind die offenen Stapel?
    abholen      Fertige Ergebnisse in die Kartei schreiben

Der halbe Preis gegenüber dem Sofortweg. **Eingereicht wird in
Paketen**, nicht alles auf einmal: Ein Paket, das die Gegenseite
ablehnt, kostet sonst den ganzen Lauf.

Was eingereicht ist, steht in der Kartei – nicht im Arbeitsspeicher.
Ohne das würde ein Neustart dieselben Bilder ein zweites Mal
einreichen und ein zweites Mal bezahlen.
"""

from __future__ import annotations

import argparse
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import datenbank, sicherung, vorschau, zugang  # noqa: E402
from bilderkartei import verschlagwortung as vw  # noqa: E402
from bilderkartei.verschlagwortung import Ergebnis  # noqa: E402

warnings.filterwarnings("ignore", message=".*MPO.*")


def _werk() -> vw.Stapelwerk:
    zugang.in_umgebung_legen()
    return vw.Stapelwerk()


def einreichen(werte) -> int:
    werk = _werk()
    with datenbank.Kartei.oeffnen() as kartei:
        if werte.auch_beschriebene:
            # Für einen Neulauf nach einer Änderung am Auftragstext –
            # etwa seit es ein festes Vokabular gibt. Die Schlagwörter
            # des Modells werden dabei ersetzt, Monat, Jahr, Kamera,
            # Farbe und Handarbeit bleiben.
            offen = list(
                kartei.verbindung.execute(
                    "SELECT b.id, b.ist_roh, b.dateityp, "
                    "  MIN(f.pfad) AS pfad "
                    "FROM bild b JOIN fundort f ON f.bild_id = b.id "
                    "WHERE f.fehlt_seit IS NULL "
                    "  AND b.id NOT IN (SELECT p.bild_id FROM stapel_posten p "
                    "    JOIN stapel s ON s.id = p.stapel_id "
                    "    WHERE s.zustand = 'offen') "
                    "GROUP BY b.id ORDER BY b.id"
                )
            )
            if werte.hoechstens:
                offen = offen[: werte.hoechstens]
        else:
            offen = kartei.offene_bilder(werte.hoechstens or None)
        if not offen:
            print("Es ist nichts offen.")
            return 0
        print(f"{len(offen)} Bilder offen, Paketgröße {werte.paket}.\n")

        for anfang in range(0, len(offen), werte.paket):
            teil = offen[anfang : anfang + werte.paket]
            anfragen, ids = [], []
            begonnen = time.time()
            for zeile in teil:
                pfad = Path(zeile["pfad"])
                try:
                    bild = vorschau.erzeugen(pfad, bool(zeile["ist_roh"]))
                except Exception as fehler:
                    print(f"  übersprungen: {pfad.name} ({type(fehler).__name__})")
                    continue
                # Das Farbschlagwort jetzt setzen, nicht beim Abholen:
                # Einen Tag später ist die Vorschau weg.
                kartei.farb_tag_setzen(zeile["id"], bild.ist_unbunt)
                anfragen.append(vw.stapel_anfrage(zeile["id"], bild, werk.modell))
                ids.append(zeile["id"])
            if not anfragen:
                continue
            kennung = werk.einreichen(anfragen)
            kartei.stapel_merken(kennung, ids, werk.modell)
            print(f"  Paket {anfang // werte.paket + 1}: {len(ids)} Bilder, "
                  f"Kennung {kennung} ({time.time() - begonnen:.0f} s)")
    return 0


def nachsehen(_werte) -> int:
    werk = _werk()
    with datenbank.Kartei.oeffnen() as kartei:
        stapel = kartei.offene_stapel()
        if not stapel:
            print("Kein Stapel ist unterwegs.")
            return 0
        for s in stapel:
            # Die Spalte heißt »id«, nicht »kennung« – nachgesehen,
            # nachdem der erste Aufruf mit IndexError abbrach.
            stand = werk.stand(s["id"])
            print(f"  {s['id']}: {stand.als_satz()}")
    return 0


def abholen(werte) -> int:
    werk = _werk()
    e = sicherung.anlegen()
    print(f"Sicherung: {e.datei.name} ({e.bilder} Bilder, geprüft: {e.geprueft})")
    if not e.geprueft:
        print("Die Sicherung ließ sich nicht prüfen – abgebrochen.")
        return 1

    with datenbank.Kartei.oeffnen() as kartei:
        stapel = kartei.offene_stapel()
        if not stapel:
            print("Kein Stapel ist unterwegs.")
            return 0
        for s in stapel:
            kennung = s["id"]
            stand = werk.stand(kennung)
            # »abgeschlossen«, nicht »fertig«: Letzteres ist die Anzahl
            # der fertigen Bilder, keine Ja-Nein-Auskunft. Ein Stapel
            # mit null fertigen gälte sonst als unfertig und einer mit
            # Teilergebnissen als abholbereit.
            if not stand.abgeschlossen and not werte.erzwingen:
                print(f"  {kennung}: {stand.als_satz()}")
                continue
            gut = schlecht = 0
            for bild_id, befund in werk.abholen(kennung):
                if not isinstance(befund, Ergebnis):
                    schlecht += 1
                    continue
                kartei.verschlagwortung_schreiben(
                    bild_id,
                    kategorie=befund.kategorie,
                    tags=befund.tags,
                    beschreibung_de=befund.beschreibung_de,
                    beschreibung_en=befund.beschreibung_en,
                    enthaelt_personen=befund.enthaelt_personen,
                    text_im_bild=befund.text_im_bild,
                    modell=befund.modell,
                )
                gut += 1
            # Abgeschlossen erst, wenn alles eingetragen ist - sonst
            # gälte ein abgebrochenes Abholen als erledigt.
            kartei.stapel_abschliessen(kennung)
            print(f"  {kennung}: {gut} eingetragen, {schlecht} fehlerhaft")
        z = kartei.zahlen()
        print(f"\nKartei: {z.verschlagwortet} von {z.bilder} verschlagwortet, "
              f"{z.offen} offen.")
    return 0


def main(argumente: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    unter = zerleger.add_subparsers(dest="befehl", required=True)

    a = unter.add_parser("einreichen")
    a.add_argument("--paket", type=int, default=vw.STAPEL_GROESSE)
    a.add_argument("--hoechstens", type=int, default=0,
                   help="Nur so viele Bilder aufgeben (0 = alle offenen)")
    a.add_argument("--auch-beschriebene", action="store_true",
                   dest="auch_beschriebene",
                   help="Auch schon verschlagwortete Bilder erneut aufgeben")
    a.set_defaults(tun=einreichen)

    b = unter.add_parser("nachsehen")
    b.set_defaults(tun=nachsehen)

    c = unter.add_parser("abholen")
    c.add_argument("--erzwingen", action="store_true",
                   help="Auch abholen, wenn der Stand nicht »fertig« meldet")
    c.set_defaults(tun=abholen)

    werte = zerleger.parse_args(argumente)
    return werte.tun(werte)


if __name__ == "__main__":
    sys.exit(main())
