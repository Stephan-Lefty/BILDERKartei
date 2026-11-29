"""Was im Hintergrund läuft, damit das Fenster bedienbar bleibt.

Ein Durchlauf über ein gewachsenes Bildarchiv dauert Minuten – allein das
Auflisten der Dateien auf einer externen Platte. Liefe das im Fenster,
sähe das Programm in dieser Zeit abgestürzt aus.

**Keine Lambdas an diesen Signalen.** Qt kann einem Lambda keinen Faden
zuordnen und ruft es deshalb **sofort** auf, also im Arbeitsfaden. Wer
darin ein Widget anfasst, bekommt ein Fenster, das sich noch verschieben
lässt und innen tot ist. In MailBurg hat genau das einen Tag gekostet;
verbunden wird hier ausschließlich mit Methoden des Fensters.

**Die Datenbank gehört dem Faden, der sie geöffnet hat.** SQLite-
Verbindungen sind nicht fadenübergreifend benutzbar. Der Arbeitsfaden
öffnet deshalb seine eigene und schließt sie, bevor er endet – das ist
zugleich die Vorsorge gegen `WinError 32` beim Aufräumen.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from .. import erkennung
from ..datenbank import Kartei


@dataclass
class Bilanz:
    """Was ein Durchlauf ergeben hat."""

    gefunden: int = 0
    neu: int = 0
    wiedergesehen: int = 0
    unlesbar: int = 0
    abgebrochen: bool = False

    def als_satz(self) -> str:
        """Ein Satz für die Statuszeile – in Worten, nicht in Feldnamen.

        Was übergangen wurde, wird genannt. Eine stille Auslassung wäre
        schlimmer als keine: Wer nicht erfährt, dass drei Dateien
        unlesbar waren, sucht sie später vergeblich in der Kartei.
        """
        if self.abgebrochen:
            anfang = f"Abgebrochen. {self.gefunden} Bilder angesehen"
        elif self.gefunden == 0:
            return "In diesem Ordner wurden keine Bilder gefunden."
        else:
            anfang = f"{self.gefunden} Bilder angesehen"

        teile = [anfang]
        if self.neu:
            teile.append(f"{self.neu} neu aufgenommen")
        if self.wiedergesehen:
            teile.append(f"{self.wiedergesehen} schon bekannt")
        if self.unlesbar:
            teile.append(f"{self.unlesbar} nicht lesbar")
        return ", ".join(teile) + "."


class OrdnerLesen(QThread):
    """Einen Ordner durchsehen und die Funde in die Kartei schreiben."""

    #: Wie viele angesehen, wie viele neu, welche Datei gerade.
    fortschritt = Signal(int, int, str)
    #: Der Durchlauf ist fertig oder abgebrochen.
    fertig = Signal(object)
    #: Etwas ging schief, das den ganzen Lauf betrifft.
    gescheitert = Signal(str)

    #: Nicht nach jeder Datei melden – bei zehntausend Bildern wären das
    #: zehntausend Zeichenvorgänge, und das bremst mehr als der Durchlauf.
    MELDEN_ALLE = 25

    def __init__(
        self,
        ordner: Path,
        kartei_datei: Path,
        mit_unterordnern: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.ordner = ordner
        self.kartei_datei = kartei_datei
        self.mit_unterordnern = mit_unterordnern
        self._abbrechen = False

    def abbrechen(self) -> None:
        """Beim nächsten Bild anhalten.

        Kein `terminate()`: Das reißt den Faden mitten im Schreiben
        heraus und kann die Kartei beschädigen.
        """
        self._abbrechen = True

    def run(self) -> None:  # noqa: D102 – Qt gibt den Namen vor
        bilanz = Bilanz()
        try:
            # Eigene Verbindung für diesen Faden, siehe Modulkopf.
            with Kartei.oeffnen(self.kartei_datei) as kartei:
                kartei.ordner_merken(self.ordner, self.mit_unterordnern)
                for befund, fehler in erkennung.durchsuchen(
                    self.ordner, self.mit_unterordnern
                ):
                    if self._abbrechen:
                        bilanz.abgebrochen = True
                        break
                    if fehler is not None:
                        bilanz.unlesbar += 1
                        continue
                    bilanz.gefunden += 1
                    _, neu = kartei.fundort_merken(befund)
                    if neu:
                        bilanz.neu += 1
                    else:
                        bilanz.wiedergesehen += 1
                    if bilanz.gefunden % self.MELDEN_ALLE == 0:
                        self.fortschritt.emit(
                            bilanz.gefunden, bilanz.neu, befund.pfad.name
                        )
        except Exception as fehler:  # noqa: BLE001
            # Bewusst breit: Was hier hochkommt, beendet den Lauf, und der
            # Anwender soll den Grund sehen statt ein Fenster, in dem
            # nichts mehr passiert. Weitergereicht wird der Text, nicht
            # ein leeres Ergebnis.
            self.gescheitert.emit(str(fehler))
            return
        self.fertig.emit(bilanz)
