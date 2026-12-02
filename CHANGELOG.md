# Änderungen

Alle nennenswerten Änderungen an BILDERKartei. Das Format folgt
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die
Versionsnummern folgen [Semantic Versioning](https://semver.org/lang/de/).

## [Unveröffentlicht]

## [0.2.0] – 2026-12-02

**Die erste Fassung, die an einem echten Archiv gelaufen ist** – 6265
Bilder an 7897 Stellen, davon 3778 verschlagwortet. Damit sind die
beiden größten Vorbehalte von 0.1.0 ausgeräumt: die Rohdaten-Vorschau
und das Verschlagworten an der echten Schnittstelle.

### Neu

- **Zweisprachige Oberfläche.** Deutsch und Englisch, umschaltbar unter
  *Einstellungen ▸ Sprache*; die Schlagwörter schalten mit. Ein Test
  belegt, dass jeder Text eine Entsprechung hat und die Platzhalter
  beider Fassungen übereinstimmen – eine fehlende Übersetzung fällt im
  Testlauf auf und nicht beim Anwender.
- **Hilfe im Programm** (F1), in beiden Sprachen. Sie beantwortet
  Fragen und zählt keine Knöpfe auf: was Geld kostet und was nicht,
  warum ein gelöschtes Schlagwort nicht zurückkommt, was ein Stapel ist.
- **Festes Vokabular aus 726 Begriffen**, aus dem eigenen Archiv
  gewonnen. Die Bilderkennung wählt daraus, statt frei zu formulieren.
  Ergebnis am echten Bestand: 3206 Schlagwörter wurden zu 1477 – bei
  gleichzeitig *mehr* Zuordnungen (56 885 → 62 680). 99 Prozent der
  vergebenen Schlagwörter stammen aus dem Vokabular.
- **Jahr, Monat und Kamera entstehen beim Aufnehmen** – aus der Datei,
  ohne Anfrage und ohne Geld. Nach einem Ordner lässt sich sofort nach
  Zeit und Gerät suchen, lange bevor etwas bezahlt wurde.
- **farbig und schwarzweiß werden gemessen**, nicht gefragt.
- **Kameras als Klarname**: `fc7703` wird zu »Drohnenaufnahme«,
  `ILCE-6600` zu »Sony 6600«.
- **Fotografische Gattungen** als feste Auswahl – Nahaufnahme,
  Landschaft, Streetfotografie, Studio, Biking und weitere. Mehrere
  dürfen zutreffen: Eine Drohnenaufnahme einer Bergkette ist
  Luftaufnahme *und* Landschaft.
- **Feste Kategorienliste** statt freier Wahl. Frei gewählt kamen bei
  dreißig Bildern schon zehn Kategorien heraus, darunter »Tiere« *und*
  »Tierfotografie«.
- **Rohdatei und JPEG werden als ein Bild geführt** – und das
  geschieht beim Aufnehmen von selbst, nicht über ein Werkzeug, das
  man von Hand starten müsste. Unterschieden wird zusätzlich nach
  Aufnahmezeit, weil Drohnen zyklisch nummerieren.
- **Schlagwörter am Bild bearbeiten.** Hinzufügen und entfernen,
  mehrere mit Komma. Was von Hand entfernt wurde, kommt auch bei einer
  erneuten Verschlagwortung nicht zurück – die Herkunft steht am
  Schlagwort.
- **Suche in zwei Stufen**: genauer oder ähnlicher Wortlaut. Vorher
  fand »esel« 56 Bilder, von denen 44 Kiesel zeigten.
- **Filterfeld über der Schlagwortliste.** Bei 1477 Begriffen ist
  Blättern keine Suche; was nicht passt, wird ausgeblendet, die
  getroffene Auswahl überlebt den Filter.
- **Einzahl und Mehrzahl zusammenlegen**, mit Urteil statt nach Regel –
  »Bäume« zu »baum«, aber nicht »Bau« zu »baum«.
- **Meldung nach dem Aufnehmen und nach dem Verschlagworten.** Die
  erste bietet das Verschlagworten gleich an, die zweite sagt
  ausdrücklich, dass nichts mehr zu tun ist.
- **Zwischenspeicher für die Kacheln**, mit Fassungsnummer im Pfad –
  sonst trägt eine behobene Anzeige den alten Stand weiter.

### Geändert

- **Das Modell ist Haiku 5.5** statt Haiku 4.5: ein Zehntel des
  Eingabepreises. Dazu **Prompt-Caching** für das Vokabular, das bei
  jedem Bild dasselbe ist. Ein Durchgang über 3778 Bilder kostete damit
  1,41 statt 1,49 US-Dollar – das Vokabular ist kostenneutral.
- **Zugangsschlüssel, Bildbearbeitung und Sprache liegen unter
  *Einstellungen***. Acht gleichrangige Einträge in der Leiste ließen
  das, was man einmal trifft, so wichtig aussehen wie das, was man
  täglich tut.
- **Die Hilfe steht ganz rechts** in der Werkzeugleiste.
- **Schlagwörter alphabetisch**, Jahr, Monat, Aufnahmegerät und Farbe
  als feste Gruppen oben.
- **Die Antwortgrenze steht auf 3000 Token** statt 1500. Gemessen
  braucht ein Bild rund 1180 – bei 1500 reißt eine etwas ausführlichere
  Beschreibung die Grenze, die Antwort bricht mitten im Satz ab. Die
  Grenze heraufzusetzen kostet nichts, weil bezahlt wird, was erzeugt
  wird.

### Behoben

- **Hochformat aus Rohdaten lag auf der Seite** – in der Anzeige *und*
  vor der Bilderkennung, die es entsprechend beschrieb. Betroffen waren
  144 Bilder; eine Beschreibung begann mit »Das Bild ist um 90 Grad
  gedreht«. Die eingebettete Vorschau einer Rohdatei trägt kein
  Drehungs-Tag, die Rohdatei selbst schon.
- **Rohdateien wurden an GIMP statt an darktable gereicht.** Nach dem
  Zusammenführen steht am Bild »JPEG«, die Datei ist aber eine ARW.
  Gefragt wird jetzt die Datei und nicht die Spalte.
- **Die Zahl hinter einem Schlagwort stimmte nicht mit dem überein, was
  der Klick zeigte** – »abblätternd (3)« führte zu 59 Bildern, weil als
  Teilstring gesucht wurde.
- **Meldungen in Klartext.** »Die Antwort war kein gültiges JSON:
  Unterminated string starting at: line 1 column 670 (char 669)« ist
  keine Auskunft. Jetzt steht dort der Dateiname statt einer
  Datenbanknummer, der Grund in einem Satz, und gleiche Gründe werden
  einmal genannt statt viermal untereinander.
- **Die Kostenschätzung rechnete mit 750 Ausgabetoken je Bild**,
  gemessen sind es rund 1180.
- **Die Lesbarkeitsprüfung kennt eine Reserve.** Sie misst mit den
  Schriften des eigenen Rechners; in der CI sind sie breiter. Ein Text
  war hier mit 159 Punkten bequem untergebracht und brauchte dort 213
  bei 202 verfügbaren.
- `casefold()` macht aus »ß« ein »ss« – deshalb landete »schwarzweiß«
  in der Geräteliste. Die Farbschlagwörter werden jetzt über eine
  eigene Vergleichsform geprüft.

### Noch nicht geprüft

- **Windows und macOS.** Plattformunabhängig geschrieben, nur unter
  Linux gelaufen.
- **Das lokale Modell über Ollama** ist nie gegen ein laufendes Modell
  getestet worden.
- 64 Bilder einer Actioncam liegen in der Datei selbst gedreht, ohne
  dass das EXIF es vermerkt – daran lässt sich nichts messen.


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

[Unveröffentlicht]: https://github.com/Stephan-Lefty/BILDERKartei/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/Stephan-Lefty/BILDERKartei/releases/tag/v0.2.0
[0.1.0]: https://github.com/Stephan-Lefty/BILDERKartei/commits/main

<!-- 0.1.0 war ein Stand im Entstehen und wurde nie veröffentlicht;
     es gibt dazu keinen Tag. Die erste Veröffentlichung ist 0.2.0. -->
