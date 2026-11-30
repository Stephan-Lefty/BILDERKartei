# TODO

Offene Punkte für BILDERKartei. Erledigtes wandert ins
[CHANGELOG.md](CHANGELOG.md), nicht in eine Häkchenliste.

## Als Nächstes dran (Stand 30.11.2026, 09:00)

1. **Den großen Lauf abholen.** Vier Stapel sind unterwegs, 3732
   Bilder. Nachsehen und abholen mit `werkzeuge/stapellauf.py`. Was
   eingereicht ist, steht in der Kartei – ein Neustart reicht nichts
   doppelt ein.
2. **Die Schlagwörter aufräumen.** Erst danach lohnt es: Vorher gibt
   es zu wenige, um Dubletten zu erkennen. Das Werkzeug dafür steht
   seit dem 29.11.
3. **Das Vokabular exportieren** – siehe unten.

## Vorhaben: Die Oberfläche zu Ende übersetzen

Das Fundament steht seit dem 30.11.2026: `bilderkartei/sprache.py`,
ein Umschalter in der Werkzeugleiste, und `tests/test_sprache.py`
belegt, dass jede Übersetzung da ist und die Platzhalter
übereinstimmen. Übersetzt sind Werkzeugleiste, Seitenleiste,
Gruppentitel und die Knöpfe am Einzelbild.

**Offen sind rund 190 der 235 Texte**, darunter:

- Suchfeld, Suchknopf, Trefferzeile und Statuszeile im Hauptfenster
- die sechs übrigen Fenster (Verschlagworten, Dienstwahl,
  Aufräumen, Großansicht, Schlüssel, Programmwahl)
- die Meldungen in `verschlagwortung.py`, `lokal.py`, `zugang.py`
  und `sicherung.py`

**Die Schlagwörter schalten seit dem 30.11.2026 mit** – Schema 5 mit
der Spalte `anzeige_en`, und `anzeigespalte()` wählt sie als
SQL-Schnipsel aus, damit Sortieren und Gruppieren dieselbe
Entscheidung benutzen. Gesucht wird weiter in beiden Sprachen.

**Daraus kam ein neuer Befund, der noch offen ist:** 346 englische
Formen haben mehrere deutsche Schlagwörter, 774 Stück insgesamt. In
der englischen Seitenleiste steht deshalb »abandoned« zweimal
untereinander. Die zehn Umlaut-Fälle (`gebaeude` / `gebäude`) sind
erledigt – die brauchten kein Urteil. Der Rest zerfällt in echte
Synonyme (`wald`/`forst`, sechs Wörter für `bird feeder`) und
Begriffe, die nur im Englischen zusammenfallen (`fels`/`stein` →
`rock`, `ast`/`zweig` → `branch`). Die gehören **nicht**
zusammengelegt, und das Aufräum-Werkzeug muss den Unterschied
erkennen.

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
