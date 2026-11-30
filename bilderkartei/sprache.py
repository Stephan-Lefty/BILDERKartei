"""Deutsch oder Englisch – für die Oberfläche und die Meldungen.

Stephans Vorgabe vom 30.11.2026: *»wir haben ja alles zweisprachig
aufgebaut, dann müssen wir dem Nutzer die Chance geben, das er
zwischen Deutsch und Englisch umschalten kann«*. Die Schlagwörter und
Kategorien liegen längst in beiden Sprachen vor; was fehlte, war die
Oberfläche.

**Ein Wörterbuch statt Qt Linguist, und das ist eine Abwägung.** Der
Qt-Weg über `tr()` und `.ts`/`.qm`-Dateien ist der Standard. Hier
passt er schlecht: Fast jeder Text dieser Oberfläche ist ein f-String
mit eingebetteten Zahlen (»3778 Bilder zu »nebel««), und `tr()`
verlangt dafür an jeder Stelle einen Umbau auf Platzhalter. Dazu käme
`lrelease` als Bauschritt und zwei Binärdateien ins Paket.

Der Preis dieser Entscheidung: Niemand kann mit Qt Linguist eine
dritte Sprache beisteuern. Das ist für ein Programm mit zwei Sprachen
vertretbar – käme eine dritte dazu, wäre der Wechsel zu `.ts` der
richtige Weg.

Der Gewinn: Es lässt sich **prüfen**. `tests/test_sprache.py` belegt,
dass jeder deutsche Text eine englische Entsprechung hat und dass die
Platzhalter beider Fassungen übereinstimmen. Eine fehlende
Übersetzung fällt beim Testlauf auf und nicht beim Anwender, der
plötzlich ein deutsches Wort in einer englischen Oberfläche liest.

**Unübersetzte Texte bleiben stehen, statt zu verschwinden.** `_()`
gibt den deutschen Text zurück, wenn es keine Entsprechung gibt. Ein
leerer Knopf wäre schlimmer als ein deutsch beschrifteter.
"""

from __future__ import annotations

import json
import locale
import os
from pathlib import Path

#: Die Sprachen, die es gibt. Schlüssel ist, was in den Einstellungen
#: steht; der Wert ist, was in der Auswahl erscheint – jeweils in der
#: eigenen Sprache, weil niemand »Tedesco« sucht, wenn er Deutsch
#: meint.
SPRACHEN = {"de": "Deutsch", "en": "English"}

VORGABE = "de"

#: Gesetzt beim Start, gelesen von `_()`. Ein Modulzustand und kein
#: Parameter an jeder Stelle: Die Sprache gilt für das ganze Programm,
#: und sie durch sieben Fenster durchzureichen wäre viel Umstand für
#: eine Angabe, die sich einmal ändert.
_aktuell = VORGABE


def _einstellungsdatei() -> Path:
    from . import pfade

    return pfade.einstellungen_dir() / "sprache.json"


def systemsprache() -> str:
    """Was das Betriebssystem vorgibt, soweit wir es anbieten.

    Gefragt wird zuerst die Umgebung und dann `locale` – unter Linux
    steht die Sprache in `LANG`, und `locale.getlocale()` liefert ohne
    vorheriges `setlocale` oft nichts.
    """
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        if (wert := os.environ.get(name)):
            kuerzel = wert.split(".")[0].split("_")[0].lower()
            if kuerzel in SPRACHEN:
                return kuerzel
    try:
        wert = locale.getlocale()[0] or ""
    except ValueError:
        return VORGABE
    kuerzel = wert.split("_")[0].lower()
    return kuerzel if kuerzel in SPRACHEN else VORGABE


def laden() -> str:
    """Die gewählte Sprache – oder die des Systems, wenn keine steht."""
    datei = _einstellungsdatei()
    try:
        gewaehlt = json.loads(datei.read_text(encoding="utf-8")).get("sprache")
    except (OSError, json.JSONDecodeError):
        gewaehlt = None
    return gewaehlt if gewaehlt in SPRACHEN else systemsprache()


def speichern(kuerzel: str) -> None:
    if kuerzel not in SPRACHEN:
        raise ValueError(f"Unbekannte Sprache: {kuerzel!r}")
    datei = _einstellungsdatei()
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(json.dumps({"sprache": kuerzel}), encoding="utf-8")


def setzen(kuerzel: str) -> None:
    """Die Sprache für diesen Programmlauf festlegen."""
    global _aktuell
    if kuerzel not in SPRACHEN:
        raise ValueError(f"Unbekannte Sprache: {kuerzel!r}")
    _aktuell = kuerzel


def aktuelle() -> str:
    return _aktuell


def ist_englisch() -> bool:
    """Für die Stellen, die zwischen de- und en-Spalte wählen müssen."""
    return _aktuell == "en"


def _(text: str) -> str:
    """Den Text in der eingestellten Sprache.

    Der Schlüssel ist der deutsche Text selbst – kein Kürzel wie
    `knopf.oeffnen`. So steht im Quelltext, was auf dem Bildschirm
    erscheint, und beim Lesen muss niemand ein zweites Verzeichnis
    aufschlagen, um zu wissen, was ein Knopf sagt.
    """
    if _aktuell == "de":
        return text
    return WOERTERBUCH.get(_aktuell, {}).get(text, text)


#: Deutsch → Englisch.
#:
#: Geschweifte Klammern sind Platzhalter einer `str.format`-Vorlage
#: und müssen auf beiden Seiten dieselben sein; ein Test prüft das.
#: Ohne diese Prüfung fehlte in einer Übersetzung irgendwann ein
#: `{anzahl}`, und die Zahl verschwände stillschweigend aus der
#: Meldung.
WOERTERBUCH: dict[str, dict[str, str]] = {
    "en": {
        # -- Werkzeugleiste und Menüs ----------------------------------
        "Ordner hinzufügen …": "Add folder …",
        "Erneut durchsehen": "Scan again",
        "Verschlagworten …": "Add keywords …",
        "Nach dem Stapel sehen": "Check batch",
        "Anhalten": "Stop",
        "Schlagwörter aufräumen …": "Tidy up keywords …",
        "Zugangsschlüssel …": "Access key …",
        "Bildbearbeitung wählen …": "Choose image editor …",
        "Sprache": "Language",
        "Zwischen Deutsch und Englisch umschalten":
            "Switch between German and English",
        "In welcher Sprache soll BILDERKartei sprechen?":
            "Which language should BILDERKartei speak?",
        "Die Sprache gilt ab dem nächsten Start von BILDERKartei.":
            "The language takes effect the next time BILDERKartei starts.",
        # -- Seitenleiste ----------------------------------------------
        "Ordner": "Folders",
        "Schlagwörter": "Keywords",
        "Alle Ordner": "All folders",
        "Noch kein Ordner aufgenommen": "No folder added yet",
        "Dateien": "files",
        "Jahr": "Year",
        "Monat": "Month",
        "Aufnahmegerät": "Camera",
        "Farbe": "Colour",
        # -- Suche -----------------------------------------------------
        "Suchen": "Search",
        "Wonach suchen Sie? Mehreres mit Komma: oktober, 2026":
            "What are you looking for? Several with commas: october, 2026",
        # -- Einzelbild ------------------------------------------------
        "Groß ansehen": "View large",
        "Bild öffnen": "Open picture",
        "Ordner anzeigen": "Show folder",
        "Hinzufügen": "Add",
        "Schlagwort eintippen …": "Type a keyword …",
        "Ausgewählte entfernen": "Remove selected",
        "Ausgewähltes entfernen": "Remove selected",
        "Noch nicht verschlagwortet.": "No keywords yet.",
        # -- Knöpfe, die überall vorkommen -----------------------------
        "Abbrechen": "Cancel",
        "Weiter": "Continue",
        "Schließen": "Close",
        "Speichern": "Save",
        "Entfernen": "Remove",
    }
}
