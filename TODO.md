# TODO

Offene Punkte für BILDERKartei. Erledigtes wandert ins
[CHANGELOG.md](CHANGELOG.md), nicht in eine Häkchenliste.

## Als Nächstes dran

1. **Der erste echte Lauf mit einem Schlüssel.** Alles andere steht;
   geprüft ist es gegen einen nachgestellten Dienst, also gegen eigene
   Annahmen. Erst der echte Lauf zeigt, ob das Schema angenommen wird
   und die Schlagwörter brauchbar sind.
2. **Mehr als 1000 Bilder auf einmal** als Stapel: Zurzeit wird bei
   `STAPEL_GROESSE` abgeschnitten, ein zweiter Stapel muss von Hand
   aufgegeben werden. Automatisch nachlegen wäre der nächste Schritt.
3. **Tests für die Oberfläche** – bisher ist sie nur durch
   `lesbarkeit.py`, einen Durchstich und von Hand geprüft.

## Offen und noch nicht entschieden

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

- Tags in die Bilddateien schreiben (XMP/IPTC), damit Digikam und
  Shotwell sie mitlesen. Bewusst nicht im ersten Wurf: Die Kartei ist
  die Wahrheit, und in RAW-Dateien wird nicht geschrieben.
- Zusammenlegen ähnlicher Tags als eigener, billiger Durchgang ohne
  Bilder.
- Dubletten – überschneidet sich mit PUTZKolonne, erst klären, wo es
  hingehört.
