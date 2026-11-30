"""Den Zugangsschlüssel eingeben.

Ein Feld, ein Knopf, und davor in Worten, wozu das gut ist und was es
kostet. Wer hier landet, hat gerade »Verschlagworten« angeklickt und
will nicht erst eine Anleitung lesen.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer, Slot
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import zugang
from .bausteine import ENG, NORMAL, Eingabefeld, Fliesstext, Ueberschrift, zeichen_breit
from ..sprache import _


class SchluesselDialog(QDialog):
    """Nimmt den Schlüssel entgegen und legt ihn ab."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(_("Zugang zur Bilderkennung"))

        lage = QVBoxLayout(self)
        rand = zeichen_breit(self, NORMAL)
        lage.setContentsMargins(rand, rand, rand, rand)
        lage.setSpacing(zeichen_breit(self, ENG))

        lage.addWidget(Ueberschrift(_("Zugangsschlüssel")))

        # Der Erklärtext steht in einem Rollbereich.
        #
        # Ohne ihn hängt die nötige Höhe an der Schriftgröße, und bei
        # 24 pt braucht der Text 608 Punkte, wo 570 zugeteilt sind –
        # die letzten Zeilen fehlen dann, und darin steht, wo man den
        # Schlüssel herbekommt. Den Text zu kürzen wäre nur die
        # Vertagung desselben Problems auf die nächste Schriftgröße.
        rollbereich = QScrollArea()
        rollbereich.setWidgetResizable(True)
        rollbereich.setFrameShape(QFrame.NoFrame)
        inhalt = QWidget()
        innen = QVBoxLayout(inhalt)
        innen.setContentsMargins(0, 0, 0, 0)
        innen.addWidget(
            Fliesstext(
                _("Zum Verschlagworten schickt BILDERKartei Ihre Bilder "
                  "verkleinert an die Bilderkennung von Anthropic. Dafür "
                  "brauchen Sie einen eigenen Zugangsschlüssel.")
                + "\n\n"
                + _("Den bekommen Sie hier – anmelden und Guthaben "
                    "aufladen:")
                + "\n\nhttps://platform.claude.com\n\n"
                + _("Den Schlüssel selbst erstellen Sie auf dieser Seite:")
                + "\n\nhttps://platform.claude.com/settings/keys\n\n"
                + _("Abgerechnet wird nach Verbrauch von Ihrem Guthaben – "
                    "BILDERKartei zeigt vor jedem Lauf an, womit zu rechnen "
                    "ist.")
            )
        )
        innen.addStretch(1)
        rollbereich.setWidget(inhalt)
        lage.addWidget(rollbereich, 1)

        self.feld = Eingabefeld()
        self.feld.setEchoMode(QLineEdit.Password)
        self.feld.setPlaceholderText("sk-ant-…")
        self.feld.textChanged.connect(self._pruefen)
        lage.addWidget(self.feld)

        self.hinweis = Fliesstext("", leise=True)
        lage.addWidget(self.hinweis)

        self.knoepfe = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        self.knoepfe.button(QDialogButtonBox.Ok).setText(_("Hinterlegen"))
        self.knoepfe.button(QDialogButtonBox.Cancel).setText(_("Abbrechen"))
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)
        lage.addWidget(self.knoepfe)

        if zugang.gespeicherter():
            self.hinweis.setText(
                _("Es ist bereits ein Schlüssel hinterlegt. Ein neuer "
                  "ersetzt ihn.")
            )
        self._pruefen("")

        # Eine Mindestbreite, bevor gemessen wird: Ein umbrechender Text
        # in einem schmalen Dialog wird hoch statt breit, und die Höhe
        # steht dann nicht mehr zur Verfügung.
        self.setMinimumWidth(zeichen_breit(self, 62))
        # Und die Größe erst setzen, wenn das Layout durch ist. Qt
        # schickt das Show-Ereignis zuerst an den Dialog und dann an
        # seinen Inhalt - wer vorher misst, misst den leeren Rahmen.
        # Bei 20 und 24 Punkt fehlten so 74 beziehungsweise 177 Punkte
        # Höhe; gefunden hat das werkzeuge/lesbarkeit.py, nicht ich.
        QTimer.singleShot(0, self._hoehe_nachziehen)

    @Slot()
    def _hoehe_nachziehen(self) -> None:
        self.adjustSize()

    @Slot(str)
    def _pruefen(self, _text: str = "") -> None:
        wert = self.feld.text().strip()
        gut = zugang.sieht_aus_wie_schluessel(wert)
        self.knoepfe.button(QDialogButtonBox.Ok).setEnabled(gut)
        if not wert:
            return
        if gut:
            self.hinweis.setText(
                _("Sieht nach einem Schlüssel aus. Ob er gilt, zeigt der "
                  "erste Lauf.")
            )
        else:
            self.hinweis.setText(
                _(
                    "Ein Schlüssel beginnt mit »{anfang}« und ist deutlich "
                    "länger. Bitte vollständig einfügen."
                ).format(anfang=zugang.VORSILBE)
            )

    def accept(self) -> None:  # noqa: D102
        zugang.speichern(self.feld.text())
        super().accept()
