"""Die Wahl zwischen Claude und einem lokalen Modell.

**Beide Wege stehen nebeneinander, mit ihren Nachteilen.** Nicht einer
als Vorschlag und der andere im Kleingedruckten: Wer hier wählt,
entscheidet über Geld und darüber, ob seine Fotos den Rechner
verlassen. Das sind zwei Fragen, auf die jeder eine eigene Antwort hat,
und keine davon ist die offensichtlich richtige.

**Die Kosten stehen als Zahl da, nicht als Wort.** »Kostenpflichtig« ist
keine Auskunft. Was dieses Archiv in diesem Augenblick kosten würde,
schon – und die Zahl wird aus der tatsächlichen Bildzahl gerechnet.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from .. import dienst, lokal, verschlagwortung, zugang
from ..sprache import _
from ..vorschau import ZIELKANTE
from .bausteine import ENG, NORMAL, Fliesstext, Ueberschrift, zeichen_breit


def _kasten(parent: QWidget) -> tuple[QFrame, QVBoxLayout]:
    rahmen = QFrame(parent)
    rahmen.setObjectName("Bereich")
    lage = QVBoxLayout(rahmen)
    rand = zeichen_breit(parent, NORMAL)
    lage.setContentsMargins(rand, rand, rand, rand)
    lage.setSpacing(zeichen_breit(parent, ENG))
    return rahmen, lage


class DienstWahl(QDialog):
    """Womit soll verschlagwortet werden?"""

    def __init__(self, bilder: int, wahl: dienst.Wahl | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(_("Womit verschlagworten?"))
        wahl = wahl or dienst.laden()
        self.bilder = bilder

        lage = QVBoxLayout(self)
        rand = zeichen_breit(self, NORMAL)
        lage.setContentsMargins(rand, rand, rand, rand)
        lage.setSpacing(zeichen_breit(self, ENG))

        lage.addWidget(
            Fliesstext(
                _("Es sind {bilder} Bilder zu beschreiben. Dafür gibt es "
                  "zwei Wege – beide haben ihren Preis, nur einen davon "
                  "zahlt man mit Geld.").format(bilder=bilder)
            )
        )

        self.gruppe = QButtonGroup(self)

        # -- Claude --------------------------------------------------------
        kasten, innen = _kasten(self)
        self.claude = QRadioButton(_("Claude – über das Internet"))
        self.claude.setChecked(not wahl.ist_lokal)
        self.gruppe.addButton(self.claude)
        innen.addWidget(self.claude)

        je_bild = round(ZIELKANTE * ZIELKANTE * 0.75 / 750)
        sofort = verschlagwortung.kosten_schaetzen(bilder, je_bild)
        stapel = verschlagwortung.kosten_schaetzen(bilder, je_bild, stapel=True)
        innen.addWidget(
            Ueberschrift(
                _("Kostet Geld: {von} bis {bis} US-Dollar").format(
                    von=f"{stapel.dollar:.2f}", bis=f"{sofort.dollar:.2f}"
                )
            )
        )
        innen.addWidget(
            Fliesstext(
                _("Einmalig, nicht monatlich: Jedes Bild wird genau "
                  "einmal beschrieben, danach gehören die Schlagwörter "
                  "Ihnen. Suchen und Blättern kosten nie etwas.\n\n"
                  "Der niedrigere Betrag gilt für die Stapelverarbeitung "
                  "(dauert bis zu einem Tag), der höhere für sofort. Sie "
                  "brauchen einen eigenen Zugangsschlüssel und Guthaben "
                  "bei Anthropic.\n\n"
                  "Die Bilder werden dafür verkleinert an einen Dienst in "
                  "den USA geschickt. Ihre Originaldateien bleiben "
                  "unberührt.\n\n"
                  "Dafür: gute Schlagwörter, in ein bis zwei "
                  "Stunden durch.")
            )
        )
        if not zugang.vorhanden():
            innen.addWidget(
                Fliesstext(
                    _("Noch kein Zugangsschlüssel hinterlegt – danach "
                      "wird gefragt."),
                    leise=True,
                )
            )
        lage.addWidget(kasten)

        # -- Lokal ---------------------------------------------------------
        kasten2, innen2 = _kasten(self)
        self.lokal = QRadioButton(_("Lokales Modell – auf Ihrem Rechner"))
        self.lokal.setChecked(wahl.ist_lokal)
        self.gruppe.addButton(self.lokal)
        innen2.addWidget(self.lokal)
        innen2.addWidget(Ueberschrift(_("Kostet kein Geld")))
        innen2.addWidget(Fliesstext(lokal.hinweis()))

        vorhandene = lokal.modelle()
        zeile = QHBoxLayout()
        self.modellfeld = QComboBox()
        self.modellfeld.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        if vorhandene:
            self.modellfeld.addItems(vorhandene)
            if wahl.modell in vorhandene:
                self.modellfeld.setCurrentText(wahl.modell)
        else:
            self.modellfeld.addItem(lokal.MODELL)
            self.modellfeld.setEnabled(False)
        zeile.addWidget(self.modellfeld)
        zeile.addStretch(1)
        innen2.addLayout(zeile)

        if not lokal.laeuft():
            self.lokal.setEnabled(False)
            innen2.addWidget(
                Fliesstext(
                    _("Auf diesem Rechner läuft kein lokales Modell. So "
                      "richten Sie eines ein:") + "\n\n" + lokal.einrichtung(),
                    leise=True,
                )
            )
        lage.addWidget(kasten2)

        self.folge = Fliesstext("", leise=True)
        lage.addWidget(self.folge)
        self.claude.toggled.connect(self._folge_zeigen)
        self._folge_zeigen()

        knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        knoepfe.button(QDialogButtonBox.Ok).setText(_("Weiter"))
        knoepfe.button(QDialogButtonBox.Cancel).setText(_("Abbrechen"))
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        lage.addWidget(knoepfe)

        self.setMinimumWidth(zeichen_breit(self, 72))

    @Slot()
    def _folge_zeigen(self, _an: bool = False) -> None:
        if self.claude.isChecked():
            self.folge.setText(
                _("Gewählt: Claude. Vor dem Start wird noch einmal genau "
                  "angezeigt, was es kostet.")
            )
        else:
            self.folge.setText(
                _("Gewählt: lokales Modell. Es entstehen keine Kosten.")
            )

    def ergebnis(self) -> dienst.Wahl:
        if self.lokal.isChecked():
            return dienst.Wahl(dienst.LOKAL, self.modellfeld.currentText())
        return dienst.Wahl(dienst.CLAUDE)
