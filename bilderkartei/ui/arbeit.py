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

from dataclasses import dataclass, field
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


class Verschlagworten(QThread):
    """Offene Bilder von der Bilderkennung beschreiben lassen.

    Jedes Bild wird einzeln abgeschlossen: Vorschau erzeugen, fragen,
    Ergebnis schreiben. Bricht der Lauf nach der Hälfte ab – durch den
    Anwender, durch einen Netzfehler oder durch einen Stromausfall –,
    ist die erste Hälfte fertig und bezahlt. Alles am Ende auf einmal zu
    schreiben hieße, bei einem Abbruch alles Bezahlte zu verlieren.
    """

    fortschritt = Signal(int, int, str)     # erledigt, gesamt, Dateiname
    fertig = Signal(object)
    gescheitert = Signal(str)

    def __init__(self, kartei_datei, werk, grenze=None, parent=None) -> None:
        super().__init__(parent)
        self.kartei_datei = kartei_datei
        self.werk = werk
        self.grenze = grenze
        self._abbrechen = False

    def abbrechen(self) -> None:
        self._abbrechen = True

    def run(self) -> None:  # noqa: D102
        from .. import vorschau as vorschau_modul
        from ..verschlagwortung import VerschlagwortungFehlgeschlagen

        bilanz = Verschlagwortungsbilanz()
        try:
            with Kartei.oeffnen(self.kartei_datei) as kartei:
                offene = kartei.offene_bilder(self.grenze)
                bilanz.gesamt = len(offene)
                for zeile in offene:
                    if self._abbrechen:
                        bilanz.abgebrochen = True
                        break
                    pfad = Path(zeile["pfad"])
                    try:
                        bild = vorschau_modul.erzeugen(pfad, bool(zeile["ist_roh"]))
                        ergebnis = self.werk.einzeln(bild)
                    except (vorschau_modul.KeineVorschau, VerschlagwortungFehlgeschlagen) as fehler:
                        # Ein einzelnes Bild darf den Lauf nicht beenden.
                        # Es bleibt offen und kommt beim nächsten Mal dran.
                        bilanz.uebersprungen += 1
                        bilanz.gruende.append(f"{pfad.name}: {fehler}")
                        continue
                    kartei.verschlagwortung_schreiben(
                        zeile["id"],
                        kategorie=ergebnis.kategorie,
                        tags=ergebnis.tags,
                        beschreibung_de=ergebnis.beschreibung_de,
                        beschreibung_en=ergebnis.beschreibung_en,
                        enthaelt_personen=ergebnis.enthaelt_personen,
                        text_im_bild=ergebnis.text_im_bild,
                        modell=ergebnis.modell,
                    )
                    bilanz.fertig += 1
                    self.fortschritt.emit(bilanz.fertig, bilanz.gesamt, pfad.name)
        except Exception as fehler:  # noqa: BLE001
            self.gescheitert.emit(str(fehler))
            return
        bilanz.kosten = self.werk.kosten_bisher()
        self.fertig.emit(bilanz)


@dataclass
class Verschlagwortungsbilanz:
    """Was ein Verschlagwortungslauf ergeben hat."""

    gesamt: int = 0
    fertig: int = 0
    uebersprungen: int = 0
    abgebrochen: bool = False
    kosten: float = 0.0
    gruende: list = field(default_factory=list)
    #: Nur beim Stapelweg belegt.
    kennung: str = ""
    laeuft_noch: bool = False
    stand_text: str = ""

    def als_satz(self) -> str:
        if self.laeuft_noch:
            return self.stand_text
        if self.gesamt == 0:
            return "Es war nichts zu verschlagworten."
        anfang = "Abgebrochen. " if self.abgebrochen else ""
        teile = [f"{self.fertig} von {self.gesamt} Bildern verschlagwortet"]
        if self.uebersprungen:
            teile.append(f"{self.uebersprungen} übersprungen")
        if self.kosten:
            teile.append(f"Kosten etwa {self.kosten * 100:.0f} Cent")
        return anfang + ", ".join(teile) + "."


class StapelEinreichen(QThread):
    """Offene Bilder als Stapel aufgeben – halber Preis, dauert länger."""

    fortschritt = Signal(int, int, str)
    fertig = Signal(object)
    gescheitert = Signal(str)

    def __init__(self, kartei_datei, werk, grenze, parent=None) -> None:
        super().__init__(parent)
        self.kartei_datei = kartei_datei
        self.werk = werk
        self.grenze = grenze
        self._abbrechen = False

    def abbrechen(self) -> None:
        self._abbrechen = True

    def run(self) -> None:  # noqa: D102
        from .. import verschlagwortung as vw
        from .. import vorschau as vorschau_modul

        bilanz = Verschlagwortungsbilanz()
        try:
            with Kartei.oeffnen(self.kartei_datei) as kartei:
                offene = kartei.offene_bilder(self.grenze)
                bilanz.gesamt = len(offene)
                anfragen, ids = [], []
                for nummer, zeile in enumerate(offene, 1):
                    if self._abbrechen:
                        bilanz.abgebrochen = True
                        break
                    pfad = Path(zeile["pfad"])
                    try:
                        bild = vorschau_modul.erzeugen(pfad, bool(zeile["ist_roh"]))
                    except (vorschau_modul.KeineVorschau, OSError) as fehler:
                        bilanz.uebersprungen += 1
                        bilanz.gruende.append(f"{pfad.name}: {fehler}")
                        continue
                    anfragen.append(vw.stapel_anfrage(zeile["id"], bild, self.werk.modell))
                    ids.append(zeile["id"])
                    self.fortschritt.emit(nummer, bilanz.gesamt, pfad.name)

                if not anfragen:
                    self.fertig.emit(bilanz)
                    return

                # Erst aufgeben, dann vermerken: Wäre es umgekehrt und das
                # Aufgeben scheiterte, stünde ein Stapel in der Kartei, den
                # es nicht gibt – und seine Bilder gälten für immer als
                # »in Arbeit«.
                kennung = self.werk.einreichen(anfragen)
                kartei.stapel_merken(kennung, ids, self.werk.modell)
                bilanz.fertig = len(ids)
                bilanz.kennung = kennung
        except Exception as fehler:  # noqa: BLE001
            self.gescheitert.emit(str(fehler))
            return
        self.fertig.emit(bilanz)


class StapelAbholen(QThread):
    """Nach einem Stapel sehen und seine Ergebnisse eintragen."""

    fortschritt = Signal(int, int, str)
    fertig = Signal(object)
    gescheitert = Signal(str)

    def __init__(self, kartei_datei, werk, kennung, parent=None) -> None:
        super().__init__(parent)
        self.kartei_datei = kartei_datei
        self.werk = werk
        self.kennung = kennung
        self._abbrechen = False

    def abbrechen(self) -> None:
        self._abbrechen = True

    def run(self) -> None:  # noqa: D102
        from ..verschlagwortung import Ergebnis

        bilanz = Verschlagwortungsbilanz()
        bilanz.kennung = self.kennung
        try:
            stand = self.werk.stand(self.kennung)
            bilanz.gesamt = stand.gesamt
            if not stand.abgeschlossen:
                bilanz.laeuft_noch = True
                bilanz.stand_text = stand.als_satz()
                self.fertig.emit(bilanz)
                return

            with Kartei.oeffnen(self.kartei_datei) as kartei:
                for bild_id, befund in self.werk.abholen(self.kennung):
                    if self._abbrechen:
                        bilanz.abgebrochen = True
                        break
                    if not isinstance(befund, Ergebnis):
                        bilanz.uebersprungen += 1
                        bilanz.gruende.append(f"Bild {bild_id}: {befund}")
                        continue
                    kartei.verschlagwortung_schreiben(
                        bild_id,
                        kategorie=befund.kategorie,
                        tags=befund.tags,
                        beschreibung_de=befund.beschreibung_de,
                        beschreibung_en=befund.beschreibung_en,
                        enthaelt_personen=befund.enthaelt_personen,
                        text_im_bild=befund.text_im_bild,
                        modell=befund.modell,
                    )
                    bilanz.fertig += 1
                    bilanz.kosten += befund.kosten(stapel=True)
                    self.fortschritt.emit(bilanz.fertig, bilanz.gesamt, "")
                # Abgeschlossen wird erst, wenn alles eingetragen ist.
                # Andersherum gälte ein abgebrochenes Abholen als erledigt
                # und die übrigen Ergebnisse wären bezahlt und verloren.
                if not bilanz.abgebrochen:
                    kartei.stapel_abschliessen(self.kennung)
        except Exception as fehler:  # noqa: BLE001
            self.gescheitert.emit(str(fehler))
            return
        self.fertig.emit(bilanz)
