# TODO

Offene Punkte für BILDERKartei. Erledigtes wandert ins
[CHANGELOG.md](CHANGELOG.md), nicht in eine Häkchenliste.

## Als Nächstes dran (Montag, 01.12.2026)

1. **`datenbank.py`** – SQLite mit WAL, Schema für Dateien, Tags und
   Kategorien. Die Tabelle `datei` steht im Entwurf (Pfad, Größe,
   Kopf-Hash, Dateityp, `endung_passt`, Aufnahmezeit, Kamera). Dazu
   Tabellen für Tags in beiden Sprachen und eine Alias-Tabelle für
   zusammengelegte Begriffe.
2. **`sicherung.py`** – über `sqlite3.Connection.backup()`, **nicht**
   über Dateikopie. Eine laufende Datenbank mit `cp` zu sichern erzeugt
   eine in sich widersprüchliche Datei, die beim Zurücksichern erst
   Jahre später auffällt; genau das ist bei MailBurg passiert.
   Rücksicherungsprobe gehört in die Tests.
3. **`vorschau.py`** – RAW-Vorschau über
   `exiftool -b -PreviewImage -JpgFromRaw`, Rückfall auf
   `darktable-cli`, für JPEG/PNG direkt über Pillow.
4. **`verschlagwortung.py`** – Claude-API, Schema mit zweisprachigen
   Tagpaaren, Kostenschätzung vor dem Start.
5. **Das Fenster.**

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
