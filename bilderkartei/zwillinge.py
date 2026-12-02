"""Rohdatei und JPEG desselben Fotos erkennen.

Eine `.ARW` und die daraus entwickelte `.jpg` sind zwei Dateien mit
verschiedenem Inhalt – der Fingerabdruck kann sie nicht
zusammenbringen, und das ist richtig so. Dasselbe Foto sind sie
trotzdem.

**Erkannt wird am Dateinamen ohne Endung, und nur wenn die
Aufnahmezeit nicht widerspricht.** Der Name allein wäre zu wenig:
Drohnen und Kameras nummerieren zyklisch, »DJI_0257« liegt in
Stephans Archiv zweimal. Die Aufnahmezeit allein ebenso – eine Serie
mit zehn Bildern je Sekunde teilt sie sich.

Fehlt die Zeit bei einer der beiden, zählt das **nicht** als
Widerspruch: Das ist 112-mal der Fall, immer beim exportierten JPEG,
dem die Bearbeitung das Feld genommen hat.

**Behalten wird das JPEG**, wenn es eines gibt. Seine Vorschau
entsteht ohne Umweg über exiftool, und es ist die Fassung, die der
Anwender selbst ansieht.

Hier und nicht im Werkzeug, weil beide dieselbe Regel brauchen: das
Werkzeug für eine gewachsene Kartei, das Einlesen für jeden neuen
Ordner. Zwei Fassungen derselben Regel laufen auseinander.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .datenbank import Kartei


def gruppen_finden(kartei: Kartei, nur_fuer: set[int] | None = None) -> list[list[dict]]:
    """Welche Einträge dasselbe Foto meinen.

    Je Gruppe eine Liste, in der das zu behaltende Bild vorn steht.

    `nur_fuer` schränkt auf bestimmte Bildnummern ein – für den
    Durchlauf eines Ordners, der nicht die ganze Kartei durchsehen
    soll. Die Partner dürfen trotzdem von überall kommen: Ein neu
    eingelesenes JPEG kann zu einer Rohdatei gehören, die längst in
    der Kartei steht.
    """
    nach_stamm: dict[str, list[dict]] = defaultdict(list)
    for zeile in kartei.verbindung.execute(
        """
        SELECT b.id, b.ist_roh, b.dateityp, b.aufnahme_zeit, b.verschlagwortet,
               MIN(f.pfad) AS pfad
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
        teile = (
            [[e for e in eintraege if e["aufnahme_zeit"] == zeit] for zeit in zeiten]
            if len(zeiten) > 1
            else [eintraege]
        )
        for teil in teile:
            if len(teil) < 2:
                continue
            if nur_fuer is not None and not any(e["id"] in nur_fuer for e in teil):
                continue
            # Das JPEG nach vorn, darunter das schon verschlagwortete –
            # dessen Beschreibung hat der Anwender womöglich schon gelesen.
            teil.sort(
                key=lambda e: (
                    bool(e["ist_roh"]),
                    e["verschlagwortet"] is None,
                    e["id"],
                )
            )
            gruppen.append(teil)
    return gruppen


def zusammenfuehren(kartei: Kartei, nur_fuer: set[int] | None = None) -> int:
    """Gefundene Paare zusammenlegen. Gibt zurück, wie viele wegfielen."""
    getan = 0
    for gruppe in gruppen_finden(kartei, nur_fuer):
        behalten, *rest = gruppe
        for weg in rest:
            if kartei.zusammenfuehren(behalten["id"], weg["id"]):
                getan += 1
    return getan
