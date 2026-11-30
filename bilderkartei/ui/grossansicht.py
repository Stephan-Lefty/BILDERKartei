"""Ein Bild groß ansehen – das einzige zweite Fenster.

Die Regel lautet »ein Fenster«, und hier ist die begründete Ausnahme:
Eine Großansicht ist kein Arbeitsschritt, sondern ein Danebenhalten. Sie
soll neben dem Hauptfenster stehen bleiben können, während dort weiter
gesucht wird – und das geht nur als eigenes Fenster.

**Gezeigt wird eine frisch erzeugte Vorschau, nicht das Bildchen aus der
Liste.** Das in der Liste ist 128 Punkte groß; hochskaliert wäre es ein
Brei, und wer eine Großansicht öffnet, will gerade Einzelheiten sehen.
Bei einer Rohdatei kommt die eingebettete Vorschau der Kamera zum
Einsatz, die meist mehrere Megapixel hat.

**Die Originaldatei wird dabei nur gelesen.** Wie überall.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import vorschau
from .bausteine import ENG, Fliesstext, zeichen_breit, zeilen_hoch
from ..sprache import _

#: Kantenlänge der Großansicht. Reicht für jeden üblichen Bildschirm und
#: ist aus der eingebetteten Vorschau einer Rohdatei zu holen, ohne sie
#: zu entwickeln.
KANTE = 2400


class _Lader(QThread):
    """Holt das große Bild, ohne das Fenster anzuhalten."""

    fertig = Signal(QImage)
    gescheitert = Signal(str)

    def __init__(self, pfad: Path, ist_roh: bool, parent=None) -> None:
        super().__init__(parent)
        self.pfad = pfad
        self.ist_roh = ist_roh

    def run(self) -> None:  # noqa: D102
        try:
            gross = vorschau.erzeugen(
                self.pfad, self.ist_roh, kante=KANTE, fuer_anzeige=True
            )
        except (vorschau.KeineVorschau, OSError) as fehler:
            self.gescheitert.emit(str(fehler))
            return
        bild = QImage.fromData(gross.daten, "JPEG")
        if bild.isNull():
            self.gescheitert.emit(_("Das Bild ließ sich nicht darstellen."))
            return
        self.fertig.emit(bild)


class Grossansicht(QWidget):
    """Ein Bild in Ruhe ansehen.

    Kein Dialog, sondern ein eigenständiges Fenster: Ein Dialog blockiert
    oder bleibt obenauf, und beides will man hier nicht – das Hauptfenster
    soll weiter benutzbar sein.
    """

    #: Der Anwender möchte das vorige oder nächste Bild sehen.
    blaettern = Signal(int)

    def __init__(self, parent=None) -> None:
        # Qt.Window: ein eigenes Fenster trotz Elternobjekt. Das Elternteil
        # sorgt dafür, dass es mitgeschlossen wird, wenn das Hauptfenster
        # geht - ein verwaistes Fenster hält sonst das Programm am Leben.
        super().__init__(parent, Qt.Window)
        self.setWindowTitle(_("Bild ansehen"))
        self._lader: _Lader | None = None
        self._bild: QPixmap | None = None
        self._bauen()
        self._tasten()
        self._groesse_setzen()

    def _bauen(self) -> None:
        lage = QVBoxLayout(self)
        rand = zeichen_breit(self, ENG)
        lage.setContentsMargins(rand, rand, rand, rand)
        lage.setSpacing(rand)

        self.flaeche = QScrollArea()
        self.flaeche.setWidgetResizable(True)
        self.flaeche.setAlignment(Qt.AlignCenter)
        self.anzeige = QLabel("Wird geladen …")
        self.anzeige.setAlignment(Qt.AlignCenter)
        self.anzeige.setMinimumSize(1, 1)
        self.flaeche.setWidget(self.anzeige)
        lage.addWidget(self.flaeche, 1)

        self.fusszeile = Fliesstext("", leise=True)
        lage.addWidget(self.fusszeile)

        knoepfe = QHBoxLayout()
        self.knopf_zurueck = QPushButton(_("◀  Vorheriges"))
        self.knopf_zurueck.clicked.connect(self._zurueck)
        knoepfe.addWidget(self.knopf_zurueck)
        self.knopf_vor = QPushButton(_("Nächstes  ▶"))
        self.knopf_vor.clicked.connect(self._vor)
        knoepfe.addWidget(self.knopf_vor)
        knoepfe.addStretch(1)
        zu = QPushButton(_("Schließen"))
        zu.clicked.connect(self.close)
        knoepfe.addWidget(zu)
        lage.addLayout(knoepfe)

    def _tasten(self) -> None:
        """Tastenkürzel, die jeder von einem Bildbetrachter erwartet."""
        for folge, ziel in (
            (QKeySequence(Qt.Key_Escape), self.close),
            (QKeySequence(Qt.Key_Left), self._zurueck),
            (QKeySequence(Qt.Key_Right), self._vor),
            (QKeySequence(Qt.Key_Space), self._vor),
            (QKeySequence.FullScreen, self._vollbild_umschalten),
            (QKeySequence(Qt.Key_F11), self._vollbild_umschalten),
        ):
            QShortcut(folge, self, activated=ziel)

    def _groesse_setzen(self) -> None:
        """Vier Fünftel des Bildschirms – aus der Geometrie, nicht geraten."""
        schirm = QGuiApplication.primaryScreen()
        if schirm is None:
            self.resize(zeichen_breit(self, 120), zeilen_hoch(self, 40))
            return
        platz = schirm.availableGeometry()
        self.resize(int(platz.width() * 0.8), int(platz.height() * 0.8))

    # -- Anzeigen ----------------------------------------------------------

    def zeigen(self, pfad: Path, ist_roh: bool, beschriftung: str = "") -> None:
        """Ein Bild laden und anzeigen."""
        self.setWindowTitle(
            _("{name} – Bild ansehen").format(name=pfad.name)
        )
        self.fusszeile.setText(beschriftung or str(pfad))
        self.anzeige.setText(_("Wird geladen …"))
        self._bild = None

        # Einen laufenden Ladevorgang abwarten, bevor der nächste startet:
        # Wer schnell durchblättert, löst sonst mehrere gleichzeitig aus,
        # und das langsamste Bild gewinnt am Ende die Anzeige.
        if self._lader is not None and self._lader.isRunning():
            self._lader.wait(3000)
        self._lader = _Lader(pfad, ist_roh, self)
        self._lader.fertig.connect(self._eingetroffen)
        self._lader.gescheitert.connect(self._fehlgeschlagen)
        self._lader.start()

    @Slot(QImage)
    def _eingetroffen(self, bild: QImage) -> None:
        self._bild = QPixmap.fromImage(bild)
        self.fusszeile.setText(
            f"{self.fusszeile.text().split(' · ')[0]} · "
            + _("{breite} × {hoehe} Punkte").format(
                breite=bild.width(), hoehe=bild.height()
            )
        )
        self._einpassen()

    @Slot(str)
    def _fehlgeschlagen(self, grund: str) -> None:
        self._bild = None
        self.anzeige.setText(
            _("Dieses Bild lässt sich nicht anzeigen.")
            + f"\n\n{grund}"
        )

    def _einpassen(self) -> None:
        """Das Bild in die Fläche einpassen, ohne es aufzublasen.

        Kleiner als die Fläche bleibt es in Originalgröße: Ein Bild
        hochzurechnen zeigt keine Einzelheiten, es zeigt größere Pixel.
        """
        if self._bild is None:
            return
        platz = self.flaeche.viewport().size()
        if (
            self._bild.width() <= platz.width()
            and self._bild.height() <= platz.height()
        ):
            self.anzeige.setPixmap(self._bild)
            return
        self.anzeige.setPixmap(
            self._bild.scaled(platz, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def resizeEvent(self, ereignis) -> None:  # noqa: N802
        super().resizeEvent(ereignis)
        self._einpassen()

    # -- Bedienung ---------------------------------------------------------

    @Slot()
    def _zurueck(self) -> None:
        self.blaettern.emit(-1)

    @Slot()
    def _vor(self) -> None:
        self.blaettern.emit(1)

    @Slot()
    def _vollbild_umschalten(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def blaetterknoepfe(self, zurueck: bool, vor: bool) -> None:
        """Vom Hauptfenster gesetzt: Gibt es ein voriges oder nächstes Bild?"""
        self.knopf_zurueck.setEnabled(zurueck)
        self.knopf_vor.setEnabled(vor)

    def closeEvent(self, ereignis) -> None:  # noqa: N802
        if self._lader is not None and self._lader.isRunning():
            self._lader.wait(3000)
        super().closeEvent(ereignis)
