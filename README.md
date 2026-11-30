<div align="right">

**Deutsch** · [English](README.en.md) · [Änderungen](CHANGELOG.md)

</div>

<img src="assets/icons/bilderkartei-128.png" align="left" width="96" alt="">

# BILDERKartei

**Fotos verschlagworten und wiederfinden, ohne eine einzige Datei anzufassen.**

<br clear="left">

BILDERKartei sieht sich Ihre Fotos an, vergibt Schlagwörter auf Deutsch und
Englisch und ordnet sie in Kategorien ein. Danach finden Sie ein Bild über
das, was darauf zu sehen ist – auch wenn die Datei `DSC_4711.NEF` heißt.

## Eine Kartei, kein Album

Der Name ist die Bauweise. Eine Kartei verweist auf das Archiv, statt es zu
enthalten:

* **Keine Bilddatei wird kopiert, verschoben oder verändert.** Niemals.
* Die Schlagwörter liegen in einer eigenen Datenbank, die **gesichert** wird.
* Ihre Ordnerstruktur bleibt, wie sie ist. BILDERKartei räumt nicht auf.

Verschieben Sie ein Bild später, wird es wiedererkannt – über einen
Fingerabdruck aus Dateigröße und Dateianfang, nicht über den Pfad. Dieselbe
Aufnahme an fünf Stellen wird **einmal** verschlagwortet und einmal bezahlt.

## Was es kann

| | |
|---|---|
| **Rohdateien** | Canon, Nikon, Sony, Fuji, Olympus, Panasonic, Pentax, Leica, Samsung, Sigma, Hasselblad, Phase One, Epson, Kodak, Minolta, Mamiya, Leaf, GoPro und DNG |
| **Erkennung** | Das Format wird am Dateiinhalt bestimmt, nicht an der Endung. Eine `.jpg`, die ein PNG ist, fällt auf |
| **Zwei Sprachen** | Jedes Schlagwort entsteht als Paar. Wer »mountain« sucht, findet dieselben Bilder wie bei »berge« |
| **Ohne Kosten** | Monat, Jahr, Kamera und »farbig«/»schwarzweiß« entstehen aus der Datei selbst – ohne Anfrage, ohne Geld |
| **Selbst nachbessern** | Schlagwörter am Bild hinzufügen und wegnehmen. Was Sie entfernen, kommt bei keinem weiteren Durchlauf zurück |
| **Hilfe im Programm** | Erklärt, was Geld kostet und was nicht, was ein Stapel ist und warum ein entferntes Schlagwort nicht zurückkommt |
| **Ihr Programm** | Öffnen in darktable, GIMP, RawTherapee, digiKam und anderen – wahlweise ein eigenes für Rohdateien |
| **Drei Systeme** | Linux, Windows und macOS |

## Einrichten

```
pip install bilderkartei
```

Für Rohdateien wird zusätzlich **exiftool** gebraucht. Ohne es verarbeitet
BILDERKartei nur JPEG, PNG und vergleichbare Formate – und sagt das beim
Start.

Arch und Manjaro:

```
sudo pacman -S perl-image-exiftool
```

Debian und Ubuntu:

```
sudo apt install libimage-exiftool-perl
```

Für das Verschlagworten selbst wird ein Zugangsschlüssel für die
Bilderkennung gebraucht, dazu das Paket `anthropic`:

```
pip install "bilderkartei[bilderkennung]"
```

Suchen, Durchsehen und Öffnen gehen auch ohne.

## Was es kostet

Verschlagworten ist die einzige Stelle, an der BILDERKartei Geld kostet, und
**die Summe steht vor dem Start im Fenster** – nicht hinterher auf einer
Abrechnung.

Den größten Einfluss hat die Bildgröße. BILDERKartei verkleinert jedes Bild
vorher auf 1024 Punkte; das reicht für die Frage, was darauf zu sehen ist,
und kostet einen Bruchteil der vollen Auflösung.

Eingetragen ist **Haiku 4.5**, das günstigste Modell. An einem echten Archiv
gemessen sind das rund **5,50 US-Dollar je tausend Bilder**. Wer feinere
Beschreibungen will, trägt in `bilderkartei/verschlagwortung.py` ein
größeres Modell ein – das kostet etwa das Fünffache.

## Stand

**Frühe Fassung.** Was geprüft ist und was nicht:

* **Einlesen und Vorschau laufen an einem echten Archiv.** 809 Bilder,
  davon 407 Sony-Rohdateien, ohne einen einzigen Fehler – im Schnitt
  170 Millisekunden je Bild. Bei den Rohdateien ist es sogar schneller
  als bei den JPEG, weil die eingebettete Vorschau schon klein ist und
  ein 24-Megapixel-JPEG erst vollständig dekodiert werden muss.
* Das **Verschlagworten an der echten Schnittstelle** steht noch aus.
  Geprüft ist es gegen einen nachgestellten Dienst – also gegen eigene
  Annahmen.
* **Windows und macOS** sind nicht erprobt. Der Code ist
  plattformunabhängig geschrieben, gelaufen ist er nur unter Linux.

Was offen ist, steht in [TODO.md](TODO.md).

## Mitarbeiten

Die Tests laufen ohne Zusätze:

```
python -m unittest discover -s tests
```

Dazu gehört die Prüfung aller Fenster auf abgeschnittenen Text, bei fünf
Schriftgrößen:

```
QT_QPA_PLATFORM=offscreen python werkzeuge/lesbarkeit.py
```

Die Landkarte des Quelltextes steht in [CLAUDE.md](CLAUDE.md) – samt der
Begründungen für Entscheidungen, die von außen seltsam aussehen.

## Lizenz

MIT. Siehe [LICENSE](LICENSE).
