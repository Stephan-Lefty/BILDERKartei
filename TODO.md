# TODO

Offene Punkte für BILDERKartei. Erledigtes wandert ins
[CHANGELOG.md](CHANGELOG.md), nicht in eine Häkchenliste.

## Als Nächstes dran (Stand 02.12.2026, Fassung 0.2.0)

**Zuerst benutzen, dann bauen.** Stephans Entscheidung nach einem
Tag, an dem vier Meldungen »fertig« lauteten und es nicht waren.
Die gravierendsten Fehler hat er beim Benutzen gefunden, nicht ich
beim Testen – die 144 liegenden Porträts, die falsche Zahl neben
den Schlagwörtern, die Esel-Suche, das Schlagwort-Chaos.

Offen und unerprobt:

1. **Der lokale Weg über Ollama** ist nie gegen ein laufendes Modell
   gelaufen, nur gegen Tests mit nachgebauten Antworten.
2. **Windows und macOS** sind unerprobt. Bei den Rohdaten sind Sony
   (1791 ARW), Fuji (853 RAF) und DNG (77) durchgelaufen; andere
   Hersteller stehen weiter aus.
3. **64 Actioncam-Bilder liegen in der Datei selbst gedreht**, mit
   EXIF-Orientation 1. Das Programm kann das nicht wissen; die
   Beschreibung nennt es. Zu richten wäre es nur in der
   Bildbearbeitung.
4. **520 Paare aus Rohdatei und JPEG liegen noch unverbunden** in
   Stephans Kartei – aus Ordnern, die vor der automatischen
   Zusammenführung eingelesen wurden. Nachzuholen mit
   `werkzeuge/zwillinge_zusammenfuehren.py --schreiben`, wenn gerade
   kein anderer Lauf schreibt.

Erledigt seit 0.1.0 und deshalb hier gestrichen: Die abgeschnittenen
Antworten (Punkt 4 vom 30.11.) lagen an einer Antwortgrenze von 1500
Token bei einem gemessenen Bedarf von 1180. Sie steht jetzt auf 3000.

## Entschieden: die Schlagwörter bleiben deutschstämmig

Der Auftrag an das Bildmodell ist deutsch, die Schlagwörter entstehen
dadurch zuerst auf Deutsch, und die englische Spalte ist ihre
Übersetzung. Stephan am 30.11.2026: *»Das mit den Schlagwörtern in
der Grafik würde ich so lassen!«* Damit ist auch die Frage vom
Zettel, ob ein englischsprachiger Anwender einen englischen Auftrag
bekommen soll – nein.

## Vorhaben: Das Vokabular teilen

Stephans Idee vom 30.11.2026: die eigenen Schlagwörter anderen zum
Download anbieten, **als dritte Möglichkeit** neben Claude und dem
lokalen Modell.

**Nicht die Zuordnung Bild → Schlagwort.** Die hängt an einem
bestimmten Archiv. Wer `meise, futterhaus, meisenknödel` herunterlädt,
hat nichts gewonnen: Er besitzt diese Fotos nicht, und seine eigenen
stehen in der fremden Kartei nicht. Eine Kartei verweist auf ein
Archiv; ohne das Archiv ist sie leer.

**Was trägt, ist zweierlei:**

1. **Das Vokabular** – die Begriffspaare deutsch/englisch als Liste.
   Dem Modell als Vorgabe mitgegeben (»nimm bevorzugt diese
   Begriffe«), macht es die Schlagwörter über alle Nutzer hinweg
   einheitlich. Einheitlich ist beim Suchen alles.
2. **Die Zusammenlegungen** – dass `gebirge` zu `berg` gehört und
   `meisen` zu `meise`. Das ist die mühsame Handarbeit, und sie ist
   für jeden dieselbe.

**Was dabei nicht hinausgehen darf.** Die Kartei enthält Dateipfade,
Beschreibungen und Kameraangaben. Pfade verraten Ordnernamen wie
»Seefeld 08.03.2026«, Beschreibungen können Personen nennen. Der
Export muss ausschließlich Begriffe und ihre Verwandtschaften
enthalten – und das muss ein Test belegen, nicht eine Absicht. Ein
Abzug der Datei ist es ausdrücklich nicht.

**Reihenfolge:** erst der große Lauf, dann die Schlagwörter aufräumen,
dann exportieren. Dreitausend ungeputzte Begriffe mit `gebirge` neben
`berg` wären für andere Ballast statt Hilfe.

## Offen und noch nicht entschieden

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
