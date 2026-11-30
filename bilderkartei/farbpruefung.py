"""Ob ein Bild unbunt ist – gemessen, nicht gefragt.

Stephan wollte »farbig« und »schwarzweiss« als Schlagwörter. Für den
eindeutigen Fall ist eine Messung der bessere Weg als das Bildmodell:
Sie ist nachrechenbar, kostet nichts und gilt auch für Bilder, die nie
durch Claude gehen – wie schon Monat, Jahr und Kamera.

**Erkannt wird nur echtes Graustufen, und das hat einen Grund, der
Arbeit gekostet hat.** Der erste Entwurf wollte auch getonte Bilder
mitnehmen (Sepia, Blauton) und sie über die Streuung des Farbtons von
bunten Bildern trennen: ein einfarbig eingefärbtes Graustufenbild hat
überall denselben Ton, ein buntes nicht. An nachgestelltem Sepia sah
das überzeugend aus – Streuung 1,0 bis 2,1 gegen 23 bis 76 bei
Farbbildern.

An Stephans Archiv fiel es auseinander. Die getonten Schwarzweißbilder
in seinem Ordner »Schwarzweiss« liegen bei einer Streuung von 5,9 bis
8,1 – und seine **Schneeaufnahmen** liegen bei 4,7 bis 8,0. Ein
Schneefeld im Blaustich ist messtechnisch dasselbe wie ein getontes
Schwarzweißbild. Auch die Sättigung trennt sie nicht: 14,55 für ein
belegtes Schwarzweißbild, 14,66 für ein Schneefoto.

Die Zahlen stammen aus 600 gemessenen Bildern und dem Ordner
»Schwarzweiss« (54 Dateien); angesehen wurden die Grenzfälle
zusätzlich als Kontaktabzug. *Zwei Größen, die sich überlappen,
trennen nicht – auch nicht mit einer geschickt gewählten Grenze.*

**Was bleibt, ist eindeutig.** Echte Graustufenbilder messen sich zu
exakt 0,00; der niedrigste Wert eines Farbbildes im ganzen Archiv war
6,62. Dazwischen liegt eine Lücke ohne einen einzigen Messwert.

Getonte Bilder bekommen hier also kein Schlagwort. Das ist eine Lücke
und keine stille: Claude sieht das Bild ohnehin und kann »schwarzweiß«
als Schlagwort vergeben. Lieber ein fehlendes Schlagwort als
Schneefotos, die unter »schwarzweiß« stehen.
"""

from __future__ import annotations

from pathlib import Path

#: Bis zu dieser mittleren Sättigung (Skala 0–255) gilt ein Bild als
#: unbunt.
#:
#: Abgelesen, nicht gesetzt: An 600 Bildern aus Stephans Archiv maßen
#: sich die Graustufenbilder zu exakt 0,00, das unbunteste Farbbild zu
#: 6,62. Die 3,0 liegen in der Lücke dazwischen, mit Abstand nach
#: beiden Seiten – ein als RGB gespeichertes Schwarzweißbild könnte
#: durch die Quantisierung knapp über null liegen.
GRENZE_SAETTIGUNG = 3.0

#: Die beiden Farbschlagwörter – deutsch, englisch.
FARBEN = {
    "unbunt": ("schwarzweiß", "black and white"),
    "bunt": ("farbig", "colour"),
}

#: Dieselben in der Form, in der die Kartei vergleicht.
#:
#: Eine eigene Konstante, weil `casefold()` aus »schwarzweiß« ein
#: »schwarzweiss« macht und genau das in der Spalte `de` steht. Wer
#: in SQL mit dem ß schreibt, findet nichts – und bekommt kein
#: Fehlersignal, sondern null Zeilen. Dieser Stolperstein hat in
#: diesem Programm an vier Stellen zugeschlagen: bei der Farbe in der
#: Geräteliste, zweimal beim Zählen und einmal in einem Test.
VERGLEICHSFORMEN = tuple(de.casefold() for de, _ in FARBEN.values())

#: Auf diese Kantenlänge wird vor dem Messen verkleinert. Die mittlere
#: Sättigung ändert sich dadurch nicht nennenswert, die Rechenzeit
#: schon: ein 6000er-Bild hat 36 Millionen Pixel, ein 200er 40 000.
MESSKANTE = 200


def _bild_laden(quelle: Path | bytes):
    from PIL import Image

    if isinstance(quelle, bytes):
        import io

        bild = Image.open(io.BytesIO(quelle))
    else:
        bild = Image.open(quelle)
    # draft() lässt den JPEG-Decoder gleich verkleinert dekodieren -
    # bei großen Dateien der Unterschied zwischen Millisekunden und
    # einer halben Sekunde. Bei anderen Formaten tut es nichts.
    bild.draft("RGB", (MESSKANTE, MESSKANTE))
    bild = bild.convert("RGB")
    bild.thumbnail((MESSKANTE, MESSKANTE))
    return bild


def saettigung(quelle: Path | bytes) -> float:
    """Die mittlere Farbsättigung des Bildes, 0 bis 255.

    Getrennt von der Entscheidung, damit sich die Grenze an echten
    Bildern ablesen lässt, statt sie zu setzen und zu hoffen.
    """
    bild = _bild_laden(quelle)
    werte = list(bild.convert("HSV").split()[1].getdata())
    return sum(werte) / len(werte) if werte else 0.0


def ist_schwarzweiss(quelle: Path | bytes) -> bool | None:
    """Ob das Bild unbunt ist. `None`, wenn es sich nicht lesen lässt.

    `None` und nicht `False`: »nicht schwarzweiß« wäre eine Auskunft,
    und möglicherweise eine falsche. Ein Bild, das sich nicht messen
    lässt, bekommt lieber gar kein Farbschlagwort als ein geratenes.
    """
    try:
        return saettigung(quelle) <= GRENZE_SAETTIGUNG
    except Exception:
        # Jede Pillow-Ausnahme, von einer abgeschnittenen Datei bis zu
        # einem unbekannten Format. Welche es war, ändert die Antwort
        # nicht - und ein Farbschlagwort ist es nicht wert, dass der
        # ganze Durchgang daran scheitert.
        return None


def farb_tags(quelle: Path | bytes) -> list[tuple[str, str]]:
    """Das Farbschlagwort, deutsch und englisch – oder keines.

    »farbig« wird mitvergeben und nicht nur »schwarzweiß«: Ohne das
    müsste man beim Suchen nach Farbbildern alle Schwarzweißbilder
    abwählen, statt eines anzuklicken.
    """
    unbunt = ist_schwarzweiss(quelle)
    if unbunt is None:
        return []
    return [FARBEN["unbunt"] if unbunt else FARBEN["bunt"]]
