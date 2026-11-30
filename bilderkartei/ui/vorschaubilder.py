"""Vorschaubilder für die Trefferliste, im Hintergrund erzeugt.

Eine Bilderliste ohne Bilder wäre für den Zweck des Programms absurd –
also werden Vorschaubilder gebraucht. Sie im Fenster zu erzeugen geht
nicht: Bei einer Rohdatei dauert das je Bild Millisekunden bis Sekunden,
und bei zweihundert Treffern stünde das Fenster.

**Erzeugt wird erst, was man sieht.** Die Liste meldet, welche Zeilen
sichtbar sind; nur für die wird gearbeitet. Wer durch zehntausend Treffer
rollt, bezahlt nicht zehntausend Umwandlungen.

**Der Zwischenspeicher liegt im Arbeitsverzeichnis, nicht bei den
Bildern.** In den Bilderordner schreibt BILDERKartei nichts – das ist die
Grundzusage des Programms und gilt auch für Vorschaubilder.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QThread, Signal
from PySide6.QtGui import QPainter, QImage, QPixmap

from .. import pfade, vorschau

#: Kantenlänge der Bildchen in der Liste. In Punkten, weil Qt Bildgrößen
#: in Punkten denkt - skaliert wird über die Anzahl je Zeile, nicht über
#: die Größe des einzelnen Bildes.
KANTE = 128

#: So viele fertige Bildchen bleiben im Speicher. 400 mal 128 Punkte sind
#: etwa 25 MB - vertretbar, und es deckt mehrere Bildschirmseiten ab.
SPEICHER_GRENZE = 400


class Auftrag:
    """Ein zu erzeugendes Vorschaubild."""

    __slots__ = ("bild_id", "pfad", "ist_roh")

    def __init__(self, bild_id: int, pfad: Path, ist_roh: bool) -> None:
        self.bild_id = bild_id
        self.pfad = pfad
        self.ist_roh = ist_roh


class Werkstatt(QThread):
    """Erzeugt Vorschaubilder, eins nach dem anderen.

    Ein einzelner Faden und keine Schar: Die Arbeit ist plattengebunden,
    und acht Fäden, die gleichzeitig von derselben Platte lesen, sind
    langsamer als einer - bei einer drehenden Platte deutlich.
    """

    fertig = Signal(int, QImage)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._warteschlange: list[Auftrag] = []
        self._laeuft = True

    def anfordern(self, auftraege: list[Auftrag]) -> None:
        """Die Warteschlange ersetzen.

        Ersetzen und nicht anhängen: Wer weiterrollt, will die Bilder, die
        er jetzt sieht, und nicht erst die von vorhin. Eine Warteschlange,
        die nur wächst, zeigt das sichtbare Bild zuletzt.
        """
        self._warteschlange = list(auftraege)

    def anhalten(self) -> None:
        self._laeuft = False
        self._warteschlange.clear()

    def run(self) -> None:  # noqa: D102
        while self._laeuft:
            if not self._warteschlange:
                self.msleep(40)
                continue
            auftrag = self._warteschlange.pop(0)
            bild = self._erzeugen(auftrag)
            if bild is not None and self._laeuft:
                self.fertig.emit(auftrag.bild_id, bild)

    def _erzeugen(self, auftrag: Auftrag) -> QImage | None:
        ablage = _ablage_fuer(auftrag.pfad)
        if ablage.is_file():
            bild = QImage(str(ablage))
            if not bild.isNull():
                return auf_quadrat(bild)
        try:
            klein = vorschau.erzeugen(auftrag.pfad, auftrag.ist_roh, kante=KANTE * 2)
        except (vorschau.KeineVorschau, OSError):
            # Ein Bild ohne Vorschau ist kein Grund, die Liste abzubrechen.
            # Die Zeile behält ihr Platzhaltersymbol.
            return None
        bild = QImage.fromData(klein.daten, "JPEG")
        if bild.isNull():
            return None
        try:
            ablage.parent.mkdir(parents=True, exist_ok=True)
            bild.save(str(ablage), "JPEG", 80)
        except OSError:
            # Kein Platz oder keine Rechte: Dann eben jedes Mal neu
            # erzeugen. Das ist langsamer, aber kein Fehler.
            pass
        return auf_quadrat(bild)


def auf_quadrat(bild: QImage, kante: int = KANTE * 2) -> QImage:
    """Das Bild mittig auf eine quadratische, durchsichtige Fläche legen.

    Ohne das richtet sich jede Kachel nach ihrem Bild, und die
    Dateinamen stehen in einer Zeile auf drei verschiedenen Höhen:
    Qt setzt den Text unmittelbar unter das Symbol, und ein
    Hochformat reicht tiefer als ein Querformat. Eine feste
    Rasterzelle allein behebt das nicht – sie macht die Zellen gleich
    groß, nicht den Text bündig.

    Das Seitenverhältnis bleibt unangetastet; es entsteht nur Luft an
    den Seiten oder oben und unten. Durchsichtig und nicht weiß,
    damit es bei einem dunklen Erscheinungsbild nicht leuchtet.
    """
    if bild.isNull():
        return bild
    passend = bild.scaled(
        kante, kante, Qt.KeepAspectRatio, Qt.SmoothTransformation
    )
    if passend.width() == passend.height() == kante:
        return passend
    flaeche = QImage(kante, kante, QImage.Format_ARGB32)
    flaeche.fill(Qt.transparent)
    maler = QPainter(flaeche)
    maler.drawImage(
        (kante - passend.width()) // 2,
        (kante - passend.height()) // 2,
        passend,
    )
    maler.end()
    return flaeche


#: Hochzuzählen, wenn sich ändert, **wie** eine Kachel entsteht.
#:
#: Der Zwischenspeicher hält 1815 Bildchen, und die überleben jede
#: Programmänderung. Als die Drehung von Hochformat-Rohdaten dazukam,
#: wirkte sie deshalb nur für Bilder, die noch nie angesehen worden
#: waren – alle übrigen kamen weiter liegend aus dem Speicher. Stephan
#: hat es gemeldet, nachdem ich die Behebung schon für fertig erklärt
#: hatte.
#:
#: Mit der Fassung im Pfad zeigt ein neuer Stand auf einen neuen
#: Ordner, und die alten Kacheln sind damit abgelegt, ohne dass
#: jemand etwas löschen muss.
#:
#: 2 – Drehung aus der Rohdatei (30.11.2026)
KACHELFASSUNG = 2


def _ablage_fuer(pfad: Path) -> Path:
    """Wo das Vorschaubild zwischengelagert wird.

    Der Name ist ein Hash des Pfades, nicht der Pfad selbst: Sonst müsste
    die Verzeichnisstruktur des Archivs nachgebaut werden, samt aller
    Zeichen, die ein Dateisystem nicht mag.
    """
    kennung = hashlib.sha256(str(pfad).encode("utf-8", "surrogateescape")).hexdigest()
    return (
        pfade.arbeitsablage()
        / f"v{KACHELFASSUNG}"
        / kennung[:2]
        / f"{kennung}.jpg"
    )


class Speicher:
    """Die zuletzt gezeigten Bildchen, damit Rollen flüssig bleibt."""

    def __init__(self, grenze: int = SPEICHER_GRENZE) -> None:
        self._inhalt: OrderedDict[int, QPixmap] = OrderedDict()
        self._grenze = grenze

    def holen(self, bild_id: int) -> QPixmap | None:
        if bild_id not in self._inhalt:
            return None
        self._inhalt.move_to_end(bild_id)
        return self._inhalt[bild_id]

    def legen(self, bild_id: int, bild: QPixmap) -> None:
        self._inhalt[bild_id] = bild
        self._inhalt.move_to_end(bild_id)
        while len(self._inhalt) > self._grenze:
            self._inhalt.popitem(last=False)

    def leeren(self) -> None:
        self._inhalt.clear()


def platzhalter(kante: int = KANTE) -> QPixmap:
    """Das graue Feld, das steht, solange noch nichts erzeugt ist."""
    bild = QPixmap(QSize(kante, kante))
    bild.fill()
    return bild


def aufraeumen(hoechstens_mb: int = 500) -> int:
    """Alte Vorschaubilder wegräumen und zurückgeben, wie viele es waren.

    Aufgeräumt wird nach Alter: Was am längsten nicht gebraucht wurde,
    geht zuerst. Die Bilddateien selbst bleiben davon unberührt - hier
    liegen nur erzeugte Kopien, die sich jederzeit neu herstellen lassen.
    """
    ordner = pfade.arbeitsablage()
    if not ordner.is_dir():
        return 0
    dateien = [d for d in ordner.rglob("*.jpg") if d.is_file()]
    gesamt = sum(d.stat().st_size for d in dateien)
    grenze = hoechstens_mb * 1024 * 1024
    if gesamt <= grenze:
        return 0
    entfernt = 0
    for datei in sorted(dateien, key=lambda d: d.stat().st_atime):
        if gesamt <= grenze:
            break
        groesse = datei.stat().st_size
        try:
            datei.unlink()
        except OSError:
            continue
        gesamt -= groesse
        entfernt += 1
    return entfernt
