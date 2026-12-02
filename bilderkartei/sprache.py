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
        "Sprache …": "Language …",
        "Einstellungen": "Settings",
        "Zugangsschlüssel, Bildbearbeitung und Sprache":
            "Access key, image editor and language",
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
        # -- Wenn Bilder übersprungen wurden --------------------------
        "Bild {nummer}": "Picture {nummer}",
        "und {zahl} weitere": "and {zahl} more",
        "Ein Bild ist noch offen.": "One picture is still open.",
        "Ein Bild konnte nicht verschlagwortet werden. Es bleibt offen und "
        "kommt beim nächsten Lauf erneut an die Reihe – Sie müssen nichts "
        "weiter tun.":
            "One picture could not be given keywords. It stays open and will "
            "come round again on the next run – there is nothing more for "
            "you to do.",
        "{zahl} Bilder konnten nicht verschlagwortet werden. Sie bleiben "
        "offen und kommen beim nächsten Lauf erneut an die Reihe – Sie "
        "müssen nichts weiter tun.":
            "{zahl} pictures could not be given keywords. They stay open and "
            "will come round again on the next run – there is nothing more "
            "for you to do.",
        "Die Beschreibung war zu lang und ist mitten im Satz abgebrochen.":
            "The description was too long and broke off mid-sentence.",
        "Die Bilderkennung hat etwas geantwortet, das sich nicht auswerten "
        "ließ.":
            "Image recognition replied with something that could not be "
            "made sense of.",
        # -- Nach dem Aufnehmen und nach dem Verschlagworten -----------
        "Der Ordner ist aufgenommen": "The folder has been added",
        "{zahl} Bilder warten auf ihre Schlagwörter.":
            "{zahl} pictures are waiting for their keywords.",
        "Ein Bild wartet auf seine Schlagwörter.":
            "One picture is waiting for its keywords.",
        "Jahr, Monat und Aufnahmegerät stehen schon drin – die kosten "
        "nichts. Was auf den Bildern zu sehen ist, muss die Bilderkennung "
        "ansehen. Was das kostet, erfahren Sie vorher.":
            "Year, month and camera are in already – those are free. What "
            "can be seen in the pictures has to be looked at by image "
            "recognition. You will be told the cost beforehand.",
        "Jetzt verschlagworten": "Add keywords now",
        "Später": "Later",
        "Das Verschlagworten ist durch": "The keywording is done",
        "Was bis zum Anhalten fertig wurde, steht in der Kartei und ist "
        "bezahlt. Es geht nicht verloren.":
            "Whatever was finished before the stop is in the catalogue and "
            "has been paid for. None of it is lost.",
        "{zahl} Bilder sind noch offen.": "{zahl} pictures are still open.",
        "Damit ist alles verschlagwortet. Mehr ist nicht zu tun: Die "
        "Schlagwörter stehen in der Kartei, Suchen und Blättern kosten nie "
        "etwas.":
            "That is everything keyworded. There is nothing more to do: the "
            "keywords are in the catalogue, and searching and browsing never "
            "cost anything.",
        # -- Einzelbild ------------------------------------------------
        "Groß ansehen": "View large",
        "Bild öffnen": "Open picture",
        "Ordner anzeigen": "Show folder",
        "Hinzufügen": "Add",
        "Schlagwort …": "Keyword …",
        "Schlagwörter am Bild": "Picture keywords",
        "Schlagwörter entfernen": "Remove keywords",
        "Schlagwort entfernen": "Remove keyword",
        "Nimmt die oben markierten Schlagwörter von diesem Bild weg. Das "
        "Bild bleibt, und an allen anderen Bildern bleiben die Schlagwörter "
        "stehen.":
            "Takes the keywords marked above off this picture. The picture "
            "stays, and on every other picture the keywords stay too.",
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
        'Der Vorschlag zum Aufräumen ließ sich nicht auswerten. An Ihren Schlagwörtern wurde nichts geändert; versuchen Sie es noch einmal.':
            'The tidy-up suggestion could not be made sense of. Nothing was changed in your keywords; please try again.',
        'In der Antwort fehlt die Kategorie.':
            'The answer has no category.',
        'In der Antwort fehlen die Schlagwörter.':
            'The answer has no keywords.',
        'Die Antwort enthielt keinen Text. Grund laut Schnittstelle: {grund}':
            'The answer contained no text. Reason given by the interface: {grund}',
        'Die Bilderkennung antwortete nicht: {grund}':
            'The image recognition did not answer: {grund}',
        'Die Bilderkennung hat dieses Bild abgelehnt.':
            'The image recognition refused this picture.',
        'Für das Verschlagworten wird das Paket anthropic gebraucht.':
            'Adding keywords needs the anthropic package.',
        'So rüsten Sie es nach:':
            'Here is how to install it:',
        'Es ist kein Zugangsschlüssel hinterlegt. BILDERKartei braucht einen eigenen Schlüssel für die Bilderkennung.':
            'No access key is stored. BILDERKartei needs its own key for the image recognition.',
        'Das Aufräumen ist gescheitert: {grund}':
            'Tidying up failed: {grund}',
        'Ein leerer Stapel geht nicht.':
            'An empty batch is not possible.',
        'Ein Stapel fasst höchstens {grenze} Bilder, hier sind es {zahl}.':
            'A batch holds at most {grenze} pictures, this one has {zahl}.',
        'Der Stapel ließ sich nicht aufgeben: {grund}':
            'The batch could not be sent: {grund}',
        'Der Stand des Stapels ist nicht zu erfahren: {grund}':
            'The state of the batch cannot be determined: {grund}',
        'Die Ergebnisse des Stapels sind nicht abzuholen: {grund}':
            'The results of the batch cannot be collected: {grund}',
        'Das lokale Modell ist nicht erreichbar ({adresse}).':
            'The local model cannot be reached ({adresse}).',
        'Läuft Ollama? Starten mit:':
            'Is Ollama running? Start it with:',
        'Grund: {grund}':
            'Reason: {grund}',
        'Das lokale Modell hat nicht geantwortet: {grund}':
            'The local model did not answer: {grund}',
        'Die Antwort des lokalen Modells war unlesbar: {grund}':
            "The local model's answer was unreadable: {grund}",
        'Das Modell {modell} hat nichts geantwortet. Ist es ein Bildmodell?':
            'The model {modell} gave no answer. Is it an image model?',
        'Die Bilddatei liegt nicht mehr an ihrem Platz:':
            'The picture file is no longer in its place:',
        '{name} ist an seinem gemerkten Ort nicht mehr zu finden.':
            '{name} can no longer be found where it was remembered.',
        'Bitte unter »Einstellungen« erneut auswählen.':
            'Please choose it again under “Settings”.',
        '{name} ließ sich nicht starten: {grund}':
            '{name} could not be started: {grund}',
        'Die Datei liegt nicht mehr an ihrem Platz: {pfad}':
            'The file is no longer in its place: {pfad}',
        'Die Sicherung fehlt: {datei}':
            'The backup is missing: {datei}',
        'Die Sicherung ist leer: {datei}':
            'The backup is empty: {datei}',
        'SQLite beanstandet die Sicherung {name}: {befund}':
            'SQLite objects to the backup {name}: {befund}',
        'Die Sicherung {name} stammt aus einer neueren Fassung (Schema {hat}, dieses Programm kann {kann}).':
            'The backup {name} comes from a newer version (schema {hat}, this program can do {kann}).',
        'In der Sicherung {name} fehlen Tabellen: {liste}':
            'Tables are missing from the backup {name}: {liste}',
        'Die Sicherung {name} lässt sich nicht lesen: {grund}':
            'The backup {name} cannot be read: {grund}',
        'Es gibt noch keine Kartei zum Sichern: {datei}':
            'There is no index to back up yet: {datei}',
        'Das Sichern schlug fehl: {grund}':
            'The backup failed: {grund}',
        'Nach dem Zurücksichern stehen {jetzt} Bilder in der Kartei, in der Sicherung waren es {vorher}.':
            'After restoring there are {jetzt} pictures in the index, the backup had {vorher}.',
        'BILDERKartei kann nicht starten':
            'BILDERKartei cannot start',
        'Das Paket PySide6 fehlt. Es wird für die Oberfläche gebraucht.':
            'The PySide6 package is missing. It is needed for the interface.',
        'Unter Arch und Manjaro:':
            'On Arch and Manjaro:',
        'Unter Debian und Ubuntu:':
            'On Debian and Ubuntu:',
        'Für Rohdateien Ihrer Kamera (CR3, NEF, ARW, RAF und ähnliche) wird das Programm exiftool gebraucht. Ohne es verarbeitet {programm} nur JPEG, PNG und vergleichbare Formate.':
            'Raw files from your camera (CR3, NEF, ARW, RAF and similar) need the exiftool program. Without it, {programm} handles only JPEG, PNG and comparable formats.',
        '(Dieser Befehl wurde auf diesem System nicht erprobt.)':
            '(This command has not been tried on this system.)',
        'Rohdateien sind die unbearbeiteten Aufnahmen der Kamera (CR3, NEF, ARW, RAF und ähnliche).':
            'Raw files are the unprocessed shots from the camera (CR3, NEF, ARW, RAF and similar).',
        'Hinweis: {namen} bearbeitet die Originaldatei. Wenn Sie dort speichern, wird Ihr Bild überschrieben. RAW-Entwickler wie darktable legen ihre Änderungen dagegen in einer Begleitdatei ab und lassen das Original unberührt.':
            'Note: {namen} edits the original file. If you save there, your picture is overwritten. Raw developers such as darktable instead put their changes in a sidecar file and leave the original untouched.',
        'Auf diesem Rechner gefunden: {namen}.':
            'Found on this computer: {namen}.',
        'Es wurde kein bekanntes Bildbearbeitungsprogramm gefunden. Über »Anderes Programm …« können Sie eines auswählen.':
            'No known image editor was found. You can choose one via “Other program …”.',
        'Zum Verschlagworten schickt BILDERKartei Ihre Bilder verkleinert an die Bilderkennung von Anthropic. Dafür brauchen Sie einen eigenen Zugangsschlüssel.':
            "To add keywords, BILDERKartei sends your pictures, scaled down, to Anthropic's image recognition. For that you need your own access key.",
        'Den bekommen Sie hier – anmelden und Guthaben aufladen:':
            'You get one here – sign up and add credit:',
        'Den Schlüssel selbst erstellen Sie auf dieser Seite:':
            'You create the key itself on this page:',
        'Abgerechnet wird nach Verbrauch von Ihrem Guthaben – BILDERKartei zeigt vor jedem Lauf an, womit zu rechnen ist.':
            'You are billed by usage from your credit – BILDERKartei shows what to expect before every run.',
        "Hilfe": "Help",
        "Hilfe zu {programm}": "{programm} help",
        "Erklärt, was Geld kostet und was nicht – und wie gesucht wird. "
        "Geht auch mit F1.":
            "Explains what costs money and what does not – and how to "
            "search. F1 works too.",
        'Claude {modell} – kostet, dafür besser und schneller':
            'Claude {modell} – costs money, but better and faster',
        'Lokales Modell {modell} – kostenlos, dafür langsamer':
            'Local model {modell} – free of charge, but slower',
        'Das lokale Modell ist nicht erreichbar.':
            'The local model cannot be reached.',
        'Es ist kein Zugangsschlüssel hinterlegt.':
            'No access key is stored.',
        'Das lokale Modell rechnet auf Ihrem Rechner: keine Kosten, keine Bilder außer Haus. Dafür dauert es deutlich länger – mit einer Mittelklasse-Grafikkarte einige Sekunden je Bild –, und die Schlagwörter sind gröber als bei Claude. Die offenen Modelle sind überwiegend auf Englisch trainiert; deutsche Begriffe geraten holpriger.':
            'The local model runs on your own computer: no cost, no pictures leaving the house. In return it takes considerably longer – a few seconds per picture on a mid-range graphics card – and the keywords are coarser than with Claude. The open models are mostly trained on English; German terms come out clumsier.',
        'Ollama installieren und ein Bildmodell holen:':
            'Install Ollama and fetch an image model:',
        '{typ} ließ sich nicht in ein Bild umwandeln':
            '{typ} could not be turned into a picture',
        'Diese Datei':
            'This file',
        'Für Rohdaten der Kameras wird exiftool gebraucht':
            'Raw camera data needs exiftool',
        'Es ist nichts zu verschlagworten.':
            'There is nothing to add keywords to.',
        'unter 1 Cent':
            'under 1 cent',
        'etwa {zahl} Cent':
            'about {zahl} cents',
        'etwa {zahl} US-Dollar':
            'about {zahl} US dollars',
        'Für das Modell {modell} ist kein Preis hinterlegt – was {bilder} Bilder kosten, lässt sich hier nicht sagen. Nachzusehen in der Preisliste von Anthropic.':
            "No price is stored for the model {modell} – what {bilder} pictures cost cannot be said here. Look it up in Anthropic's price list.",
        '{bilder} Bilder verschlagworten über die Stapelverarbeitung kostet {betrag} (Preisstand {stand}).':
            'Adding keywords to {bilder} pictures as a batch costs {betrag} (prices as of {stand}).',
        '{bilder} Bilder verschlagworten kostet {betrag} (Preisstand {stand}).':
            'Adding keywords to {bilder} pictures costs {betrag} (prices as of {stand}).',
        '{fertig} von {gesamt} Bildern fertig':
            '{fertig} of {gesamt} pictures done',
        '{zahl} gescheitert':
            '{zahl} failed',
        'Der Stapel ist durch: {teil}.':
            'The batch is finished: {teil}.',
        'Der Stapel läuft: {zahl} von {gesamt} Bildern sind noch in Arbeit.':
            'The batch is running: {zahl} of {gesamt} pictures are still being worked on.',
        'Der Stapel mit {gesamt} Bildern wurde eingereicht.':
            'The batch with {gesamt} pictures has been submitted.',
        'aus der Umgebungsvariablen {name}':
            'from the environment variable {name}',
        'in BILDERKartei hinterlegt':
            'stored in BILDERKartei',
        'nicht hinterlegt':
            'not stored',
        "genauer Wortlaut": "exact wording",
        "ähnlicher Wortlaut": "similar wording",
        "Genau: nur das Wort selbst. Ähnlich: auch längere Wörter, die es enthalten, und die Bildbeschreibungen.":
            "Exact: only the word itself. Similar: also longer words "
            "containing it, and the picture descriptions.",
        "Starten Sie BILDERKartei danach neu – erst dann wird erneut nachgesehen.":
            "Restart BILDERKartei afterwards – only then is it checked again.",
        "Liste einengen …": "Narrow the list …",
        "Zeigt nur Schlagwörter, die das Eingetippte enthalten. Sucht noch nichts – dafür das Schlagwort anklicken.":
            "Shows only keywords containing what you type. Does not search "
            "yet – click the keyword for that.",
        "Anklicken zum Suchen, noch einmal klicken zum Abwählen. Mehrere ergeben zusammen weniger Bilder – gezeigt wird, was alle trägt, etwa »oktober« und »2026«.":
            "Click to search, click again to deselect. Several together give "
            "fewer pictures – shown is what carries all of them, for instance "
            "“october” and “2026”.",
        "{zahl} mit ihrer Rohdatei zusammengeführt":
            "{zahl} merged with their raw file",
        # -- Knöpfe, die überall vorkommen -----------------------------
        "Abbrechen": "Cancel",
        "Weiter": "Continue",
        "Schließen": "Close",
        "Speichern": "Save",
        "Entfernen": "Remove",
    }
}
