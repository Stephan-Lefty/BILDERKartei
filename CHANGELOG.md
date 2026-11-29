# Änderungen

Alle nennenswerten Änderungen an BILDERKartei. Das Format folgt
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die
Versionsnummern folgen [Semantic Versioning](https://semver.org/lang/de/).

## [Unveröffentlicht]

### Neu

- **Stapelverarbeitung** – halber Preis, mit automatischem Nachlegen:
  Ein Stapel fasst 1000 Bilder, bei mehr werden so viele aufgegeben wie
  nötig. Das Abholen geht alle offenen durch; wer noch rechnet, bleibt
  stehen. Ein Stapel überlebt das
  Programm: Seine Kennung steht in der Kartei, und beim nächsten Start
  wird nachgesehen statt neu eingereicht. Eingereichte Bilder gelten
  nicht mehr als offen, damit sie nicht ein zweites Mal bezahlt werden.
- **Zweiter Weg ohne Kosten: ein lokales Modell.** Über Ollama, mit
  derselben Schnittstelle wie Claude – die Oberfläche merkt den
  Unterschied nicht. Keine neue Abhängigkeit, angesprochen über
  `urllib`.
- **Ein Dialog, der beide Wege erklärt**, mit ihren Nachteilen und den
  Kosten als Zahl statt als Wort. Bei Claude steht dort, was dieses
  Archiv einmalig kostet; bei lokal, dass es gröbere Schlagwörter gibt
  und länger dauert.
- **Zugangsschlüssel im Programm eingeben** statt in der Shell.
- **Schlagwörter aufräumen**: Ein Durchgang ohne Bilder sucht Begriffe,
  die dasselbe meinen (»berg«, »gebirge«, »bergkette«), und legt sie auf
  Bestätigung zusammen – Haken für Haken, nicht automatisch. Kostet
  einen Bruchteil eines Bilddurchgangs, weil nur die Wortliste
  verschickt wird.
- **Großansicht** in einem eigenen Fenster – die begründete Ausnahme
  von »ein Fenster«: Ein Detailblick ist kein Arbeitsschritt, sondern
  ein Danebenhalten, und soll neben dem Hauptfenster stehen bleiben
  können. Doppelklick, Pfeiltasten zum Blättern, F11 für Vollbild. Bei
  Rohdateien kommt die eingebettete Vorschau der Kamera zum Einsatz
  (bei Sony rund 1616 × 1080 Punkte statt der 128 in der Liste).
- **Ordnerliste mit Bildzahl** in der linken Spalte. Anklicken zeigt
  nur die Bilder dieses Ordners; der Statustipp nennt zusätzlich, wie
  viele davon verschlagwortet und wie viele nicht auffindbar sind.

### Geprüft

- **Einlesen und Vorschau an einem echten Archiv**: 809 Bilder, davon
  407 Sony-Rohdateien (ARW), ohne einen einzigen Fehler. 170
  Millisekunden je Bild im Schnitt; Rohdateien sind dabei schneller als
  JPEG, weil die eingebettete Vorschau schon klein ist.
- Damit ist der Vorbehalt »Rohdaten-Vorschau nicht an echten
  Kameradateien gelaufen« ausgeräumt – für Sony. Andere Hersteller
  bleiben offen.

### Geändert

- **Das Modell ist Haiku 4.5** (Stephans Entscheidung vom 29.11.2026).
  Gemessen rund 5,50 US-Dollar je tausend Bilder statt etwa 27 mit
  Opus 4.8.
- `HOECHSTE_KANTE` steht damit auf 1568 statt 2576 Punkten: Haiku nimmt
  keine größeren Bilder an, und ein zu großes wird auf der Gegenseite
  verkleinert – bezahlt wird trotzdem, was ankam.

### Behoben

- **`zusammenlegen` legte nichts zusammen, was schon da war.** Die
  Funktion setzte nur die Hauptform für *künftige* Verschlagwortungen;
  bestehende Bilder blieben am alten Begriff hängen, und die Suche nach
  der Hauptform fand sie nicht. Bei einem bereits verschlagworteten
  Archiv – also im eigentlichen Anwendungsfall – bewirkte sie nichts.
  Die Tests prüften in der umgekehrten Reihenfolge und waren grün.
- **Zusammengelegte Begriffe blieben nicht auffindbar.** Der Docstring
  versprach es, die Suche konnte es nicht. Jetzt findet »gebirge« die
  Bilder, die unter »berg« stehen.
- **`HOECHSTE_KANTE` galt auch für den Bildschirm.** Die Grenze sagt,
  was die Bilderkennung annimmt; auf die Anzeige hat sie keinen Bezug.
  Die Großansicht forderte 2400 Punkte an und bekam 1568 – eine
  Konstante mit einem Zweck, angewandt an einer Stelle mit einem
  anderen. Aufgefallen beim Ausprobieren an einem echten Bild, nicht im
  Test.
- Pillow warnte bei jedem zweiten Sony-JPEG »malformed MPO file«. Die
  Datei wird danach klaglos gelesen; die Warnung ist unterdrückt. Eine
  Warnung, die nichts bedeutet und ständig erscheint, bringt niemanden
  dazu, genauer hinzusehen.

## [0.1.0] – 2026-11-29

Der erste Stand. **Noch nicht für den Alltag gedacht** – siehe die
Vorbehalte unten.

### Neu

- **Die Kartei.** Bilder werden verschlagwortet, ohne dass eine Datei
  kopiert, verschoben oder verändert wird. Inhalt und Fundort sind
  getrennt: Dieselbe Aufnahme an mehreren Orten wird einmal
  verschlagwortet und einmal bezahlt.
- **Formaterkennung am Dateiinhalt**, nicht an der Endung. Rohdaten von
  Canon, Nikon, Sony, Fuji, Olympus, Panasonic, Pentax, Leica, Samsung,
  Sigma, Hasselblad, Phase One, Epson, Kodak, Minolta, Mamiya, Leaf und
  GoPro sowie DNG.
- **Zweisprachige Schlagwörter.** Jedes entsteht als Paar aus deutscher
  und englischer Form; ähnliche lassen sich auf eine Hauptform
  zusammenlegen, ohne dass die alte Schreibweise verlorengeht.
- **Ein Fenster** mit Schlagwortliste, Bilderliste mit Vorschau und dem
  ausgewählten Bild samt seinen Tags.
- **Öffnen im eigenen Bildbearbeitungsprogramm** – darktable, GIMP,
  RawTherapee, digiKam und weitere werden selbst gefunden. Ein Programm
  für alles, die Ausnahme für Rohdateien ist optional.
- **Sicherung der Kartei** über die Sicherungsschnittstelle von SQLite,
  mit Probe direkt danach und Ausdünnung nach Alter.
- **Kostenanzeige vor dem Verschlagworten.** Die Summe steht im Fenster,
  bevor etwas ausgelöst wird.

### Noch nicht geprüft

- Die **Rohdaten-Vorschau** ist an echten Kameradateien nicht gelaufen.
  Belegt sind die Formatliste von exiftool und die dokumentierten Tags.
- **Windows und macOS**: plattformunabhängig geschrieben, nur unter Linux
  gelaufen.
- Das **Verschlagworten an der echten Schnittstelle**. Geprüft ist es
  gegen einen nachgestellten Dienst – also gegen eigene Annahmen.
- Die Nachrüstbefehle für exiftool unter **Windows und macOS** stehen im
  Quelltext ausdrücklich auf `geprueft=False`.

### Nebenbei festgehalten

- Die Icon-Vorlage hat **keine scharfe Kante** – das Quadrat ist weich in
  einen Leuchtschein derselben Farbe geblendet. Vier Messversuche
  ergaben vier verschiedene Breiten zwischen 963 und 1073 Punkten; die
  Zuschnittwerte sind deshalb abgelesen und am Ergebnis geprüft.
- Der Knopf »Im Bildbearbeitungsprogramm öffnen« wurde als
  »n Bildbearbeitungsprogramm öffne« abgeschnitten. Aufgefallen ist das
  nur an einem Bildschirmfoto. Daraus entstand `werkzeuge/lesbarkeit.py`,
  das jedes Fenster bei fünf Schriftgrößen nachmisst.

[Unveröffentlicht]: https://github.com/Stephan-Lefty/BILDERKartei/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Stephan-Lefty/BILDERKartei/releases/tag/v0.1.0
