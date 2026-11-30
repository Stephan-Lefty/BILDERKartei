# TODO

Offene Punkte für BILDERKartei. Erledigtes wandert ins
[CHANGELOG.md](CHANGELOG.md), nicht in eine Häkchenliste.

## Als Nächstes dran (30.11.2026)

1. **Die 30er-Probe laufen lassen.** Der Schlüssel liegt seit dem
   29.11. vor, der erste echte Aufruf über ein Bild ist durch: Schema
   angenommen, Antwort brauchbar (»distel, samenstand, gegenlicht«),
   0,048 Cent. Die Probe wurde dann angehalten, um die Gattungen noch
   mit aufzunehmen – sie wären nachträglich nur durch einen zweiten
   bezahlten Durchlauf zu bekommen.
2. **farbig/schwarzweiß aus dem Bild messen.** Beschlossen am 29.11.,
   noch nicht gebaut. Gehört *nicht* zu den Gattungen: Die Sättigung
   sagt es eindeutig, das ist verlässlicher als ein Modell, kostet
   nichts und gilt auch für Bilder, die nie durch Claude gehen – wie
   schon Monat, Jahr und Kamera.
3. **Die freien Schlagwörter hinterher bündeln.** Stephans Frage vom
   29.11. Das Aufräum-Werkzeug steht; sinnvoll wird es erst, wenn
   genug Schlagwörter da sind, also nach dem großen Lauf.

## Offen und noch nicht entschieden

- **Es gibt keine Hilfe im Programm.** Nur README und Docstrings – wer
  im Programm nicht weiterkommt, klickt aber auf »Hilfe« und nicht auf
  GitHub. Zu erklären wären mindestens: welche Schlagwörter nichts
  kosten (Monat, Jahr, Kamera, farbig/schwarzweiß), dass Entferntes
  nicht zurückkommt, und was ein Stapel ist.

- **Der Stapelweg ist nie gegen die echte API gelaufen.** Der
  Einzelweg seit dem 29.11. schon. Die sechs Pakete à 1000 sind damit
  weiterhin nur gegen nachgebaute Antworten geprüft.
- **»foto« als Schlagwort.** Stand im ersten echten Lauf in der
  Antwort und passt auf jedes Bild. Der Systemprompt untersagt es
  jetzt samt »bild«, »aufnahme«, »fotografie« – ob das reicht, zeigt
  erst die Probe.

- **Rohdateien anderer Hersteller.** Am 29.11.2026 an 407 Sony-ARW
  geprüft, fehlerfrei. Canon, Nikon, Fuji und die übrigen sind damit
  *noch nicht* belegt – der Weg über die eingebettete Vorschau ist bei
  allen derselbe, aber geprüft ist nur einer.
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

- Den lokalen Weg an einem echten Ollama erproben. Gebaut und gegen die
  Schnittstelle geschrieben, **nie gelaufen** – auf diesem Rechner ist
  kein Ollama installiert.
- Stapel gibt es nur bei Claude. Lokal rechnet ohnehin eines nach dem
  anderen.

- Tags in die Bilddateien schreiben (XMP/IPTC), damit Digikam und
  Shotwell sie mitlesen. Bewusst nicht im ersten Wurf: Die Kartei ist
  die Wahrheit, und in RAW-Dateien wird nicht geschrieben.
- Dubletten – überschneidet sich mit PUTZKolonne, erst klären, wo es
  hingehört.
