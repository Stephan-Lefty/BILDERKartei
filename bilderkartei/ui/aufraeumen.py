"""Schlagwörter aufräumen – vorgeschlagen, nicht ausgeführt.

Wenn die Begriffe frei gewählt werden, entstehen über tausende Bilder
hinweg Varianten desselben Gedankens: »berg«, »gebirge«, »bergkette«.
Jede für sich richtig, zusammen eine Suche, die nur die Hälfte findet.

**Der Anwender entscheidet, Haken für Haken.** Eine automatische
Zusammenlegung, die daneben greift, nimmt ihm ein Suchwort weg, ohne
dass er davon erfährt – und eine Verschlagwortung ist bezahlte Arbeit.

Rückgängig machen lässt es sich: Der alte Begriff bleibt als Verweis
stehen und bleibt auffindbar.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .bausteine import ENG, NORMAL, Fliesstext, Ueberschrift, zeichen_breit, zeilen_hoch
from ..sprache import _


class Sucher(QThread):
    """Fragt im Hintergrund nach Zusammenlegungen."""

    fertig = Signal(object)
    gescheitert = Signal(str)

    def __init__(self, aufraeumer, woerter, parent=None) -> None:
        super().__init__(parent)
        self.aufraeumer = aufraeumer
        self.woerter = woerter

    def run(self) -> None:  # noqa: D102
        try:
            gruppen = self.aufraeumer.vorschlagen(self.woerter)
        except Exception as fehler:  # noqa: BLE001
            self.gescheitert.emit(str(fehler))
            return
        self.fertig.emit(gruppen)


class Aufraeumdialog(QDialog):
    """Die Vorschläge zur Bestätigung."""

    def __init__(self, gruppen, haeufigkeit: dict[str, int], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(_("Schlagwörter zusammenlegen"))
        self._haken: list[tuple[QCheckBox, object]] = []

        lage = QVBoxLayout(self)
        rand = zeichen_breit(self, NORMAL)
        lage.setContentsMargins(rand, rand, rand, rand)
        lage.setSpacing(zeichen_breit(self, ENG))

        lage.addWidget(Ueberschrift(_("{zahl} Vorschläge").format(zahl=len(gruppen))))
        lage.addWidget(
            Fliesstext(
                _("Angehakte Begriffe werden zusammengelegt. Die Bilder "
                  "behalten ihre Schlagwörter – sie stehen danach unter der "
                  "Hauptform. Wer nach dem alten Wort sucht, findet sie "
                  "weiterhin."),
                leise=True,
            )
        )

        inhalt = QWidget()
        innen = QVBoxLayout(inhalt)
        innen.setContentsMargins(0, 0, 0, 0)
        for gruppe in gruppen:
            betroffen = sum(haeufigkeit.get(v, 0) for v in gruppe.varianten)
            haken = QCheckBox(gruppe.als_satz())
            haken.setChecked(True)
            tipp = [gruppe.grund] if gruppe.grund else []
            tipp.append(_("betrifft {zahl} Zuordnungen").format(zahl=betroffen))
            haken.setToolTip(" · ".join(tipp))
            innen.addWidget(haken)
            self._haken.append((haken, gruppe))
        innen.addStretch(1)

        flaeche = QScrollArea()
        flaeche.setWidgetResizable(True)
        flaeche.setWidget(inhalt)
        # Höhe aus der Schrift: Platz für etwa zwölf Zeilen, darüber wird
        # gerollt. Eine feste Punktzahl säße bei anderer Schriftgröße falsch.
        flaeche.setMinimumHeight(zeilen_hoch(self, 12))
        lage.addWidget(flaeche, 1)

        schalter = QHBoxLayout()
        alle = QPushButton(_("Alle anhaken"))
        alle.clicked.connect(self._alle)
        schalter.addWidget(alle)
        keine = QPushButton(_("Keine"))
        keine.clicked.connect(self._keine)
        schalter.addWidget(keine)
        schalter.addStretch(1)
        lage.addLayout(schalter)

        knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        knoepfe.button(QDialogButtonBox.Ok).setText(_("Zusammenlegen"))
        knoepfe.button(QDialogButtonBox.Cancel).setText(_("Abbrechen"))
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        lage.addWidget(knoepfe)

        self.resize(zeichen_breit(self, 70), zeilen_hoch(self, 26))

    @Slot()
    def _alle(self) -> None:
        for haken, _ in self._haken:
            haken.setChecked(True)

    @Slot()
    def _keine(self) -> None:
        for haken, _ in self._haken:
            haken.setChecked(False)

    def gewaehlt(self) -> list:
        """Die Gruppen, die der Anwender bestätigt hat."""
        return [g for haken, g in self._haken if haken.isChecked()]
