"""Aus dem Modellcode der Kamera ein Wort machen, das jemand sucht.

Kameras schreiben in die Bilddatei, wie der Hersteller sie intern
nennt: `ILCE-6600`, `FC7703`. Als Schlagwort ist das unbrauchbar –
niemand tippt `fc7703` in ein Suchfeld, und wer es in der Liste links
sieht, weiß nicht, worauf er klickt. Stephans Vorgabe vom 29.11.2026:
*»können wir die in Zukunft so anpassen, dass dort steht
Drohnenaufnahmen«* und *»da sollte dann Sony 6600 stehen«*.

**Drei Dinge laufen hier zusammen, und alle drei kamen aus echten
Daten, nicht aus Überlegung:**

**Nullbytes.** EXIF-Felder sind auf feste Länge aufgefüllt, und zwar
mit `\\x00`, nicht mit Leerzeichen. In der Kartei stand deshalb
`'DJI\\x00\\x00…\\x00 DJI Osmo Action\\x00\\x00…'`. `str.split()` trennt
an Leerzeichen, nicht an Nullbytes – eine Normalisierung über
`" ".join(wert.split())` sieht richtig aus und tut hier nichts.

**Der Hersteller steckt oft schon im Modell.** `DJI` + `DJI Osmo
Action` ergäbe `DJI DJI Osmo Action`.

**Zwei Wege, ein Name.** Für JPEG liest Pillow, für Rohdaten exiftool.
Lieferten sie Verschiedenes, stünde dieselbe Kamera zweimal in der
Kartei – genau das war der Fall: `ILCE-6600` (2898 Bilder) neben
`SONY ILCE-6600` (1552). Deshalb geht **jeder** Weg durch `klarname()`.

**Die Tabelle erhebt keinen Anspruch auf Vollständigkeit.** Sie deckt,
was belegt in einem Archiv vorkam. Alles Unbekannte fällt auf den
aufgeräumten Herstellernamen zurück und ist damit nicht schlechter als
vorher – nur eine Tabelle, die vollständig *aussieht*, wäre schlimmer
als keine.
"""

from __future__ import annotations

import unicodedata

#: Erkennungswort (klein) → (deutsch, englisch).
#:
#: Gesucht wird als **Teilstück** des aufgeräumten Gesamtnamens, nicht
#: als genauer Schlüssel. Der Grund steht in den echten Daten: Dieselbe
#: Kamera liegt als `ILCE-6600`, `SONY ILCE-6600`,
#: `DJI DJI Osmo Action` und `FlareCam motorola edge 50 neo` in der
#: Kartei – je nachdem, ob exiftool oder Pillow gelesen hat und was für
#: eine App beim Aufnehmen lief. Ein genauer Vergleich bräuchte für
#: jede Schreibweise eine Zeile; ein Teilstück deckt alle.
#:
#: **Bei mehreren Treffern gewinnt der erste dieser Tabelle.** Die
#: Reihenfolge ist deshalb Teil der Aussage, nicht Geschmack: Bei
#: `FlareCam motorola edge 50 neo` passen zwei Zeilen, und die App ist
#: die gemeinte – wer mit einer Kamera-App fotografiert, sucht nach der
#: App. »Längster Treffer gewinnt« täte hier das Falsche, weil
#: `edge 50 neo` mehr Zeichen hat als `flarecam`.
KLARNAMEN: dict[str, tuple[str, str]] = {
    # Zuerst die Apps: Sie stehen vor dem Gerätenamen in der Datei und
    # gehen dem Gerät auch hier vor. Stephans Entscheidung vom
    # 29.11.2026 – »flarecam motorola edge 50 in App Flarecam ändern«.
    "flarecam": ("App Flarecam", "Flarecam app"),
    # Sony Alpha 6600. Stephans Wortlaut ist »Sony 6600«, nicht die
    # offizielle Bezeichnung »α6600« – gesucht wird, wie man spricht.
    "ilce-6600": ("Sony 6600", "Sony 6600"),
    # FC7703 ist die Kamera der DJI Mini 2. Hier steht ausdrücklich
    # nicht das Gerät, sondern die Art der Aufnahme: Wer diese Bilder
    # sucht, sucht Luftbilder, nicht ein Modell.
    "fc7703": ("Drohnenaufnahme", "drone shot"),
    # Actioncam, keine Drohne - die beiden dürfen nicht
    # zusammenfallen, sonst findet »Drohnenaufnahme« Helmbilder.
    "osmo action": ("Osmo Action", "Osmo Action"),
    # Alles Motorola läuft auf »Edge 50« zusammen – Stephans Vorgabe
    # vom 29.11.2026: »Für alle anderen Motorola oder Edge Tags bitte
    # Edge 50 als Tag nehmen«. Deshalb steht hier der Hersteller als
    # Erkennungswort und nicht das Modell: Es ist das Handy, und ein
    # zweites Motorola gibt es in diesem Archiv nicht. Käme eines dazu,
    # bräuchte es eine eigene Zeile **vor** dieser.
    "edge 50": ("Edge 50", "Edge 50"),
    "motorola": ("Edge 50", "Edge 50"),
}

#: Länger als das ist kein Gerätename mehr, sondern ein verunglücktes
#: Feld. Dann lieber kein Schlagwort als ein unbrauchbares.
HOECHSTE_LAENGE = 60


def aufraeumen(wert: str) -> str:
    """Füllzeichen und Steuerzeichen aus einem EXIF-Feld entfernen.

    Nullbytes zuerst, dann alle übrigen Steuerzeichen (Kategorie `C`),
    dann Mehrfach-Leerzeichen. Die Reihenfolge ist nicht beliebig: Erst
    wenn die Nullbytes zu Leerzeichen geworden sind, kann das
    Zusammenziehen der Leerzeichen sie auch entfernen.
    """
    ohne_null = wert.replace("\x00", " ")
    ohne_steuer = "".join(
        " " if unicodedata.category(z).startswith("C") else z for z in ohne_null
    )
    return " ".join(ohne_steuer.split())


def _modellteil(hersteller: str, modell: str) -> str:
    """Den Modellnamen ohne den davorstehenden Herstellernamen."""
    modell = aufraeumen(modell)
    hersteller = aufraeumen(hersteller)
    rest = modell
    if hersteller and rest.casefold().startswith(hersteller.casefold()):
        rest = rest[len(hersteller) :].lstrip()
    return rest or modell


def rohname(hersteller: str, modell: str) -> str:
    """Hersteller und Modell zu einem Namen, ohne Doppelung.

    Das Ergebnis geht in die Spalte `bild.kamera` – dort soll stehen,
    was in der Datei stand, nur lesbar. Die Deutung übernimmt
    `klarname()`.
    """
    hersteller = aufraeumen(hersteller)
    modell = _modellteil(hersteller, modell)
    if not modell:
        return hersteller
    if hersteller and not modell.casefold().startswith(hersteller.casefold()):
        return f"{hersteller} {modell}"
    return modell


def klarname(hersteller: str, modell: str) -> tuple[str, str] | None:
    """Das Schlagwort zu dieser Kamera, deutsch und englisch.

    `None`, wenn sich nichts Brauchbares ergibt – ein leeres Feld oder
    ein absurd langer Wert. Unbekannte Kameras behalten ihren
    aufgeräumten Namen in beiden Sprachen, weil ein Modellcode keine
    Übersetzung hat und sonst über die englische Suche fehlte.
    """
    name = rohname(hersteller, modell)
    gesucht = f"{aufraeumen(hersteller)} {aufraeumen(modell)}".casefold()
    for wort, namen in KLARNAMEN.items():
        if wort in gesucht:
            return namen
    if not name or len(name) > HOECHSTE_LAENGE:
        return None
    return (name, name)


def aus_gespeichertem(kamera: str) -> tuple[str, str] | None:
    """Dasselbe für einen Wert, der schon in der Kartei steht.

    Dort liegen Hersteller und Modell nicht mehr getrennt vor. Der
    Hersteller ist jedoch – wenn er überhaupt dabeistand – das erste
    Wort, und mehr braucht `_modellteil` nicht, um ihn abzuziehen.
    """
    name = aufraeumen(kamera)
    if not name:
        return None
    erstes, _, rest = name.partition(" ")
    return klarname(erstes, rest) if rest else klarname("", name)
