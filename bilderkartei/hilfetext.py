"""Was in der Hilfe steht – in beiden Sprachen.

Getrennt von der Oberfläche, aus zwei Gründen. Erstens lässt sich so
prüfen, dass beide Fassungen dieselben Abschnitte haben; eine Hilfe,
der auf Englisch ein Kapitel fehlt, ist schlechter als eine, die es
gar nicht gibt, weil niemand merkt, dass etwas fehlt. Zweitens ist
dieser Text nicht über `sprache.WOERTERBUCH` zu führen: Dort stehen
Beschriftungen, hier stehen Absätze, und ein Wörterbuch mit
fünfzeiligen Schlüsseln wäre unlesbar.

**Was hier steht, beantwortet Fragen – es zählt keine Knöpfe auf.**
Eine Hilfe, die »Der Knopf ›Verschlagworten‹ startet die
Verschlagwortung« sagt, hat dem nichts gegeben, der sie aufschlägt.
Die Abschnitte folgen deshalb dem, was im Umgang mit dem Programm
unklar bleibt: Was kostet Geld und was nicht. Warum ein gelöschtes
Schlagwort nicht zurückkommt. Was ein Stapel ist und warum er einen
Tag dauern darf.
"""

from __future__ import annotations

#: Je Abschnitt eine Überschrift und ihre Absätze.
#:
#: Die Reihenfolge ist die Reihenfolge im Fenster und folgt dem
#: zeitlichen Ablauf: erst der Anfang, dann das Verschlagworten, dann
#: das Suchen, zuletzt das Nachbessern.
ABSCHNITTE: dict[str, list[tuple[str, list[str]]]] = {
    "de": [
        (
            "Wie fange ich an?",
            [
                "Über <b>Ordner hinzufügen</b> nehmen Sie einen Ordner mit "
                "Fotos auf. BILDERKartei sieht sich an, was darin liegt, und "
                "merkt sich jede Bilddatei.",
                "<b>Es wird keine Datei kopiert, verschoben oder verändert.</b> "
                "Die Kartei verweist nur auf Ihre Bilder – sie liegen "
                "weiterhin genau dort, wo Sie sie abgelegt haben. Auch beim "
                "Entfernen eines Ordners aus der Kartei bleibt auf der "
                "Festplatte alles unberührt.",
                "Liegt dasselbe Foto an mehreren Stellen, erkennt "
                "BILDERKartei das am Inhalt und führt es als <i>ein</i> Bild "
                "mit mehreren Fundorten. Auch eine Rohdatei und das daraus "
                "entwickelte JPEG gelten als ein Bild – das geschieht beim "
                "Aufnehmen von selbst.",
                "In der Statuszeile unten steht deshalb zweierlei: "
                "<b>Bilder</b> sind verschiedene Aufnahmen, <b>Stellen</b> "
                "sind Dateien auf der Festplatte. Bezahlt wird je Bild, "
                "nicht je Datei.",
            ],
        ),
        (
            "Welche Schlagwörter kosten nichts?",
            [
                "<b>Monat, Jahr und Kamera</b> entstehen beim Aufnehmen des "
                "Ordners – ohne Anfrage und ohne Geld, denn sie stehen in "
                "der Datei.",
                "Deshalb können Sie sofort nach dem Einlesen nach Jahr oder "
                "Kamera suchen, lange bevor irgendetwas bezahlt wurde.",
                "<b>farbig</b> und <b>schwarzweiß</b> kosten ebenfalls "
                "nichts, kommen aber später: Dafür muss das Bild geöffnet "
                "und seine Farbigkeit gemessen werden, und das geschieht "
                "erst, wenn es zum Verschlagworten vorbereitet wird. Beim "
                "Aufnehmen würde es jeden Ordner um ein Vielfaches "
                "verlangsamen – gerade bei Rohdateien.",
                "Alles Weitere – was auf dem Bild zu sehen ist – muss eine "
                "Bilderkennung beurteilen, und das kostet.",
            ],
        ),
        (
            "Was kostet das Verschlagworten?",
            [
                "Vor jedem Lauf zeigt BILDERKartei an, womit zu rechnen ist. "
                "Die Summe ist eine <b>Schätzung</b>: Was ein Bild wirklich "
                "kostet, hängt davon ab, wie viel die Bilderkennung dazu zu "
                "sagen hat.",
                "Bezahlt wird <b>einmal je Bild</b>. Danach gehören die "
                "Schlagwörter Ihnen; Suchen und Blättern kosten nie etwas. "
                "Ein Bild, das an fünf Stellen liegt, wird einmal "
                "verschlagwortet und einmal bezahlt.",
                "Sie brauchen dafür einen eigenen Zugangsschlüssel und "
                "Guthaben. Beides richten Sie unter <b>Einstellungen ▸ Zugangsschlüssel</b> "
                "ein; dort steht auch, wo Sie den Schlüssel bekommen.",
            ],
        ),
        (
            "Was ist ein Stapel?",
            [
                "Ein Stapel ist derselbe Auftrag zum <b>halben Preis</b>, nur "
                "nicht sofort. Die Bilder werden gesammelt abgegeben und "
                "später abgeholt.",
                "Meist ist das in unter einer Stunde erledigt; zugesichert "
                "sind 24 Stunden. <b>Sie können das Programm in der "
                "Zwischenzeit schließen.</b> Der Stapel läuft weiter, und "
                "beim nächsten Start wird nachgesehen – über <b>Nach dem "
                "Stapel sehen</b> auch jederzeit von Hand.",
                "Nichts wird doppelt eingereicht und doppelt bezahlt: Was "
                "unterwegs ist, steht in der Kartei und nicht im "
                "Arbeitsspeicher.",
            ],
        ),
        (
            "Wie suche ich?",
            [
                "Tippen Sie in das Suchfeld, was Sie suchen. <b>Mehreres "
                "trennen Sie mit Komma</b> – dann werden nur Bilder gezeigt, "
                "die alles davon tragen, etwa <i>oktober, 2026</i>.",
                "Oder klicken Sie links in der Liste auf ein Schlagwort. "
                "Mehrere wählen Sie mit gedrückter Strg-Taste.",
                "Gesucht wird in <b>beiden Sprachen</b> zugleich: Wer "
                "<i>mountain</i> eingibt, findet dieselben Bilder wie bei "
                "<i>berg</i>.",
            ],
        ),
        (
            "Schlagwörter selbst ändern",
            [
                "Am einzelnen Bild können Sie rechts Schlagwörter "
                "<b>hinzufügen</b> und <b>entfernen</b>. Mehrere auf einmal "
                "tippen Sie mit Komma getrennt ein.",
                "<b>Entfernt wird nur an diesem einen Bild.</b> Das "
                "Schlagwort selbst bleibt in der Kartei und an allen anderen "
                "Bildern stehen.",
                "<b>Was Sie entfernen, kommt nicht zurück</b> – auch dann "
                "nicht, wenn das Bild später erneut verschlagwortet wird "
                "oder der Ordner neu eingelesen wird. BILDERKartei merkt "
                "sich Ihre Entscheidung und zeigt sie unter der Liste an. "
                "Fügen Sie dasselbe Schlagwort wieder hinzu, gilt die "
                "Sperre als aufgehoben.",
            ],
        ),
        (
            "Schlagwörter aufräumen",
            [
                "Mit der Zeit sammeln sich Begriffe, die dasselbe meinen – "
                "<i>berg</i> und <i>gebirge</i>. Über <b>Schlagwörter "
                "aufräumen</b> werden solche Gruppen vorgeschlagen; Sie "
                "entscheiden, was zusammengelegt wird.",
                "Die Bilder behalten dabei ihre Zuordnung – sie stehen "
                "danach unter dem Hauptbegriff. <b>Wer nach dem alten Wort "
                "sucht, findet sie weiterhin.</b>",
                "Das kostet fast nichts, weil dabei keine Bilder "
                "verschickt werden, sondern nur die Wortliste.",
            ],
        ),
        (
            "Sicherungen",
            [
                "Ihre Bilder sind nicht in Gefahr – sie werden nie "
                "angefasst. Gefährdet ist die <b>Arbeit daran</b>: die "
                "Schlagwörter, für die Sie bezahlt haben.",
                "Deshalb legt BILDERKartei vor jedem größeren Eingriff eine "
                "Sicherung der Kartei an und prüft sie gleich nach. Ältere "
                "werden mit der Zeit ausgedünnt, die jüngsten bleiben.",
            ],
        ),
        (
            "Sprache",
            [
                "Unter <b>Einstellungen ▸ Sprache</b> schalten Sie zwischen Deutsch und "
                "Englisch um. Die Umstellung gilt ab dem nächsten Start.",
                "Die Schlagwörter schalten mit: Aus <i>Oktober</i> wird "
                "<i>October</i>. Gesucht wird weiterhin in beiden Sprachen, "
                "gleich welche eingestellt ist.",
            ],
        ),
    ],
    "en": [
        (
            "How do I start?",
            [
                "Use <b>Add folder</b> to take in a folder of photos. "
                "BILDERKartei looks at what is inside and remembers every "
                "picture file.",
                "<b>No file is copied, moved or changed.</b> The index only "
                "points to your pictures – they stay exactly where you put "
                "them. Even removing a folder from the index leaves "
                "everything on disk untouched.",
                "If the same photo sits in several places, BILDERKartei "
                "recognises this by its content and keeps it as <i>one</i> "
                "picture in several locations. A raw file and the JPEG "
                "developed from it also count as one picture – this happens "
                "automatically while adding.",
                "That is why the status bar says two things: "
                "<b>pictures</b> are distinct shots, <b>places</b> are files "
                "on disk. You pay per picture, not per file.",
            ],
        ),
        (
            "Which keywords are free?",
            [
                "<b>Month, year and camera</b> are created while adding the "
                "folder – no request, no money, because they are in the "
                "file.",
                "So you can search by year or camera right after reading the "
                "files in, long before anything has been paid for.",
                "<b>colour</b> and <b>black and white</b> are free too, but "
                "they come later: the picture has to be opened and its "
                "colourfulness measured, and that happens only when it is "
                "prepared for keywording. Doing it while adding would slow "
                "every folder down many times over – raw files above all.",
                "Everything else – what can be seen in the picture – has to "
                "be judged by image recognition, and that costs money.",
            ],
        ),
        (
            "What does adding keywords cost?",
            [
                "Before every run, BILDERKartei shows what to expect. The "
                "sum is an <b>estimate</b>: what a picture really costs "
                "depends on how much the image recognition has to say about "
                "it.",
                "You pay <b>once per picture</b>. After that the keywords "
                "are yours; searching and browsing never cost anything. A "
                "picture stored in five places is described once and paid "
                "for once.",
                "You need your own access key and credit for this. You set "
                "both up under <b>Settings ▸ Access key</b>, where it also says where "
                "to get the key.",
            ],
        ),
        (
            "What is a batch?",
            [
                "A batch is the same job at <b>half the price</b>, just not "
                "straight away. The pictures are handed over together and "
                "collected later.",
                "Usually this is done in under an hour; 24 hours are "
                "guaranteed. <b>You can close the program meanwhile.</b> The "
                "batch keeps running and is checked at the next start – and "
                "at any time by hand via <b>Check batch</b>.",
                "Nothing is submitted and paid for twice: what is on its way "
                "is recorded in the index, not in memory.",
            ],
        ),
        (
            "How do I search?",
            [
                "Type what you are looking for into the search field. "
                "<b>Separate several terms with commas</b> – then only "
                "pictures carrying all of them are shown, for instance "
                "<i>october, 2026</i>.",
                "Or click a keyword in the list on the left. Select several "
                "while holding the Ctrl key.",
                "The search covers <b>both languages</b> at once: typing "
                "<i>berg</i> finds the same pictures as <i>mountain</i>.",
            ],
        ),
        (
            "Changing keywords yourself",
            [
                "On the single picture you can <b>add</b> and <b>remove</b> "
                "keywords on the right. Type several at once separated by "
                "commas.",
                "<b>Removing affects this one picture only.</b> The keyword "
                "itself stays in the index and on all other pictures.",
                "<b>What you remove does not come back</b> – not even when "
                "the picture is described again later or the folder is read "
                "in afresh. BILDERKartei remembers your decision and shows "
                "it below the list. Add the same keyword again and the block "
                "is lifted.",
            ],
        ),
        (
            "Tidying up keywords",
            [
                "Over time, terms accumulate that mean the same thing – "
                "<i>mountain</i> and <i>range</i>. <b>Tidy up keywords</b> "
                "suggests such groups; you decide what gets merged.",
                "The pictures keep their assignment – they then appear under "
                "the main term. <b>Anyone searching for the old word still "
                "finds them.</b>",
                "This costs almost nothing, because no pictures are sent, "
                "only the list of words.",
            ],
        ),
        (
            "Backups",
            [
                "Your pictures are not at risk – they are never touched. "
                "What is at risk is the <b>work on them</b>: the keywords "
                "you paid for.",
                "That is why BILDERKartei makes a backup of the index before "
                "every larger change and checks it right afterwards. Older "
                "ones are thinned out over time, the most recent ones stay.",
            ],
        ),
        (
            "Language",
            [
                "Use <b>Settings ▸ Language</b> to switch between German and English. "
                "The change takes effect at the next start.",
                "The keywords switch along: <i>Oktober</i> becomes "
                "<i>October</i>. The search still covers both languages, "
                "whichever one is set.",
            ],
        ),
    ],
}


def fuer(kuerzel: str) -> list[tuple[str, list[str]]]:
    """Die Abschnitte in dieser Sprache, mit Deutsch als Rückfall."""
    return ABSCHNITTE.get(kuerzel) or ABSCHNITTE["de"]


def als_html(kuerzel: str) -> str:
    """Die Hilfe als HTML – das versteht Qts Textanzeige unmittelbar.

    Keine Stilangaben: Schrift und Farben kommen aus der Oberfläche,
    und eine Hilfe, die ihre eigene Schriftgröße mitbringt, ignoriert
    die Einstellung des Anwenders.
    """
    teile = []
    for ueberschrift, absaetze in fuer(kuerzel):
        teile.append(f"<h2>{ueberschrift}</h2>")
        teile.extend(f"<p>{absatz}</p>" for absatz in absaetze)
    return "\n".join(teile)
