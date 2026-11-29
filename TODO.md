# TODO

Offene Punkte für BILDERKartei. Erledigtes wandert ins
[CHANGELOG.md](CHANGELOG.md), nicht in eine Häkchenliste.

## Als Nächstes dran

1. **`verschlagwortung.py`** – Claude-API, Schema mit zweisprachigen
   Tagpaaren, Kostenschätzung vor dem Start. Einzelabfrage über
   `messages.parse()`, Batch-Weg für den Erstlauf (halber Preis).
2. **Das Fenster.** Ein Fenster, PySide6: Ordner wählen, Bilder suchen,
   Kosten sehen, verschlagworten, nach Tags durchsuchen, im
   Bildbearbeitungsprogramm öffnen.
3. **`werkzeuge/lesbarkeit.py`** aus MailBurg übernehmen – prüft jedes
   Fenster bei 9 bis 24 pt auf abgeschnittenen Text. Gehört in die CI,
   nicht in die Erinnerung.
4. **CI-Workflow**, AppStream, Desktop-Datei, README in beiden Sprachen.

## Offen und noch nicht entschieden

- **Wo liegt das Testarchiv?** Für die RAW-Vorschau werden Dateien
  mehrerer Hersteller gebraucht. Bis dahin ist die Extraktion
  *behauptet, nicht geprüft* – belegt sind nur die Formatliste von
  exiftool und die dokumentierten Tags.
- **Wie viele Bilder sind es ungefähr?** Davon hängt ab, ob der
  Erstlauf über die Batch-Verarbeitung geht (halber Preis) und was er
  kostet.
- **API-Schlüssel**, sobald die Verschlagwortung ans Netz soll. Bis
  dahin wird gegen einen nachgestellten Dienst gebaut.
- **Modellwahl.** Eingetragen ist `claude-opus-4-8`. `claude-haiku-4-5`
  kostet ein Fünftel pro Token und reicht für reines Verschlagworten
  vermutlich aus – das ist Stephans Entscheidung, nicht meine, und der
  Wechsel ist eine Zeile.

## Nicht geprüft

- **Die Paketnamen für Windows und macOS** in `werkzeuge.py` stehen auf
  `geprueft=False`. `winget install --id OliverBetz.ExifTool` und
  `brew install exiftool` sind aus dem Gedächtnis und an keinem
  solchen Rechner nachgesehen. Eine Zeile zum Kopieren, die nicht
  funktioniert, kostet mehr Zeit als keine Zeile.
- **Windows und macOS überhaupt.** Geschrieben ist alles
  plattformunabhängig, gelaufen ist es nur unter Linux. Besonders
  heikel: das Aufräumen von Testverzeichnissen mit offener
  SQLite-Datei – unter Windows scheitert das mit `WinError 32`, und bei
  MailBurg blieb deswegen fünf Wochen ein echter Befund liegen. Die
  Datenbankverbindungen gehören von Anfang an ausdrücklich geschlossen,
  nicht dem Aufräumer überlassen.
- **`.icns` für macOS** fehlt. Pillow schreibt das Format nur
  eingeschränkt; zu klären, ob ein PNG-Satz reicht.

## Später

- Tags in die Bilddateien schreiben (XMP/IPTC), damit Digikam und
  Shotwell sie mitlesen. Bewusst nicht im ersten Wurf: Die Kartei ist
  die Wahrheit, und in RAW-Dateien wird nicht geschrieben.
- Zusammenlegen ähnlicher Tags als eigener, billiger Durchgang ohne
  Bilder.
- Dubletten – überschneidet sich mit PUTZKolonne, erst klären, wo es
  hingehört.
