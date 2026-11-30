# CLAUDE.md

Landkarte des Repositorys. Ergänzt [TODO.md](TODO.md), wiederholt sie nicht.

## Hier war Schluss (Stand 2026-11-29, Samstag) – der erste Tag

Angelegt aus einer Frage: *»Können wir mit Claude ein KI-Tool bauen, was
sich Bilder anschaut und diese mit Tags versieht und nach Kategorien
sortiert?«* Weitergeht es **Montag, 01.12.2026**; der Einstieg steht
oben in der TODO.

### Was das Programm ist – und was der Name sagt

Eine **Kartei**, kein Album. Karteikarten liegen nicht im Archiv, sie
verweisen darauf. Keine Bilddatei wird kopiert, verschoben oder
verändert; die Datenbank trägt die Wahrheit und wird deshalb gesichert.
Der Name macht diese Entscheidung von außen sichtbar.

### Vier Festlegungen, die nicht ohne ihren Grund aufgemacht werden sollten

**Der Inhalt entscheidet, nicht die Dateiendung.** In jedem gewachsenen
Archiv liegt eine `.jpg`, die ein PNG ist, und Hersteller nennen RAW
gelegentlich `.tif`. Weicht die Endung vom Inhalt ab, ist das ein
Befund für den Anwender – umbenannt wird nichts.

**Wiedererkannt wird über Größe plus Hash des ersten Megabytes**, nicht
über den Pfad und nicht über die ganze Datei. Ein verschobenes Bild
soll nicht erneut verschlagwortet (und bezahlt) werden; bei 50-MB-RAWs
ist der Teil-Hash der Unterschied zwischen Minuten und Stunden, und im
ersten Megabyte stehen Modell, Seriennummer und Aufnahmezeit.

**RAW geht über die eingebettete Vorschau**, nicht über Entwicklung.
`exiftool -b -PreviewImage -JpgFromRaw` liefert in Millisekunden ein
JPEG; `darktable-cli` bleibt der Rückfall für Dateien ohne Vorschau.
Die Claude-API nimmt ohnehin nur JPEG, PNG, GIF und WebP.

**Ein Bildbearbeitungsprogramm für alles, die RAW-Ausnahme optional.**
Zwei gleichrangige Felder zwängen jeden zu zwei Entscheidungen, auch
den, dem eine reicht. Gefunden wird, nicht geraten – ein geratener Pfad
sieht eingerichtet aus und tut nichts.

### Das Icon, und warum es nicht gemessen wurde

Stephans Vorlage liegt als `assets/BILDERKartei.png` (1536×1024).
`werkzeuge/icon.py` macht daraus elf Dateien; **wer die Vorlage ändert,
lässt das Skript erneut laufen.**

Beim Zuschneiden kam ein Befund heraus, der festgehalten gehört: **Die
Vorlage hat keine scharfe Kante.** Das blaue Quadrat ist weich in einen
Leuchtschein derselben Farbe übergeblendet. Ein Gradientenscan findet
dort nichts, und jede Schwellwertmessung liefert je nach Bildzeile eine
andere Breite – gemessen zwischen 963 und 1073 Punkten. Nach vier
Messversuchen war die schnellere Methode: zuschneiden, ansehen,
korrigieren. *Wo nichts zu messen ist, ist eine Messung keine
Grundlage, sondern eine Ausrede für vier Anläufe.*

Dasselbe beim Eckradius: 0,14 und 0,18 ließen schwarze Zwickel stehen,
0,26 rundet stärker als die Vorlage. 0,22 deckt den Grund und trifft
die Form.

**Der Verlauf liegt seit dem 29.11. auf den Palettenwerten**
(`BLAU_HELL` oben nach `BLAU_TIEF` unten, senkrecht über die volle
Höhe), auf Stephans Entscheidung. Die Vorlage trug `#0177f8` nach
`#0137c1` – dieselbe Idee, ein paar Nuancen daneben, und ein Icon,
dessen Blau nicht das Blau der Oberfläche ist, sieht nach Versehen aus.
Umgesetzt über den **Rotkanal als Weißmaske**: Im Blau liegt er bei 1
bis 2, im Weiß der Formen bei 254. Das trennt die Flächen samt weichen
Kanten exakt; eine Schwellwertmaske erzeugte Treppen und Farbsäume.
Nebeneffekt: Die dunklen Kantenreste der Vorlage sind weg, weil der
Grund neu gezeichnet und nicht freigestellt wird.

### Der teuerste Fehler des ersten Tages: der Rückweg

`install.sh --entfernen` löschte `$ZIEL` – und darin liegt neben der
Umgebung auch **die Kartei samt Sicherungen**. Zwei Zeilen später meldete
dasselbe Skript: »Ihre Kartei wurde nicht gelöscht.«

Eine Meldung, die das Gegenteil dessen sagt, was das Skript tut, und ein
Datenverlust, der nicht wiedergutzumachen ist: Die Verschlagwortung
mehrerer tausend Bilder kostet Geld und Stunden, die Bilddateien selbst
hätten überlebt – die Arbeit daran nicht.

**Gefunden hat das nur der Probelauf des Rückwegs.** Der wird gebaut und
nie benutzt, bis ihn jemand braucht; bei MailBurg war es derselbe Befund
mit dem Restore. Seitdem gilt: *Deinstallieren gehört zum Test.*
Entfernt wird jetzt `$VENV`, und der Hinweis auf die Kartei erscheint
nur, wenn es sie wirklich gibt.

### Aufbau

```
bilderkartei/
├── __init__.py          Fassungsnummer, Programmname
├── farben.py            die gemeinsame Palette – aus MailBurg kopiert
├── pfade.py             wo Kartei, Einstellungen und Vorschauen liegen
├── sprache.py           Deutsch/Englisch für Oberfläche und Meldungen
├── hilfetext.py         was in der Hilfe steht, in beiden Sprachen
├── werkzeuge.py         exiftool und darktable-cli: da? wie nachrüsten?
├── erkennung.py         was eine Datei wirklich ist, Fingerabdruck, Durchlauf
├── vorschau.py          JPEG fürs Modell und für den Bildschirm, RAW inbegriffen
├── farbpruefung.py      farbig oder schwarzweiß – gemessen, nicht gefragt
├── kameranamen.py       Modellcode zu Klarname (fc7703 → Drohnenaufnahme)
├── mehrzahl.py          Einzahl/Mehrzahl und Umlautvarianten finden
├── datenbank.py         die Kartei: Schema, Suche, Schlagwörter, Stapel
├── sicherung.py         Connection.backup(), prüfen, ausdünnen, zurückholen
├── zugang.py            der Schlüssel, 0600, nie in der Shell
├── verschlagwortung.py  Claude: Schema, Kosten, Stapel, Aufräumen
├── lokal.py             Ollama als zweiter, kostenloser Weg
├── dienst.py            die einzige Stelle, die zwischen beiden wählt
├── bildbearbeitung.py   darktable, GIMP & Co. finden, merken, starten
└── ui/
    ├── app.py           Start, Sprache, Meldung wenn PySide6 fehlt
    ├── hauptfenster.py  drei Spalten: Ordner+Schlagwörter, Bilder, Einzelbild
    ├── bausteine.py     Maße aus der Schrift, Palette, Fliesstext
    ├── vorschaubilder.py Kacheln im Faden, Zwischenspeicher mit Fassung
    ├── grossansicht.py  ein Bild in einem eigenen Fenster
    ├── hilfe.py         das Hilfefenster (F1)
    ├── arbeit.py        die langen Läufe in eigenen Fäden
    ├── dienstwahl.py    Claude oder lokal, mit den Kosten als Zahl
    ├── schluessel.py    Zugangsschlüssel eingeben
    ├── programmwahl.py  Bildbearbeitung wählen
    └── aufraeumen.py    Schlagwörter zusammenlegen

werkzeuge/   icon.py, lesbarkeit.py, probelauf.py, stapellauf.py,
             kameras_nachziehen.py, farben_nachtragen.py,
             zwillinge_zusammenfuehren.py, mehrzahl_zusammenlegen.py
assets/      Vorlage, erzeugte Icons, farben.md
```

### Was am ersten Tag nachgesehen und nicht geraten wurde

- `exiftool 13.55`, `dcraw`, `darktable-cli`, ImageMagick, Pillow 13.0
  und numpy sind da; `rawpy`, `pyexiv2`, `anthropic` fehlen.
- Die RAW-Formatliste stammt aus `exiftool -listr`, nicht aus dem
  Gedächtnis: Canon, Nikon, Sony, Fuji, Olympus, Panasonic, Pentax,
  Leica, Samsung, Sigma, Hasselblad, Phase One, Epson, Kodak, Minolta,
  Mamiya, Leaf, GoPro, DNG.
- Auf Arch liefert `perl-image-exiftool` das Programm
  (`pacman -Qo` gefragt). Die Namen für Windows und macOS stehen
  ausdrücklich auf `geprueft=False`.
- PySide6 **und** PyQt6 liegen beide in 6.12.0 vor. Genommen wird
  **PySide6** – dieselbe Begründung wie bei MailBurg: Das Projekt soll
  als Binärpaket verteilbar bleiben, und PyQt6 ist GPL.

### Gepflogenheiten

- Docstrings und Kommentare auf Deutsch, Bezeichner im Fachwortschatz
  des Programms ebenfalls (`erkennung.ansehen`, `bildbearbeitung.oeffnen`).
- Kommentare erklären das *Warum*, nicht das *Was*.
- Tests mit `unittest` in `tests/`, Methodennamen auf Deutsch.
- Fassung steht in `bilderkartei/__init__.py`, sonst nirgends.
- Keine echten Pfade, Adressen oder Bilddateien im Repository.
- Befehle zum Kopieren stehen auf einer eigenen Zeile **ohne
  Satzzeichen dahinter**. Ein mitkopiertes Komma hat bei MailBurg eine
  Installation scheitern lassen.

### Regeln von anderswo, die hier von Anfang an gelten

**Die Datenbank wird nicht mit `cp` gesichert.** `Connection.backup()`
schreibt auch bei laufendem Zugriff einen konsistenten Stand. Bei
MailBurg entstand aus der Dateikopie eine widersprüchliche Sicherung,
die sich selbst als heil meldete.

**Verbindungen werden ausdrücklich geschlossen.** Unter Windows
scheitert das Aufräumen eines Testverzeichnisses mit offener
SQLite-Datei an `WinError 32`; bei MailBurg blieb deswegen fünf Wochen
ein echter Befund liegen, weil der Testlauf ohnehin rot war.

**Ein Auffangnetz darf keine Auskunft erfinden.** Ein fehlendes
exiftool wirft, statt »keine Daten gefunden« zurückzugeben – ein
Traceback sieht aus wie ein Fehler und wird gemeldet, »nichts
gefunden« sieht aus wie ein Ergebnis und wird geglaubt.

**Jedes grafische Programm braucht eine AppStream-Datei im Paket**, an
der Stelle, an der jemand danach sucht (`/usr/share/metainfo/`), mit
`<pkgname>`. Ohne das erscheint es in keiner Software-Verwaltung.
