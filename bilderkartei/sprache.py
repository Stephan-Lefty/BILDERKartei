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
        'Einen Ordner mit Fotos aufnehmen. Die Bilder bleiben, wo sie sind.':
            'Add a folder of photos. The pictures stay where they are.',
        'Bekannte Ordner nach neuen Bildern absuchen':
            'Search known folders for new pictures',
        'Noch nicht beschriebene Bilder von der Bilderkennung ansehen lassen. Was das kostet, wird vorher angezeigt.':
            'Have the image recognition look at pictures that have no keywords yet. The cost is shown beforehand.',
        'Begriffe finden, die dasselbe meinen – »berg« und »gebirge«. Kostet fast nichts, weil keine Bilder geschickt werden.':
            'Find terms that mean the same – “mountain” and “range”. Costs almost nothing, because no pictures are sent.',
        'Anklicken zum Suchen. Mehrere mit Strg – dann werden nur Bilder gezeigt, die alle tragen, etwa »oktober« und »2026«.':
            'Click to search. Several with Ctrl – then only pictures carrying all of them are shown, for instance “october” and “2026”.',
        '{anzahl} Bilder':
            '{anzahl} pictures',
        '{zahl} Bilder':
            '{zahl} pictures',
        '{anzahl} Bilder zu »{wort}«':
            '{anzahl} pictures for “{wort}”',
        'Die ersten {anzahl} Bilder. Suchen Sie genauer, um weniger zu sehen.':
            'The first {anzahl} pictures. Search more precisely to see fewer.',
        'englisch: {wort}':
            'German: {wort}',
        'an {zahl} Stellen':
            'in {zahl} places',
        '{zahl} verschlagwortet':
            '{zahl} with keywords',
        '{zahl} offen':
            '{zahl} pending',
        '{zahl} noch offen':
            '{zahl} still pending',
        '{zahl} nicht auffindbar':
            '{zahl} missing',
        '(nicht auffindbar)':
            '(missing)',
        'Noch keine Bilder in der Kartei. Fangen Sie mit »Ordner hinzufügen« an.':
            'No pictures in the index yet. Start with “Add folder”.',
        'Welchen Ordner mit Fotos möchten Sie aufnehmen?':
            'Which folder of photos would you like to add?',
        'Noch kein Ordner':
            'No folder yet',
        'Es wurde noch kein Ordner aufgenommen. Bitte zuerst »Ordner hinzufügen« benutzen.':
            'No folder has been added yet. Please use “Add folder” first.',
        '{name} wird durchgesehen …':
            'Scanning {name} …',
        '{gefunden} Bilder angesehen, {neu} neu · {name}':
            '{gefunden} pictures looked at, {neu} new · {name}',
        'Der Durchlauf wurde abgebrochen':
            'The scan was stopped',
        'Wird angehalten. Bereits verschlagwortete Bilder bleiben erhalten.':
            'Stopping. Pictures that already have keywords are kept.',
        'In diesem Ordner wurden keine Bilder gefunden.':
            'No pictures were found in this folder.',
        'Abgebrochen.':
            'Stopped.',
        'Abgebrochen. {zahl} Bilder angesehen':
            'Stopped. {zahl} pictures looked at',
        '{zahl} Bilder angesehen':
            '{zahl} pictures looked at',
        '{zahl} neu aufgenommen':
            '{zahl} newly added',
        '{zahl} schon bekannt':
            '{zahl} already known',
        '{zahl} nicht lesbar':
            '{zahl} unreadable',
        'Bilder verschlagworten':
            'Add keywords to pictures',
        'Jetzt sofort':
            'Right away',
        'Als Stapel, halber Preis':
            'As a batch, half price',
        'Nichts zu tun':
            'Nothing to do',
        'Alle erreichbaren Bilder sind bereits verschlagwortet.':
            'All reachable pictures already have keywords.',
        'Noch nicht bereit':
            'Not ready yet',
        'Verschlagworten nicht möglich':
            'Cannot add keywords',
        'Die Bilder werden vorbereitet …':
            'Preparing the pictures …',
        'Die Bilder werden dafür verkleinert an die Bilderkennung geschickt. Ihre Originaldateien werden dabei nicht verändert.':
            'The pictures are scaled down and sent to the image recognition. Your original files are not changed.',
        'Günstiger geht es als Stapel: {satz}':
            'A batch is cheaper: {satz}',
        'Das wird in {zahl} Stapeln aufgegeben.':
            'This will be sent as {zahl} batches.',
        'Dafür dauert es – meist unter einer Stunde, zugesichert sind 24. Sie können das Fenster in der Zwischenzeit schließen; beim nächsten Start wird nachgesehen.':
            'But it takes longer – usually under an hour, guaranteed within 24. You can close the window meanwhile; it is checked at the next start.',
        'Der Betrag ist jeweils eine Schätzung. Sie können den Lauf anhalten; was bis dahin fertig ist, bleibt erhalten.':
            'Each amount is an estimate. You can stop the run; whatever is finished by then is kept.',
        'Es war nichts zu verschlagworten.':
            'There was nothing to add keywords to.',
        '{fertig} von {gesamt} Bildern verschlagwortet':
            '{fertig} of {gesamt} pictures given keywords',
        '{zahl} übersprungen':
            '{zahl} skipped',
        'Kosten etwa {betrag} Cent':
            'Costs about {betrag} cents',
        'Einige Bilder wurden übersprungen':
            'Some pictures were skipped',
        'Stapel':
            'Batch',
        'Unterwegs':
            'On its way',
        'Es wird nach dem Stapel gesehen …':
            'Checking the batch …',
        'Nachsehen nicht möglich':
            'Cannot check',
        '{zahl} Bilder sind als Stapel unterwegs.':
            '{zahl} pictures are on their way as a batch.',
        '{stapel} Stapel sind noch unterwegs, zusammen {bilder} Bilder.':
            '{stapel} batches are still on their way, {bilder} pictures in total.',
        'Schlagwörter zusammenlegen':
            'Merge keywords',
        'Alle anhaken':
            'Tick all',
        'Keine':
            'None',
        'Zusammenlegen':
            'Merge',
        'Aufräumen nicht möglich':
            'Cannot tidy up',
        'Noch zu wenig':
            'Not enough yet',
        'Zum Aufräumen braucht es ein paar Schlagwörter mehr. Verschlagworten Sie zuerst einige Bilder.':
            'Tidying up needs a few more keywords. Add keywords to some pictures first.',
        'Nichts zusammenzulegen':
            'Nothing to merge',
        'Es wurden keine Schlagwörter gefunden, die dasselbe meinen. Ihre Liste ist schon aufgeräumt.':
            'No keywords were found that mean the same. Your list is already tidy.',
        'Nichts verändert.':
            'Nothing changed.',
        '{anzahl} Schlagwörter werden durchgesehen …':
            'Looking through {anzahl} keywords …',
        'Das eingetippte Schlagwort an dieses Bild hängen':
            'Attach the typed keyword to this picture',
        'Nimmt die Schlagwörter nur von diesem Bild weg – an allen anderen bleiben sie stehen':
            'Removes the keywords from this picture only – they stay on all others',
        'Das Bild in einem eigenen Fenster ansehen':
            'View the picture in its own window',
        'Das Bild trug das schon.':
            'The picture already had that.',
        'Die Datei ist zurzeit nicht erreichbar.':
            'The file cannot be reached at the moment.',
        'Dieses Bild liegt an {zahl} Stellen.':
            'This picture is stored in {zahl} places.',
        '{zahl} Schlagwort hinzugefügt.':
            '{zahl} keyword added.',
        '{zahl} Schlagwörter hinzugefügt.':
            '{zahl} keywords added.',
        '{zahl} Schlagwort von diesem Bild entfernt.':
            '{zahl} keyword removed from this picture.',
        '{zahl} Schlagwörter von diesem Bild entfernt.':
            '{zahl} keywords removed from this picture.',
        'Es ist noch kein Programm eingerichtet, mit dem Bilder geöffnet werden.':
            'No program has been set up for opening pictures yet.',
        'In {name} öffnen':
            'Open in {name}',
        'Öffnet die Originaldatei in {name}.':
            'Opens the original file in {name}.',
        'Öffnen nicht möglich':
            'Cannot open',
        'keinem Programm':
            'no program',
        'Bildbearbeitungsprogramm':
            'Image editor',
        'Bilder öffnen mit':
            'Open pictures with',
        'Welches Programm soll die Bilder öffnen?':
            'Which program should open the pictures?',
        'Anderes Programm …':
            'Other program …',
        '— keines —':
            '— none —',
        'Für Rohdateien ein anderes Programm benutzen':
            'Use a different program for raw files',
        'Die gewählten Programme lassen Ihre Originaldateien unberührt.':
            'The chosen programs leave your original files untouched.',
        'Übernehmen':
            'Apply',
        'Ein Zusatzprogramm fehlt':
            'An extra program is missing',
        'Bitte installieren Sie exiftool über Ihre Paketverwaltung.':
            'Please install exiftool through your package manager.',
        'Bild ansehen':
            'View picture',
        '◀  Vorheriges':
            '◀  Previous',
        'Nächstes  ▶':
            'Next  ▶',
        'Das Bild ließ sich nicht darstellen.':
            'The picture could not be displayed.',
        'Womit verschlagworten?':
            'Which service?',
        'Es sind {bilder} Bilder zu beschreiben. Dafür gibt es zwei Wege – beide haben ihren Preis, nur einen davon zahlt man mit Geld.':
            'There are {bilder} pictures to describe. There are two ways – both have their price, only one of them is paid in money.',
        'Claude – über das Internet':
            'Claude – over the internet',
        'Kostet Geld: {von} bis {bis} US-Dollar':
            'Costs money: {von} to {bis} US dollars',
        'Einmalig, nicht monatlich: Jedes Bild wird genau einmal beschrieben, danach gehören die Schlagwörter Ihnen. Suchen und Blättern kosten nie etwas.\n\nDer niedrigere Betrag gilt für die Stapelverarbeitung (dauert bis zu einem Tag), der höhere für sofort. Sie brauchen einen eigenen Zugangsschlüssel und Guthaben bei Anthropic.\n\nDie Bilder werden dafür verkleinert an einen Dienst in den USA geschickt. Ihre Originaldateien bleiben unberührt.\n\nDafür: gute Schlagwörter, in ein bis zwei Stunden durch.':
            'One-off, not monthly: Each picture is described exactly once, after that the keywords are yours. Searching and browsing never cost anything.\n\nThe lower amount is for batch processing (takes up to a day), the higher one for right away. You need your own access key and credit at Anthropic.\n\nThe pictures are scaled down and sent to a service in the USA. Your original files stay untouched.\n\nIn return: good keywords, done in one or two hours.',
        'Noch kein Zugangsschlüssel hinterlegt – danach wird gefragt.':
            'No access key stored yet – you will be asked for one.',
        'Lokales Modell – auf Ihrem Rechner':
            'Local model – on your own computer',
        'Kostet kein Geld':
            'Costs no money',
        'Auf diesem Rechner läuft kein lokales Modell. So richten Sie eines ein:':
            'No local model is running on this computer. Here is how to set one up:',
        'Gewählt: Claude. Vor dem Start wird noch einmal genau angezeigt, was es kostet.':
            'Chosen: Claude. Before starting, the exact cost is shown again.',
        'Gewählt: lokales Modell. Es entstehen keine Kosten.':
            'Chosen: local model. No costs arise.',
        'Zugang zur Bilderkennung':
            'Access to the image recognition',
        'Zugangsschlüssel':
            'Access key',
        'Hinterlegen':
            'Store',
        'Es ist bereits ein Schlüssel hinterlegt. Ein neuer ersetzt ihn.':
            'A key is already stored. A new one replaces it.',
        'Sieht nach einem Schlüssel aus. Ob er gilt, zeigt der erste Lauf.':
            'Looks like a key. Whether it works will show on the first run.',
        'Ein Schlüssel beginnt mit »{anfang}« und ist deutlich länger. Bitte vollständig einfügen.':
            'A key starts with “{anfang}” and is much longer. Please paste it in full.',
        'Angehakte Begriffe werden zusammengelegt. Die Bilder behalten ihre Schlagwörter – sie stehen danach unter der Hauptform. Wer nach dem alten Wort sucht, findet sie weiterhin.':
            'Ticked terms will be merged. The pictures keep their keywords – they will then appear under the main form. Anyone searching for the old word will still find them.',
        '{zahl} Vorschläge':
            '{zahl} suggestions',
        'betrifft {zahl} Zuordnungen':
            'affects {zahl} assignments',
        '{name} – Bild ansehen':
            '{name} – view picture',
        'Wird geladen …':
            'Loading …',
        '{breite} × {hoehe} Punkte':
            '{breite} × {hoehe} pixels',
        'Dieses Bild lässt sich nicht anzeigen.':
            'This picture cannot be displayed.',
        'Wonach suchen Sie? Mehreres mit Komma: oktober, 2026':
            'What are you looking for? Several with commas: october, 2026',
        'Zu »{wort}« wurde nichts gefunden. Vielleicht ist der Ordner noch nicht verschlagwortet?':
            'Nothing found for “{wort}”. Perhaps the folder has no keywords yet?',
        '{anzahl} Bilder mit {gezeigt}':
            '{anzahl} pictures with {gezeigt}',
        'Kein Bild trägt {gezeigt} zugleich.':
            'No picture carries {gezeigt} at once.',
        '{anzahl} Bilder aus »{ordner}«':
            '{anzahl} pictures from “{ordner}”',
        'Von Hand entfernt: {woerter} – kommt bei einem neuen Durchlauf nicht zurück.':
            'Removed by hand: {woerter} – will not come back on another run.',
        '{name} wird in {programm} geöffnet.':
            '{name} is opening in {programm}.',
        'Der Zugangsschlüssel ist {zustand}.':
            'The access key is {zustand}.',
        'Bilder werden in {name} geöffnet.':
            'Pictures open in {name}.',
        'Bilder werden in {name} geöffnet. Änderbar über »Bildbearbeitung wählen«.':
            'Pictures open in {name}. Changeable via “Choose image editor”.',
        '{zahl} Bilder werden lokal beschrieben – das dauert.':
            '{zahl} pictures are being described locally – this takes a while.',
        '{zahl} Stapeln':
            '{zahl} batches',
        'Nach {zahl} Stapeln sehen':
            'Check {zahl} batches',
        '{zahl} Bilder wurden in {teil} aufgegeben.':
            '{zahl} pictures were sent as {teil}.',
        'Das dauert meist unter einer Stunde. Sie können das Fenster schließen – beim nächsten Start wird nachgesehen, und über »Nach dem Stapel sehen« jederzeit von Hand.':
            'This usually takes under an hour. You can close the window – it is checked at the next start, and at any time by hand via “Check batch”.',
        '{anzahl} Bilder sind seit {seit} unterwegs.':
            '{anzahl} pictures have been on their way since {seit}.',
        '{zahl} Bilder konnten nicht verschlagwortet werden. Sie bleiben offen und kommen beim nächsten Lauf erneut an die Reihe.':
            '{zahl} pictures could not be given keywords. They stay pending and come up again on the next run.',
        '{gruppen} Zusammenlegungen, {zuordnungen} Zuordnungen umgehängt. Die alten Begriffe bleiben auffindbar.':
            '{gruppen} merges, {zuordnungen} assignments moved. The old terms remain findable.',
        'Beim Durchsehen des Ordners ist etwas schiefgegangen:':
            'Something went wrong while scanning the folder:',
        # -- Knöpfe, die überall vorkommen -----------------------------
        "Abbrechen": "Cancel",
        "Weiter": "Continue",
        "Schließen": "Close",
        "Speichern": "Save",
        "Entfernen": "Remove",
    }
}
