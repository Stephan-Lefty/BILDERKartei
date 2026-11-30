"""Das Hilfefenster.

Wer im Programm nicht weiterkommt, klickt auf »Hilfe« – nicht auf
GitHub und nicht in eine README. Deshalb steht hier, was dort steht,
und nicht ein Verweis darauf.

**Ein eigenes Fenster und kein modaler Dialog.** Hilfe liest man,
während man etwas tut; ein Dialog, der das Hauptfenster sperrt,
zwingt zum Auswendiglernen und Wegklicken.

Der Inhalt liegt in `bilderkartei/hilfetext.py` – getrennt, damit ein
Test belegen kann, dass beide Sprachen dieselben Abschnitte haben.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .. import PROGRAMM, hilfetext, sprache
from ..sprache import _
from .bausteine import ENG, NORMAL, zeichen_breit, zeilen_hoch


class HilfeFenster(QWidget):
    """Die Hilfe, zum Danebenlegen."""

    def __init__(self, parent=None) -> None:
        # Ohne Elternteil als eigenes Fenster, aber mit `Qt.Window`
        # samt Verweis auf das Hauptfenster: So bleibt es diesem
        # zugeordnet (Fensterverwalter, Taskleiste) und sperrt es
        # trotzdem nicht.
        super().__init__(parent, Qt.Window)
        self.setWindowTitle(_("Hilfe zu {programm}").format(programm=PROGRAMM))

        lage = QVBoxLayout(self)
        rand = zeichen_breit(self, NORMAL)
        lage.setContentsMargins(rand, rand, rand, rand)
        lage.setSpacing(zeichen_breit(self, ENG))

        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        self.text.setHtml(hilfetext.als_html(sprache.aktuelle()))
        lage.addWidget(self.text, 1)

        knoepfe = QDialogButtonBox(QDialogButtonBox.Close)
        knoepfe.button(QDialogButtonBox.Close).setText(_("Schließen"))
        knoepfe.rejected.connect(self.close)
        lage.addWidget(knoepfe)

        # Maße aus der Schrift, nicht geraten: 64 Zeichen Breite ist
        # die Spanne, in der sich Fließtext gut liest, 30 Zeilen Höhe
        # zeigt einen Abschnitt am Stück.
        self.resize(zeichen_breit(self, 64), zeilen_hoch(self, 30))

        QShortcut(QKeySequence(Qt.Key_Escape), self, self.close)
