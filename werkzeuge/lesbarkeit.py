"""Jedes Fenster bei jeder Schriftgröße auf abgeschnittenen Text prüfen.

    QT_QPA_PLATFORM=offscreen python3 werkzeuge/lesbarkeit.py

Der Anlass steht in der Entstehungsgeschichte: Der Knopf »Im
Bildbearbeitungsprogramm öffnen« kam als »n Bildbearbeitungsprogramm
öffne« heraus. Aufgefallen ist das nur, weil ich zufällig auf ein Bild
des Fensters geschaut habe – im Quelltext sieht so etwas tadellos aus.

Geprüft wird bei **9 bis 24 Punkt**. Das ist der eigentliche Zweck: Die
meisten Befunde treten erst bei vergrößerter Schrift auf, also genau bei
denen, die sie vergrößert haben, weil sie sonst schlecht lesen. Wer nur
in der Vorgabegröße hinsieht, prüft die Oberfläche der anderen nicht.

**Was dieses Werkzeug nicht findet, ist damit nicht in Ordnung.** Qt
meldet offscreen »does not support propagateSizeHints«; Fenstergrößen
sind dort nicht verlässlich zu messen. Was es findet, ist echt – was es
auslässt, nennt es am Ende ausdrücklich.
"""

from __future__ import annotations

import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

from PySide6.QtGui import QFont, QFontMetrics  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QComboBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

#: Die Schriftgrößen, die durchgespielt werden.
GROESSEN = (9, 12, 16, 20, 24)

#: So viele Punkte Fehlbreite werden hingenommen. Qt rundet beim Messen,
#: und ein Punkt Unterschied ist keiner.
TOLERANZ = 2

#: Wie viel breiter ein Text ausfallen darf als hier gemessen, ohne
#: dass er abschneidet.
#:
#: **Diese Prüfung misst mit den Schriften dieses Rechners, und die CI
#: hat andere.** Am 02.12.2026 war eine Überschrift hier mit 159
#: Punkten bequem untergebracht und brauchte in der CI 213 – ein
#: Drittel mehr, bei 202 verfügbaren. Lokal grün, dort rot, und das
#: bei einem Text, den ich eine Stunde zuvor selbst eingesetzt hatte.
#:
#: Ein Text, der hier gerade so passt, ist deshalb kein Beleg. Was
#: innerhalb dieser Reserve liegt, wird als **knapp** ausgewiesen: Es
#: lässt den Lauf nicht scheitern – die Zahl ist geschätzt, und eine
#: Schätzung darf keine Arbeit blockieren – aber es steht da, bevor
#: die CI es findet.
#:
#: **Nur für Beschriftungen.** Ein Knopf bekommt vom Layout genau die
#: Breite, die er fordert – wächst die Schrift, wächst er mit, und
#: »hat 98 Punkte für 98« ist bei ihm kein knapper Fall, sondern das
#: Sollmaß. Eine Beschriftung in einer Spalte fester Breite hat diese
#: Hilfe nicht: Dort entscheidet die Spalte, nicht der Text.
RESERVE = 1.35


@dataclass
class Befund:
    fenster: str
    groesse: int
    bauteil: str
    text: str
    hat: int
    braucht: int

    @property
    def nur_knapp(self) -> bool:
        """Passt hier, würde aber mit breiteren Schriften abschneiden."""
        return self.hat + TOLERANZ >= self.braucht

    def __str__(self) -> str:
        kurz = self.text if len(self.text) <= 45 else self.text[:42] + "…"
        wie = (
            f"hat {self.hat} Punkte, braucht {self.braucht}"
            if not self.nur_knapp
            else f"hat {self.hat} Punkte für {self.braucht} – "
                 f"zu wenig Reserve für breitere Schriften"
        )
        return f"  {self.fenster} @ {self.groesse}pt · {self.bauteil}: »{kurz}« {wie}"


def _bauplaene(kartei_datei: Path):
    """Jedes Fenster der Oberfläche, mit dem Weg, es zu bauen.

    Eine Tabelle und kein Programm: Ein neues Fenster ohne Eintrag hier
    wird nie geprüft, und das fällt niemandem auf. Der Test in
    `tests/test_lesbarkeit.py` zählt deshalb nach, ob die Tabelle
    vollständig ist.
    """
    from bilderkartei import bildbearbeitung
    from bilderkartei.ui.aufraeumen import Aufraeumdialog
    from bilderkartei.ui.dienstwahl import DienstWahl
    from bilderkartei.ui.grossansicht import Grossansicht
    from bilderkartei.ui.hilfe import HilfeFenster
    from bilderkartei.ui.schluessel import SchluesselDialog
    from bilderkartei.verschlagwortung import Gruppe
    from bilderkartei.ui.hauptfenster import Hauptfenster
    from bilderkartei.ui.programmwahl import ProgrammWahl

    return {
        "Hauptfenster": lambda: Hauptfenster(kartei_datei),
        "HilfeFenster": HilfeFenster,
        "ProgrammWahl (leer)": lambda: ProgrammWahl(bildbearbeitung.Wahl()),
        "ProgrammWahl (gefüllt)": lambda: ProgrammWahl(bildbearbeitung.vorschlag()),
        "Grossansicht": Grossansicht,
        "DienstWahl": lambda: DienstWahl(5405),
        "SchluesselDialog": SchluesselDialog,
        "Aufraeumdialog": lambda: Aufraeumdialog(
            [
                Gruppe("berg", ("gebirge", "bergkette"), "dasselbe Motiv"),
                Gruppe("baum", ("baeume",), "Einzahl und Mehrzahl"),
            ],
            {"gebirge": 12, "bergkette": 3, "baeume": 40},
        ),
    }


def _pruefen(fenster: QWidget, name: str, groesse: int) -> tuple[list[Befund], int]:
    """Alle Bauteile messen. Gibt Befunde und die Zahl der Ausgelassenen zurück."""
    befunde: list[Befund] = []
    ausgelassen = 0
    for bauteil in fenster.findChildren(QWidget):
        if not bauteil.isVisible() and bauteil.parent() is not None:
            # Versteckte Felder tragen die Breite, die das Layout ihnen
            # zugeteilt hat, während ihr Platz belegt war - sie zu messen
            # meldet Fehler, die im Betrieb nicht auftreten.
            ausgelassen += 1
            continue
        if bauteil.width() <= 1 or bauteil.height() <= 1:
            # Noch keine Geometrie zugeteilt. Ein Bauteil mit null Punkten
            # Höhe ist kein Befund, sondern ein Messfehler - und der erste
            # Lauf dieses Werkzeugs hat genau deshalb fünf Fehler gemeldet,
            # die es nicht gab.
            ausgelassen += 1
            continue
        befund = _bauteil_pruefen(bauteil, name, groesse)
        if befund is not None:
            befunde.append(befund)
    return befunde, ausgelassen


def _bauteil_pruefen(bauteil: QWidget, name: str, groesse: int) -> Befund | None:
    metrik = QFontMetrics(bauteil.font())

    if isinstance(bauteil, QPushButton) and bauteil.text():
        # Qt rechnet den Rahmen über sizeHint mit ein; die reine
        # Textbreite wäre zu großzügig und meldete nichts.
        braucht = bauteil.sizeHint().width()
        if bauteil.width() + TOLERANZ < braucht:
            return Befund(name, groesse, "Knopf", bauteil.text(), bauteil.width(), braucht)

    elif isinstance(bauteil, QComboBox):
        for reihe in range(bauteil.count()):
            braucht = metrik.horizontalAdvance(bauteil.itemText(reihe)) + 30
            if bauteil.width() + TOLERANZ < braucht:
                return Befund(
                    name, groesse, "Auswahlfeld", bauteil.itemText(reihe),
                    bauteil.width(), braucht,
                )

    elif isinstance(bauteil, QLineEdit):
        inhalt = bauteil.text() or bauteil.placeholderText()
        if inhalt:
            # Ein Platzhalter darf abschneiden – er ist ein Beispiel,
            # kein Inhalt. Geprüft wird deshalb etwas anderes: ob das
            # Feld für **echten** Text reicht, und das heißt mindestens
            # zwanzig Zeichen.
            #
            # Die Meldung nannte früher die Breite des Platzhalters als
            # »braucht«. Das war eine Zahl, die mit der Prüfung nichts
            # zu tun hatte, und sie hat genau das angerichtet, was eine
            # falsche Meldung anrichtet: Sie stand am 30.11.2026 auf
            # »hat 116 Punkte, braucht 103« – also reichlich Platz –
            # und wurde trotzdem gemeldet. Ich habe daraufhin den
            # Platzhalter gekürzt statt das Feld zu verbreitern.
            braucht = metrik.averageCharWidth() * 20
            if bauteil.width() < braucht:
                return Befund(
                    name,
                    groesse,
                    "Eingabefeld (zu schmal für Text)",
                    inhalt,
                    bauteil.width(),
                    braucht,
                )

    elif isinstance(bauteil, QLabel) and bauteil.text() and not bauteil.pixmap():
        if bauteil.wordWrap():
            # Umbrechender Text: Passt die zugeteilte Höhe zu dem, was er
            # bei dieser Breite braucht?
            braucht = bauteil.heightForWidth(bauteil.width())
            if braucht > 0 and bauteil.height() + TOLERANZ < braucht:
                return Befund(
                    name, groesse, "Fließtext (Höhe)", bauteil.text(),
                    bauteil.height(), braucht,
                )
        else:
            braucht = metrik.horizontalAdvance(bauteil.text())
            if bauteil.width() + TOLERANZ < braucht * RESERVE:
                return Befund(
                    name, groesse, "Beschriftung", bauteil.text(),
                    bauteil.width(), braucht,
                )
    return None


def lauf() -> tuple[list[Befund], int]:
    """Alle Fenster bei allen Größen durchspielen."""
    anwendung = QApplication.instance() or QApplication([])
    alle: list[Befund] = []
    ausgelassen = 0

    with tempfile.TemporaryDirectory(prefix="lesbarkeit-") as arbeit:
        kartei_datei = Path(arbeit) / "kartei.sqlite"
        for groesse in GROESSEN:
            schrift = QFont(anwendung.font())
            schrift.setPointSize(groesse)
            anwendung.setFont(schrift)

            for name, bauen in _bauplaene(kartei_datei).items():
                fenster = bauen()
                fenster.show()
                # Mehrfach: Das Layout teilt die Geometrie erst nach dem
                # Show-Ereignis zu, und verzögerte Aufbauten (QTimer mit
                # null Millisekunden) laufen erst im nächsten Durchgang.
                for _ in range(3):
                    anwendung.processEvents()
                if fenster.layout() is not None:
                    fenster.layout().activate()
                anwendung.processEvents()
                gefunden, uebergangen = _pruefen(fenster, name, groesse)
                alle.extend(gefunden)
                ausgelassen += uebergangen
                # hide() statt close(): Ein Fenster kann das Schließen mit
                # einer Rückfrage beantworten, und ein Messwerkzeug sieht
                # an, es bedient nicht.
                fenster.hide()
                if hasattr(fenster, "werkstatt"):
                    fenster.werkstatt.anhalten()
                    fenster.werkstatt.wait(1000)
                if hasattr(fenster, "kartei"):
                    fenster.kartei.schliessen()
                anwendung.processEvents()
    return alle, ausgelassen


def fensternamen() -> set[str]:
    """Die Namen der Fensterklassen, die hier geprüft werden.

    Für den Wächtertest: Ein neues Fenster ohne Eintrag in `_bauplaene`
    wird nie geprüft, und das fällt niemandem auf. Genau das ist bei
    MailBurg passiert – zehn von einunddreißig Fenstern, und das
    Werkzeug meldete dazu brav »nichts abgeschnitten«.
    """
    import tempfile as _t

    with _t.TemporaryDirectory() as arbeit:
        return {
            bauen.__name__ if hasattr(bauen, "__name__") and bauen.__name__ != "<lambda>"
            else name
            for name, bauen in _bauplaene(Path(arbeit) / "k.sqlite").items()
        }


def main() -> int:
    """Jedes Fenster in jeder Sprache und jeder Schriftgröße.

    **Beide Sprachen, und das ist kein Luxus.** Englische Beschriftungen
    sind oft länger als deutsche – »Choose image editor« gegen
    »Bildbearbeitung wählen« geht knapp aus, aber »Remove selected«
    gegen »Ausgewählte entfernen« nicht. Eine Prüfung, die nur die
    Ausgangssprache ansieht, erklärt die Hälfte der Oberfläche für
    heil, ohne sie angesehen zu haben.
    """
    from bilderkartei import sprache

    vorher = sprache.aktuelle()
    befunde: list[str] = []
    knappe: list[str] = []
    ausgelassen = 0
    try:
        for kuerzel in sprache.SPRACHEN:
            sprache.setzen(kuerzel)
            teil, uebergangen = lauf()
            for b in teil:
                (knappe if b.nur_knapp else befunde).append(f"[{kuerzel}] {b}")
            ausgelassen += uebergangen
    finally:
        sprache.setzen(vorher)

    anzahl_fenster = len(_bauplaene(Path("/nonexistent/k.sqlite")))
    print(
        f"{anzahl_fenster} Fenster in {len(sprache.SPRACHEN)} Sprachen "
        f"bei {len(GROESSEN)} Schriftgrößen "
        f"({', '.join(f'{g}pt' for g in GROESSEN)}) geprüft.\n"
    )
    if befunde:
        print(f"{len(befunde)} Befunde:\n")
        for befund in befunde:
            print(befund)
    else:
        print("Nichts abgeschnitten.")

    if knappe:
        # Kein Grund zu scheitern: Diese Texte passen. Sie passen nur
        # ohne Reserve, und die Schriften der CI sind breiter als die
        # hier. Wer eine Beschriftung ändert, soll es hier sehen.
        print(
            f"\nDazu {len(knappe)} ohne Reserve "
            f"(passt hier, gefährdet bei breiteren Schriften):\n"
        )
        for befund in knappe:
            print(befund)

    print(
        f"\nAusgelassen: {ausgelassen} Bauteile (versteckt oder ohne zugeteilte "
        "Geometrie). Nicht geprüft: Fenstergrößen – offscreen meldet Qt "
        "»does not support propagateSizeHints« – und alles, was erst nach "
        "einer Bedienung erscheint."
    )
    return 1 if befunde else 0


if __name__ == "__main__":
    sys.exit(main())
