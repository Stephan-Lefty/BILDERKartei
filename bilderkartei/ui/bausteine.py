"""Gemeinsame Bauteile der Oberfläche.

Hier stehen die Lösungen für drei Qt-Eigenheiten, die in MailBurg jeweils
einen Fehlerbericht gekostet haben. Wer hier etwas ändert, sollte den
Grund kennen:

**Geratene Pixelzahlen sitzen falsch, sobald jemand die Schrift ändert.**
Jede feste Breite in einer Oberfläche, deren Schriftgröße einstellbar ist,
ist ein Fehler, der auf sein Auftreten wartet. Gerechnet wird aus der
Schriftmetrik – `zeichen_breit()` und `zeilen_hoch()`.

**Ein umbrechender Text muss nach der nötigen Höhe gefragt werden.** Qt tut
das nur auf ausdrückliche Ansage (`setHeightForWidth`). Ohne sie wird der
Absatz zusammengedrückt und bricht mitten im Satz ab.

**`QLineEdit` kennt seinen Inhalt nicht.** Seine Mindestgröße ist eine
Konstante; in einer Zeile mit einem Knopf schrumpft es auf gut hundert
Punkte, egal was darinsteht – und aus einem Pfad wird »erbird«.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QPalette
from PySide6.QtWidgets import (
    QLabel,
    QLineEdit,
    QSizePolicy,
    QWidget,
)

from .. import farben

#: Breite eines Eingabefelds in Zeichen, bevor gedeckelt wird. Ein langer
#: Pfad sprengt sonst das Fenster.
FELD_ZEICHEN = 45

#: Abstände, ebenfalls in Zeichenbreiten statt in Punkten.
ENG = 0.5
NORMAL = 1.0
WEIT = 1.5


def zeichen_breit(widget: QWidget, zeichen: float = 1.0) -> int:
    """Breite in Vielfachen der mittleren Zeichenbreite.

    Grundlage für jede waagerechte Maßangabe. Wächst die Schrift, wächst
    das Maß mit - genau das ist der Zweck.
    """
    return int(QFontMetrics(widget.font()).averageCharWidth() * zeichen)


def zeilen_hoch(widget: QWidget, zeilen: float = 1.0) -> int:
    """Höhe in Vielfachen der Zeilenhöhe."""
    return int(QFontMetrics(widget.font()).height() * zeilen)


class Fliesstext(QLabel):
    """Ein Absatz, der umbricht und seine Höhe selbst kennt.

    Das `setHeightForWidth` in der Größenpolitik ist der ganze Punkt:
    Ohne das fragt das Layout nie nach der nötigen Höhe, und der Text
    wird auf eine Zeile zusammengedrückt.

    Die Breite in `sizeHint` darf **nicht** null sein. Ein `QSize(0, …)`
    liest das Layout als »braucht keine Breite«; es hält den Absatz dann
    für so breit wie der schmalste Nachbar und fragt nach der Höhe für
    diese Breite. In MailBurg wurde daraus ein Fenster von 718 Punkten
    Höhe für 225 Punkte Text.
    """

    def __init__(self, text: str = "", leise: bool = False, parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)
        politik = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        politik.setHeightForWidth(True)
        self.setSizePolicy(politik)
        if leise:
            self.setForegroundRole(QPalette.PlaceholderText)

    def sizeHint(self):  # noqa: N802 – Qt gibt den Namen vor
        masz = super().sizeHint()
        masz.setWidth(max(masz.width(), zeichen_breit(self, 40)))
        return masz


class Eingabefeld(QLineEdit):
    """Ein Eingabefeld, das so breit aufgeht, wie sein Inhalt es braucht.

    Gedeckelt bei `FELD_ZEICHEN`, weil ein langer Pfad sonst das Fenster
    sprengt - und ein Fenster, das breiter ist als der Bildschirm, ist
    schlimmer als ein abgeschnittener Pfad.
    """

    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setClearButtonEnabled(True)

    def sizeHint(self):  # noqa: N802
        masz = super().sizeHint()
        gebraucht = QFontMetrics(self.font()).horizontalAdvance(self.text() or " " * 20)
        deckel = zeichen_breit(self, FELD_ZEICHEN)
        masz.setWidth(min(max(masz.width(), gebraucht + zeichen_breit(self, 3)), deckel))
        return masz

    def minimumSizeHint(self):  # noqa: N802
        masz = super().minimumSizeHint()
        masz.setWidth(max(masz.width(), zeichen_breit(self, 20)))
        return masz


class Ueberschrift(QLabel):
    """Eine Bereichsüberschrift – größer und halbfett, ohne feste Punktzahl."""

    def __init__(self, text: str, parent: QWidget | None = None):
        super().__init__(text, parent)
        schrift = self.font()
        schrift.setBold(True)
        schrift.setPointSizeF(schrift.pointSizeF() * 1.15)
        self.setFont(schrift)


def stilvorlage(dunkel: bool) -> str:
    """Das Stylesheet des Fensters.

    **Farben kommen aus der Systempalette, wo es geht.** Feste Werte säßen
    im dunklen Thema oder bei einem Hochkontrast-Thema falsch. Gesetzt
    werden nur die Stellen, an denen die Marke sichtbar sein soll - und
    dort die Werte aus der gemeinsamen Palette, nicht geratene.
    """
    linie = farben.GRAU_DUNKEL if dunkel else farben.GRAU_HELL
    leise = farben.GRAU_MITTE if dunkel else farben.GRAU_LEISE
    return f"""
    QFrame#Bereich {{
        border: 1px solid {linie};
        border-radius: 4px;
    }}
    QLabel#Leise {{ color: {leise}; }}
    QLabel#Marke {{ color: {farben.BLAU_LEUCHT if dunkel else farben.BLAU}; }}
    QPushButton#Haupt {{
        background: {farben.BLAU};
        color: {farben.WEISS};
        border: 1px solid {farben.BLAU_DUNKEL};
        border-radius: 4px;
        padding: 4px 12px;
        font-weight: bold;
    }}
    QPushButton#Haupt:hover  {{ background: {farben.BLAU_HELL}; }}
    QPushButton#Haupt:disabled {{
        background: {linie};
        color: {leise};
        border-color: {linie};
    }}
    QSplitter::handle {{ background: {linie}; }}
    QSplitter::handle:horizontal {{ width: 3px; }}
    QSplitter::handle:vertical   {{ height: 3px; }}
    """


def ist_dunkel(widget: QWidget) -> bool:
    """Ob das Systemthema dunkel ist.

    Gefragt wird die Palette und nicht eine Einstellung: Wer sein Thema
    im laufenden Betrieb wechselt, soll nicht neu starten müssen.
    """
    palette = widget.palette()
    grund = palette.color(QPalette.Window)
    return grund.lightness() < 128
