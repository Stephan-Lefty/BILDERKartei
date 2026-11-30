"""Welches Bildbearbeitungsprogramm die Bilder öffnen soll.

Ein Programm genügt – die Ausnahme für Rohdateien ist zugeklappt und
muss ausdrücklich aufgeklappt werden. Wer nur GIMP benutzt, soll nicht
zwei Entscheidungen treffen müssen.

**Was gefunden wurde, steht zur Auswahl; geraten wird nichts.** Und was
das Programm mit dem Original macht, steht dabei: Ein RAW-Entwickler
schreibt in eine Begleitdatei, GIMP überschreibt beim Speichern das
Original. Das sollte man wissen, bevor man es herausfindet.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import bildbearbeitung
from .bausteine import ENG, NORMAL, Fliesstext, Ueberschrift, zeichen_breit
from ..sprache import _


class _Auswahl(QWidget):
    """Ein Auswahlfeld mit »Anderes Programm …« daneben."""

    def __init__(self, gefundene: list[bildbearbeitung.Programm], parent=None) -> None:
        super().__init__(parent)
        lage = QHBoxLayout(self)
        lage.setContentsMargins(0, 0, 0, 0)

        self.feld = QComboBox()
        # Die Breite kommt aus dem längsten Eintrag, nicht aus einer
        # geratenen Punktzahl: Ein aufgeklapptes Feld, das »darktab…«
        # zeigt, ist keine Auswahl.
        self.feld.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.feld.addItem(_("— keines —"), None)
        for programm in gefundene:
            self.feld.addItem(programm.name, programm)
        lage.addWidget(self.feld, 1)

        knopf = QPushButton(_("Anderes Programm …"))
        knopf.clicked.connect(self._selbst_waehlen)
        lage.addWidget(knopf)

    @Slot()
    def _selbst_waehlen(self) -> None:
        pfad, _ = QFileDialog.getOpenFileName(
            self, _("Welches Programm soll die Bilder öffnen?"), str(Path.home())
        )
        if not pfad:
            return
        programm = bildbearbeitung.aus_pfad(Path(pfad))
        self.feld.addItem(programm.name, programm)
        self.feld.setCurrentIndex(self.feld.count() - 1)

    def setzen(self, programm: bildbearbeitung.Programm | None) -> None:
        if programm is None:
            self.feld.setCurrentIndex(0)
            return
        for reihe in range(self.feld.count()):
            vorhanden = self.feld.itemData(reihe)
            if vorhanden is not None and vorhanden.befehl == programm.befehl:
                self.feld.setCurrentIndex(reihe)
                return
        self.feld.addItem(programm.name, programm)
        self.feld.setCurrentIndex(self.feld.count() - 1)

    def gewaehlt(self) -> bildbearbeitung.Programm | None:
        return self.feld.currentData()


class ProgrammWahl(QDialog):
    """Der Dialog hinter »Bildbearbeitung wählen«."""

    def __init__(self, wahl: bildbearbeitung.Wahl, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(_("Bildbearbeitungsprogramm"))
        gefundene = bildbearbeitung.gefundene()

        lage = QVBoxLayout(self)
        rand = zeichen_breit(self, NORMAL)
        lage.setContentsMargins(rand, rand, rand, rand)
        lage.setSpacing(zeichen_breit(self, ENG))

        if gefundene:
            namen = ", ".join(p.name for p in gefundene)
            lage.addWidget(Fliesstext(f"Auf diesem Rechner gefunden: {namen}.", leise=True))
        else:
            lage.addWidget(
                Fliesstext(
                    "Es wurde kein bekanntes Bildbearbeitungsprogramm gefunden. "
                    "Über »Anderes Programm …« können Sie eines auswählen.",
                    leise=True,
                )
            )

        lage.addWidget(Ueberschrift(_("Bilder öffnen mit")))
        self.haupt = _Auswahl(gefundene)
        self.haupt.setzen(wahl.programm)
        lage.addWidget(self.haupt)

        self.haken = QCheckBox(_("Für Rohdateien ein anderes Programm benutzen"))
        self.haken.setToolTip(
            _("Rohdateien sind die unbearbeiteten Aufnahmen der Kamera "
              "(CR3, NEF, ARW, RAF und ähnliche).")
        )
        self.haken.toggled.connect(self._haken_umgelegt)
        lage.addWidget(self.haken)

        self.roh = _Auswahl(gefundene)
        self.roh.setzen(wahl.fuer_roh)
        lage.addWidget(self.roh)

        self.haken.setChecked(wahl.fuer_roh is not None)
        self._haken_umgelegt(self.haken.isChecked())

        self.warnung = Fliesstext("", leise=True)
        lage.addWidget(self.warnung)
        self.haupt.feld.currentIndexChanged.connect(self._warnung_auffrischen)
        self.roh.feld.currentIndexChanged.connect(self._warnung_auffrischen)
        self._warnung_auffrischen()

        knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        knoepfe.button(QDialogButtonBox.Ok).setText(_("Übernehmen"))
        knoepfe.button(QDialogButtonBox.Cancel).setText(_("Abbrechen"))
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        lage.addWidget(knoepfe)

        # Nach allen Show-Ereignissen messen: Vorher steht die Größe des
        # Dialogs fest, bevor die Felder auf ihren Inhalt gewachsen sind.
        self.adjustSize()

    @Slot(bool)
    def _haken_umgelegt(self, an: bool) -> None:
        self.roh.setVisible(an)
        if not an:
            self.roh.setzen(None)
        self.adjustSize()

    @Slot()
    def _warnung_auffrischen(self) -> None:
        """Sagen, was mit dem Original passiert – bevor es passiert."""
        gewaehlt = [self.haupt.gewaehlt()]
        if self.haken.isChecked():
            gewaehlt.append(self.roh.gewaehlt())
        riskant = [p.name for p in gewaehlt if p is not None and not p.schont_original]
        if riskant:
            self.warnung.setText(
                _("Hinweis: {namen} bearbeitet die Originaldatei. Wenn Sie "
                  "dort speichern, wird Ihr Bild überschrieben. "
                  "RAW-Entwickler wie darktable legen ihre Änderungen "
                  "dagegen in einer Begleitdatei ab und lassen das Original "
                  "unberührt.").format(namen=", ".join(riskant))
            )
        else:
            self.warnung.setText(
                _("Die gewählten Programme lassen Ihre Originaldateien unberührt.")
            )

    def ergebnis(self) -> bildbearbeitung.Wahl:
        return bildbearbeitung.Wahl(
            programm=self.haupt.gewaehlt(),
            fuer_roh=self.roh.gewaehlt() if self.haken.isChecked() else None,
        )
