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
from .. import zwillinge
from ..sprache import _


def _dateiname(kartei: Kartei, bild_id: int) -> str:
    """Wie die Datei heißt, zu der diese Bildnummer gehört.

    Für Meldungen an den Anwender. Findet sich nichts, bleibt die
    Nummer – eine Meldung ohne Bezug wäre schlimmer als eine mit einem
    unhandlichen.
    """
    zeile = kartei.verbindung.execute(
        "SELECT MIN(pfad) AS pfad FROM fundort WHERE bild_id = ?", (bild_id,)
    ).fetchone()
    if zeile is None or not zeile["pfad"]:
        return _("Bild {nummer}").format(nummer=bild_id)
    return Path(zeile["pfad"]).name


@dataclass
class Bilanz:
    """Was ein Durchlauf ergeben hat."""

    gefunden: int = 0
    neu: int = 0
    wiedergesehen: int = 0
    unlesbar: int = 0
    zusammengefuehrt: int = 0
    abgebrochen: bool = False

    def als_satz(self) -> str:
        """Ein Satz für die Statuszeile – in Worten, nicht in Feldnamen.

        Was übergangen wurde, wird genannt. Eine stille Auslassung wäre
        schlimmer als keine: Wer nicht erfährt, dass drei Dateien
        unlesbar waren, sucht sie später vergeblich in der Kartei.
        """
        if self.abgebrochen:
            anfang = _("Abgebrochen. {zahl} Bilder angesehen").format(
                zahl=self.gefunden
            )
        elif self.gefunden == 0:
            return _("In diesem Ordner wurden keine Bilder gefunden.")
        else:
            anfang = _("{zahl} Bilder angesehen").format(zahl=self.gefunden)

        teile = [anfang]
        if self.neu:
            teile.append(_("{zahl} neu aufgenommen").format(zahl=self.neu))
        if self.wiedergesehen:
            teile.append(
                _("{zahl} schon bekannt").format(zahl=self.wiedergesehen)
            )
        if self.unlesbar:
            teile.append(_("{zahl} nicht lesbar").format(zahl=self.unlesbar))
        if self.zusammengefuehrt:
            teile.append(
                _("{zahl} mit ihrer Rohdatei zusammengeführt").format(
                    zahl=self.zusammengefuehrt
                )
            )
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
        frische: set[int] = set()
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
                    _kennung, neu = kartei.fundort_merken(befund)
                    if neu:
                        bilanz.neu += 1
                    else:
                        bilanz.wiedergesehen += 1
                    if neu:
                        frische.add(_kennung)
                    if bilanz.gefunden % self.MELDEN_ALLE == 0:
                        self.fortschritt.emit(
                            bilanz.gefunden, bilanz.neu, befund.pfad.name
                        )

                # Rohdatei und JPEG desselben Fotos zusammenlegen –
                # gleich hier und nicht als eigener Handgriff.
                #
                # Ein Werkzeug, das man von Hand starten muss, wird
                # vergessen; bis dahin steht jedes Motiv zweimal in der
                # Trefferliste und würde zweimal verschlagwortet und
                # bezahlt. Stephans Vorgabe vom 01.12.2026: »Wenn neue
                # Ordner hinzu kommen, muss das automatisch erfolgen!«
                #
                # Nur für das, was dieser Durchlauf gefunden hat. Die
                # Partner dürfen von überall kommen: Ein neues JPEG
                # kann zu einer Rohdatei gehören, die längst in der
                # Kartei steht.
                if frische and not bilanz.abgebrochen:
                    bilanz.zusammengefuehrt = zwillinge.zusammenfuehren(
                        kartei, frische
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
                        bilanz.gruende.append((pfad.name, str(fehler)))
                        continue
                    # Farbig oder schwarzweiß steht schon in der
                    # Vorschau - gemessen statt das Modell gefragt.
                    kartei.farb_tag_setzen(zeile["id"], bild.ist_unbunt)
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
    #: Je Eintrag ein Paar aus Dateiname und Grund – **nicht** ein
    #: fertiger Satz. Nur getrennt lässt sich feststellen, dass vier
    #: Bilder denselben Grund haben, und dann genügt es, ihn einmal zu
    #: nennen statt viermal untereinander.
    gruende: list[tuple[str, str]] = field(default_factory=list)
    #: Nur beim Stapelweg belegt.
    kennung: str = ""
    stapel: list = field(default_factory=list)
    laeuft_noch: bool = False
    stand_text: str = ""

    def als_satz(self) -> str:
        if self.laeuft_noch:
            return self.stand_text
        if self.gesamt == 0:
            return _("Es war nichts zu verschlagworten.")
        anfang = _("Abgebrochen.") + " " if self.abgebrochen else ""
        teile = [
            _("{fertig} von {gesamt} Bildern verschlagwortet").format(
                fertig=self.fertig, gesamt=self.gesamt
            )
        ]
        if self.uebersprungen:
            teile.append(
                _("{zahl} übersprungen").format(zahl=self.uebersprungen)
            )
        if self.kosten:
            teile.append(
                _("Kosten etwa {betrag} Cent").format(
                    betrag=f"{self.kosten * 100:.0f}"
                )
            )
        return anfang + ", ".join(teile) + "."


class StapelEinreichen(QThread):
    """Offene Bilder als Stapel aufgeben – halber Preis, dauert länger.

    **Mehr als ein Stapel, wenn nötig.** Ein Stapel fasst
    `STAPEL_GROESSE` Bilder; bei einem größeren Archiv werden so viele
    aufgegeben, wie gebraucht werden. Jeder wird einzeln vermerkt, sobald
    er angenommen ist – bricht es beim dritten ab, sind die ersten beiden
    unterwegs und ihre Bilder gesperrt.

    Die Vorschauen entstehen blockweise und nicht für alle auf einmal:
    Tausend Bilder liegen als Base64 bei rund 110 MB im Speicher, und
    zehntausend wären das Zehnfache.
    """

    fortschritt = Signal(int, int, str)
    fertig = Signal(object)
    gescheitert = Signal(str)

    def __init__(self, kartei_datei, werk, grenze=None, parent=None) -> None:
        super().__init__(parent)
        self.kartei_datei = kartei_datei
        self.werk = werk
        #: Höchstzahl insgesamt; None heißt »alles, was offen ist«.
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
                if not offene:
                    self.fertig.emit(bilanz)
                    return

                erledigt = 0
                for anfang in range(0, len(offene), vw.STAPEL_GROESSE):
                    if self._abbrechen:
                        bilanz.abgebrochen = True
                        break
                    block = offene[anfang : anfang + vw.STAPEL_GROESSE]
                    anfragen, ids = [], []
                    for zeile in block:
                        if self._abbrechen:
                            bilanz.abgebrochen = True
                            break
                        pfad = Path(zeile["pfad"])
                        erledigt += 1
                        try:
                            bild = vorschau_modul.erzeugen(
                                pfad, bool(zeile["ist_roh"])
                            )
                        except (vorschau_modul.KeineVorschau, OSError) as fehler:
                            bilanz.uebersprungen += 1
                            bilanz.gruende.append((pfad.name, str(fehler)))
                            continue
                        # Beim Einreichen setzen, nicht beim Abholen:
                        # Dann liegt die Vorschau vor. Einen Tag
                        # später ist sie weg, und das Bild müsste
                        # eigens noch einmal geöffnet werden.
                        kartei.farb_tag_setzen(zeile["id"], bild.ist_unbunt)
                        anfragen.append(
                            vw.stapel_anfrage(zeile["id"], bild, self.werk.modell)
                        )
                        ids.append(zeile["id"])
                        self.fortschritt.emit(erledigt, bilanz.gesamt, pfad.name)

                    if not anfragen:
                        continue

                    # Erst aufgeben, dann vermerken: Wäre es umgekehrt und
                    # das Aufgeben scheiterte, stünde ein Stapel in der
                    # Kartei, den es nicht gibt – und seine Bilder gälten
                    # für immer als »in Arbeit«.
                    kennung = self.werk.einreichen(anfragen)
                    kartei.stapel_merken(kennung, ids, self.werk.modell)
                    bilanz.fertig += len(ids)
                    bilanz.stapel.append(kennung)
                    bilanz.kennung = kennung
        except Exception as fehler:  # noqa: BLE001
            # Was bis hierher aufgegeben wurde, ist aufgegeben und
            # vermerkt. Der Fehler betrifft den Rest.
            self.gescheitert.emit(str(fehler))
            return
        self.fertig.emit(bilanz)


class StapelAbholen(QThread):
    """Nach einem Stapel sehen und seine Ergebnisse eintragen."""

    fortschritt = Signal(int, int, str)
    fertig = Signal(object)
    gescheitert = Signal(str)

    def __init__(self, kartei_datei, werk, kennungen, parent=None) -> None:
        super().__init__(parent)
        self.kartei_datei = kartei_datei
        self.werk = werk
        #: Eine einzelne Kennung oder mehrere – bei einem großen Archiv
        #: sind mehrere Stapel gleichzeitig unterwegs.
        self.kennungen = [kennungen] if isinstance(kennungen, str) else list(kennungen)
        self._abbrechen = False

    def abbrechen(self) -> None:
        self._abbrechen = True

    def run(self) -> None:  # noqa: D102
        from ..verschlagwortung import Ergebnis

        bilanz = Verschlagwortungsbilanz()
        noch_unterwegs = []
        try:
            with Kartei.oeffnen(self.kartei_datei) as kartei:
                for kennung in self.kennungen:
                    if self._abbrechen:
                        bilanz.abgebrochen = True
                        break
                    stand = self.werk.stand(kennung)
                    bilanz.gesamt += stand.gesamt
                    if not stand.abgeschlossen:
                        # Noch nicht fertig – stehen lassen und beim
                        # nächsten Nachsehen erneut fragen.
                        noch_unterwegs.append(stand)
                        continue

                    bilanz.kennung = kennung
                    bilanz.stapel.append(kennung)
                    abgebrochen = False
                    for bild_id, befund in self.werk.abholen(kennung):
                        if self._abbrechen:
                            bilanz.abgebrochen = abgebrochen = True
                            break
                        if not isinstance(befund, Ergebnis):
                            bilanz.uebersprungen += 1
                            # Der Dateiname und nicht die Bildnummer:
                            # »Bild 8328« ist eine Zeilennummer aus der
                            # Datenbank. Der Anwender kann damit nichts
                            # anfangen – er kennt seine Dateien.
                            bilanz.gruende.append(
                                (_dateiname(kartei, bild_id), str(befund))
                            )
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
                    # Andersherum gälte ein abgebrochenes Abholen als
                    # erledigt und die übrigen Ergebnisse wären bezahlt
                    # und verloren.
                    if not abgebrochen:
                        kartei.stapel_abschliessen(kennung)

            if noch_unterwegs and not bilanz.fertig:
                bilanz.laeuft_noch = True
                if len(noch_unterwegs) == 1:
                    bilanz.stand_text = noch_unterwegs[0].als_satz()
                else:
                    laufen = sum(s.verarbeitet for s in noch_unterwegs)
                    bilanz.stand_text = (
                        _("{stapel} Stapel sind noch unterwegs, zusammen "
                          "{bilder} Bilder.").format(
                            stapel=len(noch_unterwegs), bilder=laufen
                        )
                    )
        except Exception as fehler:  # noqa: BLE001
            self.gescheitert.emit(str(fehler))
            return
        self.fertig.emit(bilanz)
