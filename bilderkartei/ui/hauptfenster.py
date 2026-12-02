"""Das Fenster – alles an einer Stelle.

Gebaut für jemanden, der fotografiert und nicht programmiert. Daraus
folgen ein paar Dinge, die hier bewusst anders sind als in einem
Entwicklerwerkzeug:

**Keine Fachbegriffe.** Es heißt »Ordner hinzufügen«, nicht »Quelle
einbinden«; »Bilder durchsehen«, nicht »Index aufbauen«. Niemand soll
raten müssen, was ein Knopf tut.

**Was Geld kostet, steht vorher da.** Verschlagworten kostet an der
Bilderkennung echtes Geld. Die Zahl erscheint, bevor der Knopf etwas
auslöst – nicht in einer Abrechnung hinterher.

**Ein Fenster.** Keine Reiter, keine Assistenten, keine Unterfenster für
den Alltag. Links die Schlagwörter, in der Mitte die Bilder, rechts das
ausgewählte Bild.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QSize, QTimer, Slot
from PySide6.QtGui import QAction, QImage, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QInputDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStatusBar,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import PROGRAMM, bildbearbeitung, erkennung, pfade, werkzeuge
from .. import sprache
from ..datenbank import Kartei
from ..sprache import _
from . import vorschaubilder
from .arbeit import (
    Bilanz,
    OrdnerLesen,
    StapelAbholen,
    StapelEinreichen,
    Verschlagworten,
    Verschlagwortungsbilanz,
)
from .bausteine import (
    ENG,
    NORMAL,
    WEIT,
    Eingabefeld,
    Fliesstext,
    Ueberschrift,
    ist_dunkel,
    stilvorlage,
    zeichen_breit,
    zeilen_hoch,
)

#: Rolle, unter der die Bildkennung am Listeneintrag hängt.
BILD_ID = Qt.UserRole + 1
PFAD = Qt.UserRole + 2
IST_ROH = Qt.UserRole + 3

#: So viele Treffer werden angezeigt. Darüber hinaus zu zeichnen bringt
#: niemandem etwas – wer mehr als fünfhundert Bilder auf einmal sieht,
#: sucht nicht, sondern blättert.
TREFFER_GRENZE = 500

#: So viele Dateinamen werden im Klartext aufgezählt, der Rest gezählt.
NAMEN_GRENZE = 10


def _gruende_auflisten(gruende: list[tuple[str, str]]) -> str:
    """Welche Bilder übersprungen wurden und warum.

    **Gleiche Gründe werden einmal genannt.** Der erste Entwurf hängte
    an jeden Dateinamen den vollen Satz, und bei vier Bildern mit
    derselben Ursache stand derselbe Dreizeiler viermal untereinander –
    eine Wand, die niemand liest. Meist ist die Ursache ohnehin dieselbe.
    """
    if not gruende:
        return ""
    nach_grund: dict[str, list[str]] = {}
    for name, grund in gruende:
        nach_grund.setdefault(grund, []).append(name)

    absätze = []
    for grund, namen in nach_grund.items():
        gezeigt = ", ".join(namen[:NAMEN_GRENZE])
        if len(namen) > NAMEN_GRENZE:
            gezeigt += " " + _("und {zahl} weitere").format(
                zahl=len(namen) - NAMEN_GRENZE
            )
        absätze.append(f"{gezeigt}\n{grund}")
    return "\n\n".join(absätze)


class Hauptfenster(QMainWindow):
    """Das einzige Fenster des Programms."""

    def __init__(self, kartei_datei: Path | None = None) -> None:
        super().__init__()
        self.kartei_datei = kartei_datei or pfade.kartei_datei()
        self.kartei = Kartei.oeffnen(self.kartei_datei)
        self.wahl = bildbearbeitung.laden()
        self.leser: OrdnerLesen | None = None
        self.beschrifter: Verschlagworten | None = None
        self.speicher = vorschaubilder.Speicher()
        self.lupe = None
        from .. import dienst as _dienst
        self.dienstwahl = _dienst.laden()
        self._gewaehlter_ordner = ""
        # Beide von Anfang an da: »_suchen« fragt sie ab, und das
        # geschieht auch beim ersten Tippen, bevor je ein Schlagwort
        # angeklickt wurde.
        self._gewaehlte_tags: list[str] = []

        self.setWindowTitle(PROGRAMM)
        self._bauen()
        self._stil_setzen()
        self._groesse_setzen()

        self.werkstatt = vorschaubilder.Werkstatt(self)
        self.werkstatt.fertig.connect(self._vorschaubild_eingetroffen)
        self.werkstatt.start()

        # Erst zeichnen, dann arbeiten: Ein Aufruf vor der Ereignisschleife
        # zeigt ein leeres Fenster, solange die Abfrage läuft.
        QTimer.singleShot(0, self._erststart)

    # -- Aufbau ------------------------------------------------------------

    def _bauen(self) -> None:
        self._werkzeugleiste_bauen()

        teiler = QSplitter(Qt.Horizontal)
        teiler.addWidget(self._schlagwortspalte())
        teiler.addWidget(self._bilderspalte())
        teiler.addWidget(self._einzelspalte())
        teiler.setStretchFactor(0, 0)
        teiler.setStretchFactor(1, 1)
        teiler.setStretchFactor(2, 0)
        teiler.setChildrenCollapsible(False)
        self.teiler = teiler
        self.setCentralWidget(teiler)

        self.setStatusBar(QStatusBar())
        self.fortschritt = QProgressBar()
        self.fortschritt.setRange(0, 0)  # unbestimmt: wir kennen die Zahl nicht
        self.fortschritt.setMaximumWidth(zeichen_breit(self, 20))
        self.fortschritt.hide()
        self.statusBar().addPermanentWidget(self.fortschritt)

    def _werkzeugleiste_bauen(self) -> None:
        leiste = QToolBar("Hauptleiste")
        leiste.setMovable(False)
        self.addToolBar(leiste)

        self.tat_ordner = QAction(_("Ordner hinzufügen …"), self)
        self.tat_ordner.setToolTip(
            _("Einen Ordner mit Fotos aufnehmen. Die Bilder bleiben, wo sie sind.")
        )
        self.tat_ordner.triggered.connect(self._ordner_waehlen)
        leiste.addAction(self.tat_ordner)

        self.tat_erneut = QAction(_("Erneut durchsehen"), self)
        self.tat_erneut.setToolTip(_("Bekannte Ordner nach neuen Bildern absuchen"))
        self.tat_erneut.triggered.connect(self._alle_ordner_lesen)
        leiste.addAction(self.tat_erneut)

        self.tat_beschriften = QAction(_("Verschlagworten …"), self)
        self.tat_beschriften.setToolTip(
            _("Noch nicht beschriebene Bilder von der Bilderkennung "
              "ansehen lassen. Was das kostet, wird vorher angezeigt.")
        )
        self.tat_beschriften.triggered.connect(self._verschlagworten)
        leiste.addAction(self.tat_beschriften)

        self.tat_stapel = QAction(_("Nach dem Stapel sehen"), self)
        self.tat_stapel.triggered.connect(self._nach_stapel_sehen)
        self.tat_stapel.setVisible(False)
        leiste.addAction(self.tat_stapel)

        self.tat_abbrechen = QAction(_("Anhalten"), self)
        self.tat_abbrechen.triggered.connect(self._abbrechen)
        self.tat_abbrechen.setVisible(False)
        leiste.addAction(self.tat_abbrechen)

        self.tat_aufraeumen = QAction(_("Schlagwörter aufräumen …"), self)
        self.tat_aufraeumen.setToolTip(
            _("Begriffe finden, die dasselbe meinen – »berg« und "
              "»gebirge«. Kostet fast nichts, weil keine Bilder "
              "geschickt werden.")
        )
        self.tat_aufraeumen.triggered.connect(self._aufraeumen)
        leiste.addAction(self.tat_aufraeumen)

        leiste.addSeparator()

        # Drei Einstellungen unter einem Knopf – Stephans Vorschlag vom
        # 02.12.2026.
        #
        # Sie gehören zusammen, weil man sie **einmal** trifft und dann
        # nie wieder: Schlüssel, Bildbearbeitung, Sprache. Daneben steht
        # das, was man täglich tut. Acht gleichrangige Einträge
        # nebeneinander ließen beides gleich wichtig aussehen, und bei
        # großer Schrift schob die Leiste vier davon in ein
        # Überlaufmenü – ausgerechnet die vier am Ende, darunter die
        # Hilfe.
        self.tat_schluessel = QAction(_("Zugangsschlüssel …"), self)
        self.tat_schluessel.triggered.connect(self._schluessel_eingeben)
        self.tat_programm = QAction(_("Bildbearbeitung wählen …"), self)
        self.tat_programm.triggered.connect(self._programm_waehlen)
        self.tat_sprache = QAction(_("Sprache …"), self)
        self.tat_sprache.setToolTip(_("Zwischen Deutsch und Englisch umschalten"))
        self.tat_sprache.triggered.connect(self._sprache_waehlen)

        self.einstellungen = QMenu(_("Einstellungen"), self)
        for tat in (self.tat_schluessel, self.tat_programm, self.tat_sprache):
            self.einstellungen.addAction(tat)

        self.knopf_einstellungen = QToolButton(self)
        self.knopf_einstellungen.setText(_("Einstellungen"))
        self.knopf_einstellungen.setToolTip(
            _("Zugangsschlüssel, Bildbearbeitung und Sprache")
        )
        self.knopf_einstellungen.setMenu(self.einstellungen)
        # InstantPopup und nicht MenuButtonPopup: Ein Knopf, der je nach
        # getroffener Hälfte etwas anderes tut, ist bei dreien, von denen
        # keiner der Hauptfall ist, nur eine Falle.
        self.knopf_einstellungen.setPopupMode(QToolButton.InstantPopup)

        self.tat_hilfe = QAction(_("Hilfe"), self)
        self.tat_hilfe.setShortcut(QKeySequence.HelpContents)
        self.tat_hilfe.setToolTip(
            _("Erklärt, was Geld kostet und was nicht – und wie gesucht "
              "wird. Geht auch mit F1.")
        )
        self.tat_hilfe.triggered.connect(self._hilfe_zeigen)
        # Die Hilfe bleibt draußen. Wer sie braucht, kommt nicht auf die
        # Idee, sie unter »Einstellungen« zu suchen.
        leiste.addWidget(self.knopf_einstellungen)

        # Ein Dehnfeld schiebt die Hilfe an den rechten Rand – Stephans
        # Vorgabe vom 02.12.2026: »Der Reiter Hilfe gehört immer ganz
        # nach rechts in der Zeile mit Reitern.« Das ist die Stelle, an
        # der jedes andere Programm sie auch hat, und eine Hilfe, die
        # man suchen muss, ist eine halbe.
        #
        # Der Platz ist nicht umsonst: Wird es eng, schrumpft das
        # Dehnfeld auf null, und das Letzte landet hinter einem »»« –
        # das wäre dann die Hilfe. Deshalb hängt sie zusätzlich auf F1,
        # und das steht so auch in der Hilfe selbst.
        dehnung = QWidget(self)
        dehnung.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        leiste.addWidget(dehnung)
        leiste.addAction(self.tat_hilfe)

    @Slot()
    def _suchart_gewechselt(self) -> None:
        """Beim Umschalten gleich neu suchen.

        Sonst steht ein Ergebnis da, das zur Einstellung daneben nicht
        mehr passt – und niemand ahnt, dass er noch einmal auf
        »Suchen« drücken muss.
        """
        if self.suchfeld.text().strip():
            self._suchen()

    @Slot()
    def _hilfe_zeigen(self) -> None:
        """Das Hilfefenster öffnen – oder nach vorn holen.

        Ein zweiter Klick soll kein zweites Fenster aufmachen. Das
        vorhandene wird hervorgeholt; wer die Hilfe geschlossen hat,
        bekommt ein frisches.
        """
        from .hilfe import HilfeFenster

        vorhanden = getattr(self, "_hilfe", None)
        if vorhanden is None or not vorhanden.isVisible():
            self._hilfe = HilfeFenster(self)
        self._hilfe.show()
        self._hilfe.raise_()
        self._hilfe.activateWindow()

    @Slot()
    def _sprache_waehlen(self) -> None:
        """Die Sprache umstellen – und sagen, dass es einen Neustart braucht.

        Qt könnte die Beschriftungen zur Laufzeit austauschen, aber
        nur über ein `retranslateUi` in jedem Fenster, das jede
        gesetzte Beschriftung noch einmal setzt. Das wäre eine zweite
        Liste aller Texte neben der ersten, und zwei Listen laufen
        auseinander. Ein Neustart ist ehrlicher als eine Oberfläche,
        in der die Hälfte umgeschaltet hat.
        """
        aktuell = sprache.aktuelle()
        namen = list(sprache.SPRACHEN.values())
        kuerzel = list(sprache.SPRACHEN)
        gewaehlt, ok = QInputDialog.getItem(
            self,
            _("Sprache"),
            _("In welcher Sprache soll BILDERKartei sprechen?"),
            namen,
            kuerzel.index(aktuell),
            False,
        )
        if not ok:
            return
        neu = kuerzel[namen.index(gewaehlt)]
        if neu == aktuell:
            return
        sprache.speichern(neu)
        sprache.setzen(neu)
        QMessageBox.information(
            self,
            _("Sprache"),
            _("Die Sprache gilt ab dem nächsten Start von BILDERKartei."),
        )

    def _schlagwortspalte(self) -> QWidget:
        rahmen = QFrame()
        rahmen.setObjectName("Bereich")
        lage = QVBoxLayout(rahmen)
        lage.setContentsMargins(*[zeichen_breit(self, ENG)] * 4)

        # Die Ordner zuerst: Wer das Fenster aufmacht, will zuerst wissen,
        # was überhaupt drin ist - und wie viele Bilder wo liegen.
        lage.addWidget(Ueberschrift(_("Ordner")))
        self.ordnerliste = QListWidget()
        self.ordnerliste.setAlternatingRowColors(True)
        self.ordnerliste.itemClicked.connect(self._ordner_angeklickt)
        # Höhe aus der Schrift, nicht geraten: Platz für vier Zeilen plus
        # Rand, damit die Schlagwörter darunter nicht erdrückt werden.
        self.ordnerliste.setMaximumHeight(zeilen_hoch(self, 9))
        lage.addWidget(self.ordnerliste)

        lage.addWidget(Ueberschrift(_("Schlagwörter")))

        # Ein Feld, um die Liste einzuengen – nicht um zu suchen.
        #
        # Bei 1477 Schlagwörtern ist Scrollen keine Bedienung mehr.
        # Stephans Vorgabe vom 01.12.2026: tippen, auswählen, und das
        # Wort landet oben in der Suche; dann das nächste, »so werden
        # es dann Step by Step immer weniger Bilder«.
        self.schlagwortfilter = Eingabefeld()
        self.schlagwortfilter.setPlaceholderText(_("Liste einengen …"))
        self.schlagwortfilter.setToolTip(
            _("Zeigt nur Schlagwörter, die das Eingetippte enthalten. "
              "Sucht noch nichts – dafür das Schlagwort anklicken.")
        )
        self.schlagwortfilter.textChanged.connect(self._schlagwortfilter_anwenden)
        lage.addWidget(self.schlagwortfilter)

        self.schlagwortliste = QListWidget()
        self.schlagwortliste.setAlternatingRowColors(True)
        # MultiSelection und nicht ExtendedSelection: Ein Klick schaltet
        # ein Schlagwort an oder aus, ohne Strg. Das ist der Unterschied
        # zwischen »Step by Step eingrenzen« und »jedes Mal die
        # Tastatur zu Hilfe nehmen« – und beim Einengen der Liste wäre
        # Strg doppelt lästig, weil zwischen zwei Klicks getippt wird.
        self.schlagwortliste.setSelectionMode(QAbstractItemView.MultiSelection)
        self.schlagwortliste.itemSelectionChanged.connect(self._schlagwoerter_gewaehlt)
        lage.addWidget(self.schlagwortliste)

        hinweis = Fliesstext(
            _("Anklicken zum Suchen, noch einmal klicken zum Abwählen. "
              "Mehrere ergeben zusammen weniger Bilder – gezeigt wird, "
              "was alle trägt, etwa »oktober« und »2026«."),
            leise=True,
        )
        lage.addWidget(hinweis)
        rahmen.setMinimumWidth(zeichen_breit(self, 24))
        return rahmen

    def _bilderspalte(self) -> QWidget:
        behaelter = QWidget()
        lage = QVBoxLayout(behaelter)
        lage.setContentsMargins(*[zeichen_breit(self, ENG)] * 4)

        suchzeile = QHBoxLayout()
        self.suchfeld = Eingabefeld()
        self.suchfeld.setPlaceholderText(
            _("Wonach suchen Sie? Mehreres mit Komma: oktober, 2026")
        )
        self.suchfeld.returnPressed.connect(self._suchen)
        self.suchfeld.textChanged.connect(self._suche_geplant)
        suchzeile.addWidget(self.suchfeld, 1)

        # Genauer oder ähnlicher Wortlaut – Stephans Vorschlag vom
        # 30.11.2026, nachdem »esel« 56 Bilder zeigte und 44 davon
        # Kiesel waren.
        #
        # Vorher suchte das Programm immer ungefähr, mitten im Wort und
        # in den Beschreibungen mit. Für »nadelwald« bei »wald« ist das
        # richtig, für »kiesel« bei »esel« nicht, und das Programm kann
        # die beiden Fälle nicht auseinanderhalten – der Suchende
        # schon. Vorgabe ist der genaue Wortlaut: Er überrascht
        # niemanden.
        self.suchart = QComboBox()
        self.suchart.addItem(_("genauer Wortlaut"), "genau")
        self.suchart.addItem(_("ähnlicher Wortlaut"), "aehnlich")
        self.suchart.setToolTip(
            _("Genau: nur das Wort selbst. Ähnlich: auch längere Wörter, "
              "die es enthalten, und die Bildbeschreibungen.")
        )
        # Breite aus dem längsten Eintrag, nicht aus Qts Vorschlag:
        # »similar wording« fehlten bei 24 pt drei Punkte, weil das
        # Layout das Feld staucht. setSizeAdjustPolicy allein genügt
        # dagegen nicht – es wirkt auf den Wunsch, nicht auf das
        # Mindestmaß.
        self.suchart.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        breiteste = max(
            self.suchart.fontMetrics().horizontalAdvance(self.suchart.itemText(i))
            for i in range(self.suchart.count())
        )
        # Zuschlag für Pfeil und Innenrand, aus der Schrift gerechnet.
        self.suchart.setMinimumWidth(breiteste + zeichen_breit(self, 5))
        self.suchart.currentIndexChanged.connect(self._suchart_gewechselt)
        suchzeile.addWidget(self.suchart)

        knopf = QPushButton(_("Suchen"))
        knopf.setObjectName("Haupt")
        knopf.clicked.connect(self._suchen)
        suchzeile.addWidget(knopf)
        lage.addLayout(suchzeile)

        self.bilderliste = QListWidget()
        self.bilderliste.setViewMode(QListWidget.IconMode)
        self.bilderliste.setIconSize(QSize(vorschaubilder.KANTE, vorschaubilder.KANTE))
        self.bilderliste.setResizeMode(QListWidget.Adjust)
        self.bilderliste.setMovement(QListWidget.Static)
        self.bilderliste.setSpacing(zeichen_breit(self, ENG))
        self.bilderliste.setUniformItemSizes(True)
        # Eine feste Rasterzelle, in der das Bild zentriert sitzt.
        #
        # Ohne sie richtet sich jede Kachel nach ihrem Bild: Ein
        # Hochformat ragt hoch, ein Querformat bleibt flach, und die
        # Dateinamen stehen in einer Zeile auf drei verschiedenen
        # Höhen. `setUniformItemSizes` allein genügt nicht – das ist
        # für Qt ein Optimierungsversprechen, keine Vorgabe.
        #
        # Die Höhe ist gerechnet, nicht geraten: Bildkante plus zwei
        # Textzeilen plus Abstand. Zwei Zeilen, weil der Dateiname
        # umbrochen wird statt abgeschnitten zu werden – »IMG_2025…«
        # unterscheidet sonst nichts von »IMG_2025…«.
        self.bilderliste.setGridSize(
            QSize(
                vorschaubilder.KANTE + zeichen_breit(self, WEIT),
                vorschaubilder.KANTE + zeilen_hoch(self, 2)
                + zeichen_breit(self, NORMAL),
            )
        )
        self.bilderliste.setWordWrap(True)
        self.bilderliste.setSelectionMode(QAbstractItemView.SingleSelection)
        self.bilderliste.currentItemChanged.connect(self._bild_gewaehlt)
        self.bilderliste.itemActivated.connect(self._gross_ansehen)
        self.bilderliste.verticalScrollBar().valueChanged.connect(self._sichtbares_nachladen)
        lage.addWidget(self.bilderliste, 1)

        self.trefferzeile = Fliesstext("", leise=True)
        lage.addWidget(self.trefferzeile)
        return behaelter

    def _einzelspalte(self) -> QWidget:
        rahmen = QFrame()
        rahmen.setObjectName("Bereich")
        lage = QVBoxLayout(rahmen)
        lage.setContentsMargins(*[zeichen_breit(self, NORMAL)] * 4)
        lage.setSpacing(zeichen_breit(self, ENG))

        self.grossbild = QLabel()
        self.grossbild.setAlignment(Qt.AlignCenter)
        self.grossbild.setMinimumHeight(zeilen_hoch(self, 12))
        lage.addWidget(self.grossbild)

        self.dateiname = Fliesstext("")
        schrift = self.dateiname.font()
        schrift.setBold(True)
        self.dateiname.setFont(schrift)
        lage.addWidget(self.dateiname)

        self.bildangaben = Fliesstext("", leise=True)
        lage.addWidget(self.bildangaben)

        # »Schlagwörter« hieß diese Überschrift wie die der linken
        # Spalte – zwei gleich benannte Listen nebeneinander, von denen
        # die eine alle Begriffe der Kartei zeigt und die andere die
        # dieses einen Bildes. Der Zusatz trennt sie.
        #
        # »Schlagwörter dieses Bildes« stand hier zuerst und war in der
        # CI bei 9, 12, 16 und 24 pt abgeschnitten – hier nicht, weil
        # dort andere Schriften installiert sind. Die Spalte ist
        # schmal; der Zusatz muss kurz sein.
        lage.addWidget(Ueberschrift(_("Schlagwörter am Bild")))

        # Eine Liste statt eines Fließtextes, seit die Schlagwörter
        # bearbeitbar sind: Was man anklicken soll, muss aussehen wie
        # etwas, das man anklicken kann. Mehrfachauswahl, damit mehrere
        # in einem Zug wegkönnen.
        self.bildtags = QListWidget()
        self.bildtags.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.bildtags.setAlternatingRowColors(True)
        self.bildtags.itemSelectionChanged.connect(self._tagknoepfe_pruefen)
        lage.addWidget(self.bildtags, 1)

        self.tag_hinweis = Fliesstext("", leise=True)
        lage.addWidget(self.tag_hinweis)

        zeile_tag = QHBoxLayout()
        zeile_tag.setSpacing(zeichen_breit(self, ENG))
        self.tagfeld = Eingabefeld()
        # Kurz, weil die Spalte schmal ist: Bei 9 pt braucht
        # »Schlagwort eintippen …« 163 Punkte und bekommt 116 – der
        # Hinweis wäre abgeschnitten und sagte dann weniger als
        # nichts. Aufgefallen in der CI, nicht hier: Dort sind andere
        # Schriften installiert, und Textbreiten fallen anders aus.
        self.tagfeld.setPlaceholderText(_("Schlagwort …"))
        # Platz für zwanzig Zeichen – darunter wird das Eintippen
        # eines mehrteiligen Schlagworts zur Rutschpartie. Gerechnet
        # aus der Schrift, damit es auch bei großer Schrift gilt.
        self.tagfeld.setMinimumWidth(zeichen_breit(self, 20))
        self.tagfeld.setEnabled(False)
        # Eingabe abschicken geht auch mit der Eingabetaste - wer
        # mehrere Schlagwörter hintereinander eintippt, soll nicht
        # zwischendurch zur Maus greifen müssen.
        self.tagfeld.returnPressed.connect(self._tag_hinzufuegen)
        zeile_tag.addWidget(self.tagfeld, 1)
        self.knopf_tag_plus = QPushButton(_("Hinzufügen"))
        self.knopf_tag_plus.setToolTip(
            _("Das eingetippte Schlagwort an dieses Bild hängen")
        )
        self.knopf_tag_plus.clicked.connect(self._tag_hinzufuegen)
        self.knopf_tag_plus.setEnabled(False)
        zeile_tag.addWidget(self.knopf_tag_plus)
        lage.addLayout(zeile_tag)

        # »Ausgewählte entfernen« stand hier – zweideutig, weil der
        # Knopf unmittelbar über »Bild öffnen« sitzt. Stephan fragte am
        # 01.12.2026 zurück, ob damit Bilder gemeint seien. Das Wort,
        # um das es geht, muss auf dem Knopf selbst stehen; ein
        # Hilfetext, den man erst aufschlagen muss, hilft hier nicht.
        self.knopf_tag_minus = QPushButton(_("Schlagwörter entfernen"))
        self.knopf_tag_minus.setToolTip(
            _("Nimmt die oben markierten Schlagwörter von diesem Bild "
              "weg. Das Bild bleibt, und an allen anderen Bildern "
              "bleiben die Schlagwörter stehen.")
        )
        self.knopf_tag_minus.clicked.connect(self._tag_entfernen)
        self.knopf_tag_minus.setEnabled(False)
        lage.addWidget(self.knopf_tag_minus)

        # Der Knopf nennt das Programm, in dem das Bild aufgeht. »Im
        # Bildbearbeitungsprogramm öffnen« stand im ersten Entwurf da und
        # wurde zu »n Bildbearbeitungsprogramm öffne« abgeschnitten - und
        # es sagt auch weniger: Wer »In darktable öffnen« liest, weiß,
        # was gleich passiert.
        self.knopf_gross = QPushButton(_("Groß ansehen"))
        self.knopf_gross.setToolTip(_("Das Bild in einem eigenen Fenster ansehen"))
        self.knopf_gross.clicked.connect(self._gross_ansehen)
        self.knopf_gross.setEnabled(False)
        lage.addWidget(self.knopf_gross)

        self.knopf_oeffnen = QPushButton(_("Bild öffnen"))
        self.knopf_oeffnen.setObjectName("Haupt")
        self.knopf_oeffnen.clicked.connect(self._bild_oeffnen)
        self.knopf_oeffnen.setEnabled(False)
        lage.addWidget(self.knopf_oeffnen)

        self.knopf_ordner = QPushButton(_("Ordner anzeigen"))
        self.knopf_ordner.clicked.connect(self._ordner_anzeigen)
        self.knopf_ordner.setEnabled(False)
        lage.addWidget(self.knopf_ordner)

        # Die Spalte muss mindestens so breit sein wie ihr breitester
        # Knopf, sonst schneidet Qt die Beschriftung ab.
        rahmen.setMinimumWidth(
            max(
                zeichen_breit(self, 30),
                self.knopf_oeffnen.sizeHint().width() + zeichen_breit(self, WEIT * 2),
            )
        )
        return rahmen

    def _oeffnet_rohdatei(self, eintrag) -> bool:
        """Ob die Datei, die gleich geöffnet wird, eine Rohdatei ist.

        Gefragt wird die **Datei**, nicht das Bild. Seit Rohdatei und
        JPEG als ein Bild geführt werden, stimmen die beiden nicht
        mehr überein: Am Bild steht »JPEG«, weil dessen Vorschau
        schneller entsteht, und daneben liegt trotzdem eine ARW. In
        Stephans Kartei betraf das 1275 Bilder – der Knopf bot GIMP
        an und hätte eine Rohdatei dorthin geschickt.

        Was geöffnet wird, entscheidet, womit geöffnet wird.
        """
        if eintrag is None:
            return False
        pfad = eintrag.data(PFAD)
        if not pfad:
            return bool(eintrag.data(IST_ROH))
        return erkennung.ist_rohdatei(Path(pfad))

    def _oeffnen_knopf_beschriften(self) -> None:
        """Den Knopftext an das gewählte Programm anpassen."""
        eintrag = self.bilderliste.currentItem()
        programm = self.wahl.passend_fuer(self._oeffnet_rohdatei(eintrag))
        if programm is None:
            self.knopf_oeffnen.setText("Bildbearbeitung wählen …")
            self.knopf_oeffnen.setToolTip(
                _("Es ist noch kein Programm eingerichtet, mit dem Bilder geöffnet werden.")
            )
        else:
            self.knopf_oeffnen.setText(_("In {name} öffnen").format(name=programm.name))
            self.knopf_oeffnen.setToolTip(
                _("Öffnet die Originaldatei in {name}.").format(name=programm.name)
            )

    def _stil_setzen(self) -> None:
        self.setStyleSheet(stilvorlage(ist_dunkel(self)))

    def _groesse_setzen(self) -> None:
        """Die Anfangsgröße aus der Schrift rechnen, nicht raten.

        Eine feste Punktzahl sitzt bei jeder anderen Schriftgröße falsch -
        und die lässt sich auf jedem System einstellen.
        """
        self.resize(zeichen_breit(self, 150), zeilen_hoch(self, 40))
        breiten = [zeichen_breit(self, 26), zeichen_breit(self, 80), zeichen_breit(self, 36)]
        self.teiler.setSizes(breiten)

    # -- Erststart und Zustand ---------------------------------------------

    @Slot()
    def _erststart(self) -> None:
        self._zahlen_anzeigen()
        self._ordner_laden()
        self._schlagwoerter_laden()
        self._suchen()
        self._stapel_knopf_pruefen()
        if not werkzeuge.exiftool_da():
            self._exiftool_fehlt_melden()
        if not self.wahl.eingerichtet:
            vorschlag = bildbearbeitung.vorschlag()
            if vorschlag.programm is not None:
                self.wahl = vorschlag
                self.statusBar().showMessage(
                    _("Bilder werden in {name} geöffnet. Änderbar über "
                      "»Bildbearbeitung wählen«.").format(
                        name=vorschlag.programm.name
                    ),
                    8000,
                )
        self._oeffnen_knopf_beschriften()

    def _exiftool_fehlt_melden(self) -> None:
        """Sagen, was fehlt und wie es nachzurüsten ist – ohne es zu tun."""
        weg = werkzeuge.EXIFTOOL.weg_fuer_dieses_system()
        text = (
            _("Für Rohdateien Ihrer Kamera (CR3, NEF, ARW, RAF und "
              "ähnliche) wird das Programm exiftool gebraucht. Ohne es "
              "verarbeitet {programm} nur JPEG, PNG und vergleichbare "
              "Formate.").format(programm=PROGRAMM)
            + "\n\n"
        )
        if weg is not None:
            # Der Befehl steht auf einer eigenen Zeile ohne Satzzeichen
            # dahinter. Ein mitkopiertes Komma hat anderswo schon eine
            # Installation scheitern lassen.
            text += _("So rüsten Sie es nach:") + "\n\n" + weg.befehl
            if not weg.geprueft:
                text += "\n\n" + _(
                    "(Dieser Befehl wurde auf diesem System nicht erprobt.)"
                )
            # Dass ein Neustart nötig ist, gehört dazu: Ob exiftool da
            # ist, wird einmal beim Start nachgesehen und gemerkt. Ohne
            # diesen Satz installiert jemand nach, sieht denselben
            # Hinweis wieder und hält das Nachrüsten für gescheitert.
            text += "\n\n" + _(
                "Starten Sie BILDERKartei danach neu – erst dann wird "
                "erneut nachgesehen."
            )
        else:
            text += _("Bitte installieren Sie exiftool über Ihre Paketverwaltung.")
        QMessageBox.information(self, _("Ein Zusatzprogramm fehlt"), text)

    def _zahlen_anzeigen(self) -> None:
        z = self.kartei.zahlen()
        if z.bilder == 0:
            self.statusBar().showMessage(
                _("Noch keine Bilder in der Kartei. Fangen Sie mit »Ordner hinzufügen« an.")
            )
            return
        teile = [_("{zahl} Bilder").format(zahl=z.bilder)]
        if z.fundorte > z.bilder:
            teile.append(_("an {zahl} Stellen").format(zahl=z.fundorte))
        teile.append(_("{zahl} verschlagwortet").format(zahl=z.verschlagwortet))
        if z.offen:
            teile.append(_("{zahl} offen").format(zahl=z.offen))
        if z.fehlend:
            teile.append(_("{zahl} nicht auffindbar").format(zahl=z.fehlend))
        self.statusBar().showMessage(" · ".join(teile))

    def _ordner_laden(self) -> None:
        """Die aufgenommenen Ordner mit ihrer Bildzahl zeigen."""
        self.ordnerliste.clear()
        ordner = self.kartei.ordner_mit_zahlen()
        gesamt = 0
        for zeile in ordner:
            pfad = Path(zeile["pfad"])
            gesamt += zeile["dateien"]
            offen = zeile["dateien"] - zeile["beschrieben"]
            # Der Ordnername allein, nicht der ganze Pfad: Der steht im
            # Statustipp. Ein Pfad in einer schmalen Spalte wird
            # abgeschnitten und sagt dann weniger als der Name.
            # »Dateien« und nicht »Bilder«: Gezählt wird, was im
            # Ordner liegt. Rohdatei und JPEG desselben Fotos sind
            # zwei Dateien und ein Bild – die Zahl soll mit dem
            # übereinstimmen, was der Dateimanager zeigt.
            text = f'{pfad.name}  ({zeile["dateien"]} {_("Dateien")})'
            eintrag = QListWidgetItem(text)
            eintrag.setData(Qt.UserRole, zeile["pfad"])
            tipp = [str(pfad), f"{zeile['dateien']} Dateien"]
            if zeile["beschrieben"]:
                tipp.append(_("{zahl} verschlagwortet").format(zahl=zeile["beschrieben"]))
            if offen:
                tipp.append(_("{zahl} noch offen").format(zahl=offen))
            if zeile["fehlend"]:
                tipp.append(_("{zahl} nicht auffindbar").format(zahl=zeile["fehlend"]))
            eintrag.setToolTip("\n".join(tipp))
            self.ordnerliste.addItem(eintrag)

        if len(ordner) > 1:
            # Eine Zeile für alles zusammen – sonst muss jemand im Kopf
            # addieren, um die Gesamtzahl zu kennen.
            alle = QListWidgetItem(f'{_("Alle Ordner")}  ({gesamt} {_("Dateien")})')
            alle.setData(Qt.UserRole, "")
            self.ordnerliste.insertItem(0, alle)
        elif not ordner:
            leer = QListWidgetItem(_("Noch kein Ordner aufgenommen"))
            leer.setFlags(Qt.NoItemFlags)
            self.ordnerliste.addItem(leer)

    @Slot(QListWidgetItem)
    def _ordner_angeklickt(self, eintrag: QListWidgetItem) -> None:
        pfad = eintrag.data(Qt.UserRole)
        if pfad is None:
            return
        self.suchfeld.clear()
        self._gewaehlter_ordner = pfad
        self._suchen()

    def _schlagwoerter_laden(self) -> None:
        """Die Seitenleiste füllen – gruppiert und alphabetisch.

        Jahr, Monat, Aufnahmegerät und Farbe stehen oben in ihrer
        eigenen Ordnung, der Rest darunter von A bis Z. Nach
        Häufigkeit sortiert war die Liste bei dreitausend
        Schlagwörtern nicht mehr zu gebrauchen.
        """
        # Die Auswahl überlebt das Neuaufbauen: Wer ein Schlagwort
        # hinzufügt, steht sonst plötzlich wieder vor der
        # Gesamtübersicht.
        vorher = {e.data(Qt.UserRole) for e in self.schlagwortliste.selectedItems()}
        self.schlagwortliste.blockSignals(True)
        self.schlagwortliste.clear()
        for titel, zeilen in self.kartei.tags_fuer_leiste():
            if not zeilen:
                continue
            kopf = QListWidgetItem(f"— {_(titel)} —")
            # Nicht auswählbar: Eine Überschrift, die den Filter
            # auslöst und nichts findet, sieht aus wie ein Fehler.
            kopf.setFlags(Qt.NoItemFlags)
            schrift = kopf.font()
            schrift.setBold(True)
            kopf.setFont(schrift)
            self.schlagwortliste.addItem(kopf)
            for zeile in zeilen:
                eintrag = QListWidgetItem(f"{zeile['de']}  ({zeile['anzahl']})")
                eintrag.setData(Qt.UserRole, zeile["de"])
                eintrag.setToolTip(_("englisch: {wort}").format(wort=zeile["en"]))
                eintrag.setSelected(zeile["de"] in vorher)
                self.schlagwortliste.addItem(eintrag)
        self.schlagwortliste.blockSignals(False)
        # Der Filter gilt weiter: Die Liste wird nach jeder Änderung
        # neu aufgebaut, und ohne das stünden plötzlich wieder alle
        # 1477 Einträge da.
        if getattr(self, "schlagwortfilter", None) is not None:
            self._schlagwortfilter_anwenden(self.schlagwortfilter.text())

    # -- Ordner einlesen ---------------------------------------------------

    @Slot()
    def _ordner_waehlen(self) -> None:
        ordner = QFileDialog.getExistingDirectory(
            self, _("Welchen Ordner mit Fotos möchten Sie aufnehmen?"), str(Path.home())
        )
        if ordner:
            self._ordner_lesen(Path(ordner))

    @Slot()
    def _alle_ordner_lesen(self) -> None:
        bekannte = self.kartei.ordner()
        if not bekannte:
            QMessageBox.information(
                self,
                _("Noch kein Ordner"),
                "Es wurde noch kein Ordner aufgenommen. "
                "Bitte zuerst »Ordner hinzufügen« benutzen.",
            )
            return
        self._ordner_lesen(Path(bekannte[0]["pfad"]))

    def _ordner_lesen(self, ordner: Path) -> None:
        if self.leser is not None and self.leser.isRunning():
            return
        self._arbeit_anzeigen(True)
        self.statusBar().showMessage(
            _("{name} wird durchgesehen …").format(name=ordner)
        )
        self.leser = OrdnerLesen(ordner, self.kartei_datei, parent=self)
        # Methoden, keine Lambdas: Qt kann einem Lambda keinen Faden
        # zuordnen und ruft es im Arbeitsfaden auf.
        self.leser.fortschritt.connect(self._lesefortschritt)
        self.leser.fertig.connect(self._lesen_fertig)
        self.leser.gescheitert.connect(self._lesen_gescheitert)
        self.leser.start()

    def _arbeit_anzeigen(self, laeuft: bool) -> None:
        self.fortschritt.setVisible(laeuft)
        self.tat_abbrechen.setVisible(laeuft)
        self.tat_ordner.setEnabled(not laeuft)
        self.tat_erneut.setEnabled(not laeuft)
        self.tat_beschriften.setEnabled(not laeuft)
        self.tat_aufraeumen.setEnabled(not laeuft)

    @Slot()
    def _abbrechen(self) -> None:
        for faden in (self.leser, self.beschrifter):
            if faden is not None and faden.isRunning():
                faden.abbrechen()
                self.statusBar().showMessage(
                    _("Wird angehalten. Bereits verschlagwortete Bilder bleiben erhalten.")
                )

    @Slot(int, int, str)
    def _lesefortschritt(self, gefunden: int, neu: int, name: str) -> None:
        self.statusBar().showMessage(_("{gefunden} Bilder angesehen, {neu} neu · {name}").format(gefunden=gefunden, neu=neu, name=name))

    @Slot(object)
    def _lesen_fertig(self, bilanz: Bilanz) -> None:
        self._arbeit_anzeigen(False)
        self.statusBar().showMessage(bilanz.als_satz(), 10000)
        self._zahlen_anzeigen()
        self._ordner_laden()
        self._schlagwoerter_laden()
        self._suchen()
        self._lesebilanz_melden(bilanz)

    def _lesebilanz_melden(self, bilanz: Bilanz) -> None:
        """Nach dem Aufnehmen sagen, was da ist – und den Weg anbieten.

        Stephans Vorgabe vom 02.12.2026: *»Wenn die ersten Schritte
        erledigt sind, dann sollte ein Popup Fenster aufgehen, das die
        Arbeit erledigt ist und jetzt das Verschlagworten ausgeführt
        werden kann.«* Die Statuszeile allein reichte nicht: Sie
        verschwindet nach zehn Sekunden, und der nächste Schritt steht
        in einer Werkzeugleiste, von der niemand weiß, dass er jetzt
        dran ist.

        **Nur wenn etwas dazugekommen ist.** Ein erneuter Durchlauf
        über bekannte Ordner findet meist nichts Neues; ein Fenster,
        das dann »nichts gefunden« meldet und weggeklickt werden will,
        wäre eine Strafe fürs Nachsehen. Abgebrochene Läufe melden
        ebenfalls nichts – dort hat der Anwender selbst entschieden.

        Eigene Methode und kein Dialog mitten im Signalhandler: So
        lässt sie sich im Test ersetzen, ohne dass ein Fenster
        aufgeht und auf einen Klick wartet.
        """
        if bilanz.abgebrochen or not bilanz.neu:
            return

        offen = len(self.kartei.offene_bilder())
        text = [bilanz.als_satz()]
        if offen:
            text.append(
                _("{zahl} Bilder warten auf ihre Schlagwörter.").format(zahl=offen)
                if offen != 1
                else _("Ein Bild wartet auf seine Schlagwörter.")
            )
            text.append(
                _("Jahr, Monat und Aufnahmegerät stehen schon drin – die "
                  "kosten nichts. Was auf den Bildern zu sehen ist, muss "
                  "die Bilderkennung ansehen. Was das kostet, erfahren Sie "
                  "vorher.")
            )

        kasten = QMessageBox(self)
        kasten.setWindowTitle(_("Der Ordner ist aufgenommen"))
        kasten.setIcon(QMessageBox.Information)
        kasten.setText("\n\n".join(text))
        if not offen:
            kasten.setStandardButtons(QMessageBox.Ok)
            kasten.exec()
            return

        # »Jetzt verschlagworten« ist die Vorgabe, aber nicht der
        # einzige Weg: Wer erst sehen will, was aufgenommen wurde,
        # kommt über die Werkzeugleiste jederzeit hierher zurück.
        los = kasten.addButton(_("Jetzt verschlagworten"), QMessageBox.AcceptRole)
        kasten.addButton(_("Später"), QMessageBox.RejectRole)
        kasten.setDefaultButton(los)
        kasten.exec()
        if kasten.clickedButton() is los:
            self._verschlagworten()

    @Slot(str)
    def _lesen_gescheitert(self, grund: str) -> None:
        self._arbeit_anzeigen(False)
        QMessageBox.warning(
            self,
            _("Der Durchlauf wurde abgebrochen"),
            _("Beim Durchsehen des Ordners ist etwas schiefgegangen:")
            + f"\n\n{grund}",
        )
        self._zahlen_anzeigen()

    # -- Suchen ------------------------------------------------------------

    @Slot(str)
    def _suche_geplant(self, _text: str) -> None:
        """Nach dem Tippen kurz warten, statt bei jedem Zeichen zu suchen."""
        if not hasattr(self, "_suchuhr"):
            self._suchuhr = QTimer(self)
            self._suchuhr.setSingleShot(True)
            self._suchuhr.timeout.connect(self._suchen)
        self._suchuhr.start(300)

    @Slot()
    def _suchen(self) -> None:
        wort = self.suchfeld.text().strip()
        teile = [w.strip() for w in wort.split(",") if w.strip()]
        if teile:
            # Ein Suchbegriff gilt über alle Ordner – wer sucht, will
            # finden, nicht erst den richtigen Ordner anklicken.
            self._gewaehlter_ordner = ""
            # Ein angeklicktes Schlagwort trifft immer genau, gleich
            # was die Auswahl sagt: Daneben steht eine Zahl, und die
            # muss halten, was sie verspricht. »abblätternd (3)«
            # zeigte 59 Bilder, weil »abblätternde farbe« mitkam.
            if teile != self._gewaehlte_tags:
                self._gewaehlte_tags = []
            genau = (
                teile == self._gewaehlte_tags
                or self.suchart.currentData() == "genau"
            )
            if genau:
                treffer = self.kartei.suchen_nach_tags(teile, TREFFER_GRENZE)
            else:
                treffer = self.kartei.suchen_mehrere(teile, TREFFER_GRENZE)
        elif self._gewaehlter_ordner:
            treffer = self.kartei.suchen_in_ordner(
                self._gewaehlter_ordner, TREFFER_GRENZE
            )
        else:
            treffer = self.kartei.suchen_alle(TREFFER_GRENZE)
        self._treffer_zeigen(treffer, wort)

    def _treffer_zeigen(self, treffer, wort: str) -> None:
        self.bilderliste.clear()
        for zeile in treffer:
            pfad = zeile["pfad"]
            eintrag = QListWidgetItem(Path(pfad).name if pfad else _("(nicht auffindbar)"))
            eintrag.setData(BILD_ID, zeile["id"])
            eintrag.setData(PFAD, pfad)
            eintrag.setData(IST_ROH, bool(zeile["ist_roh"]))
            eintrag.setToolTip(pfad or "")
            bereit = self.speicher.holen(zeile["id"])
            eintrag.setIcon(bereit if bereit else vorschaubilder.platzhalter())
            self.bilderliste.addItem(eintrag)

        anzahl = len(treffer)
        teile = [w.strip() for w in wort.split(",") if w.strip()]
        if len(teile) > 1:
            gezeigt = " + ".join(f"»{w}«" for w in teile)
            self.trefferzeile.setText(
                _("{anzahl} Bilder mit {gezeigt}").format(
                anzahl=anzahl, gezeigt=gezeigt
            )
                if anzahl
                else _("Kein Bild trägt {gezeigt} zugleich.").format(
                    gezeigt=gezeigt
                )
            )
            QTimer.singleShot(0, self._sichtbares_nachladen)
            return
        if wort and anzahl == 0:
            self.trefferzeile.setText(
                _("Zu »{wort}« wurde nichts gefunden. Vielleicht ist der "
                  "Ordner noch nicht verschlagwortet?").format(wort=wort)
            )
        elif anzahl >= TREFFER_GRENZE:
            self.trefferzeile.setText(
                _("Die ersten {anzahl} Bilder. Suchen Sie genauer, um weniger zu sehen.").format(anzahl=anzahl)
            )
        elif wort:
            self.trefferzeile.setText(_("{anzahl} Bilder zu »{wort}«").format(anzahl=anzahl, wort=wort))
        elif getattr(self, "_gewaehlte_tags", None):
            self.trefferzeile.setText(
                f"{anzahl} Bilder mit " + " + ".join(
                    f"»{w}«" for w in self._gewaehlte_tags
                )
            )
        elif self._gewaehlter_ordner:
            name = Path(self._gewaehlter_ordner).name
            self.trefferzeile.setText(
                _("{anzahl} Bilder aus »{ordner}«").format(
                    anzahl=anzahl, ordner=name
                )
            )
        else:
            self.trefferzeile.setText(_("{anzahl} Bilder").format(anzahl=anzahl))
        QTimer.singleShot(0, self._sichtbares_nachladen)

    @Slot()
    def _sichtbares_nachladen(self) -> None:
        """Vorschaubilder nur für das anfordern, was gerade zu sehen ist."""
        auftraege: list[vorschaubilder.Auftrag] = []
        sichtbar = self.bilderliste.viewport().rect()
        for reihe in range(self.bilderliste.count()):
            eintrag = self.bilderliste.item(reihe)
            if not sichtbar.intersects(self.bilderliste.visualItemRect(eintrag)):
                continue
            bild_id = eintrag.data(BILD_ID)
            if self.speicher.holen(bild_id) is not None:
                continue
            pfad = eintrag.data(PFAD)
            if pfad:
                auftraege.append(
                    vorschaubilder.Auftrag(bild_id, Path(pfad), eintrag.data(IST_ROH))
                )
        self.werkstatt.anfordern(auftraege)

    @Slot(int, QImage)
    def _vorschaubild_eingetroffen(self, bild_id: int, bild: QImage) -> None:
        pixmap = QPixmap.fromImage(bild).scaled(
            vorschaubilder.KANTE,
            vorschaubilder.KANTE,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.speicher.legen(bild_id, pixmap)
        for reihe in range(self.bilderliste.count()):
            eintrag = self.bilderliste.item(reihe)
            if eintrag.data(BILD_ID) == bild_id:
                eintrag.setIcon(pixmap)
                break
        aktuell = self.bilderliste.currentItem()
        if aktuell is not None and aktuell.data(BILD_ID) == bild_id:
            self._grossbild_setzen(pixmap)

    @Slot(str)
    def _schlagwortfilter_anwenden(self, text: str = "") -> None:
        """Nur die Schlagwörter zeigen, die das Eingetippte enthalten.

        Ausgeblendet wird, nicht gelöscht: Ein bereits gewähltes
        Schlagwort bleibt gewählt, auch wenn es gerade nicht zu sehen
        ist. Sonst verlöre man beim Eintippen des zweiten Begriffs den
        ersten – und genau das Nacheinander ist der Zweck.

        Die Gruppenüberschriften verschwinden mit, sobald unter ihnen
        nichts mehr steht; eine Überschrift ohne Inhalt sieht aus wie
        ein leerer Abschnitt.
        """
        gesucht = text.strip().casefold()
        liste = self.schlagwortliste
        sichtbar_in_gruppe = 0
        letzte_ueberschrift = None
        for i in range(liste.count()):
            eintrag = liste.item(i)
            if eintrag.data(Qt.UserRole) is None:
                if letzte_ueberschrift is not None:
                    letzte_ueberschrift.setHidden(sichtbar_in_gruppe == 0)
                letzte_ueberschrift = eintrag
                sichtbar_in_gruppe = 0
                continue
            passt = not gesucht or gesucht in eintrag.text().casefold()
            eintrag.setHidden(not passt)
            sichtbar_in_gruppe += int(passt)
        if letzte_ueberschrift is not None:
            letzte_ueberschrift.setHidden(sichtbar_in_gruppe == 0)

    @Slot()
    def _schlagwoerter_gewaehlt(self) -> None:
        """Ein oder mehrere Schlagwörter anklicken filtert die Liste."""
        gewaehlt = [
            e.data(Qt.UserRole) for e in self.schlagwortliste.selectedItems()
        ]
        self._gewaehlte_tags = [w for w in gewaehlt if w]
        # Ins Suchfeld schreiben, statt es zu leeren: So sieht man, wonach
        # gerade gesucht wird, kann es von Hand erweitern – und die beiden
        # Bedienwege sind nachweislich derselbe.
        self.suchfeld.blockSignals(True)
        self.suchfeld.setText(", ".join(self._gewaehlte_tags))
        self.suchfeld.blockSignals(False)
        if self._gewaehlte_tags:
            self._gewaehlter_ordner = ""
        self._suchen()

    # -- Einzelnes Bild ----------------------------------------------------

    # -- Schlagwörter am einzelnen Bild ------------------------------------

    def _tagliste_fuellen(self, bild_id: int | None) -> None:
        """Die Schlagwörter dieses Bildes anzeigen.

        Die englische Form steht dahinter, aber nur wenn sie sich
        unterscheidet: Bei »2026« oder »Sony 6600« zweimal dasselbe
        hinzuschreiben macht die Liste länger und sagt nichts.
        """
        self.bildtags.clear()
        self._tag_bild = bild_id
        self.tagfeld.setEnabled(bild_id is not None)
        self.knopf_tag_plus.setEnabled(bild_id is not None)
        self.knopf_tag_minus.setEnabled(False)
        if bild_id is None:
            self.tag_hinweis.setText("")
            return

        for de, en in self.kartei.tags_von(bild_id):
            text = de if de.casefold() == en.casefold() else f"{de} · {en}"
            eintrag = QListWidgetItem(text)
            eintrag.setData(BILD_ID, de)
            self.bildtags.addItem(eintrag)

        if self.bildtags.count() == 0:
            self.bildtags.addItem(QListWidgetItem(_("Noch nicht verschlagwortet.")))
            self.bildtags.item(0).setFlags(Qt.NoItemFlags)

        # Was von Hand weggenommen wurde, gehört sichtbar gemacht -
        # sonst wirkt es wie ein Fehler, wenn ein Schlagwort nach einer
        # erneuten Verschlagwortung ausbleibt.
        weg = self.kartei.entfernte_tags(bild_id)
        self.tag_hinweis.setText(
            _("Von Hand entfernt: {woerter} – kommt bei einem neuen "
              "Durchlauf nicht zurück.").format(woerter=", ".join(weg))
            if weg
            else ""
        )

    @Slot()
    def _tagknoepfe_pruefen(self) -> None:
        gewaehlt = [e for e in self.bildtags.selectedItems() if e.data(BILD_ID)]
        self.knopf_tag_minus.setEnabled(bool(gewaehlt))
        self.knopf_tag_minus.setText(
            _("Schlagwort entfernen")
            if len(gewaehlt) == 1
            else _("Schlagwörter entfernen")
        )

    @Slot()
    def _tag_hinzufuegen(self) -> None:
        bild_id = getattr(self, "_tag_bild", None)
        wort = self.tagfeld.text().strip()
        if bild_id is None or not wort:
            return
        # Komma teilt, wie im Suchfeld: Wer »nebel, herbst« tippt, meint
        # zwei Schlagwörter und nicht eines mit Komma darin.
        neue = [w.strip() for w in wort.split(",") if w.strip()]
        dazu = sum(1 for w in neue if self.kartei.tag_hinzufuegen(bild_id, w))
        self.tagfeld.clear()
        self._tagliste_fuellen(bild_id)
        self._schlagwoerter_laden()
        if dazu:
            self.statusBar().showMessage(
                _("{zahl} Schlagwort hinzugefügt.").format(zahl=dazu)
                if dazu == 1
                else _("{zahl} Schlagwörter hinzugefügt.").format(zahl=dazu),
                4000,
            )
        else:
            self.statusBar().showMessage(
                _("Das Bild trug das schon."), 4000
            )

    @Slot()
    def _tag_entfernen(self) -> None:
        bild_id = getattr(self, "_tag_bild", None)
        if bild_id is None:
            return
        namen = [
            e.data(BILD_ID) for e in self.bildtags.selectedItems() if e.data(BILD_ID)
        ]
        weg = sum(1 for n in namen if self.kartei.tag_entfernen(bild_id, n))
        self._tagliste_fuellen(bild_id)
        self._schlagwoerter_laden()
        if weg:
            self.statusBar().showMessage(
                _("{zahl} Schlagwort von diesem Bild entfernt.").format(zahl=weg)
                if weg == 1
                else _("{zahl} Schlagwörter von diesem Bild entfernt.").format(zahl=weg),
                4000,
            )

    @Slot()
    def _bild_gewaehlt(self, eintrag: QListWidgetItem | None, _vorher=None) -> None:
        if eintrag is None:
            self.knopf_oeffnen.setEnabled(False)
            self.knopf_ordner.setEnabled(False)
            self.knopf_gross.setEnabled(False)
            self.grossbild.clear()
            self.dateiname.setText("")
            self.bildangaben.setText("")
            self._tagliste_fuellen(None)
            self._oeffnen_knopf_beschriften()
            return

        bild_id = eintrag.data(BILD_ID)
        pfad = eintrag.data(PFAD)
        vorhanden = bool(pfad) and Path(pfad).is_file()
        self.knopf_oeffnen.setEnabled(vorhanden)
        self.knopf_ordner.setEnabled(vorhanden)
        self.knopf_gross.setEnabled(vorhanden)

        self.dateiname.setText(Path(pfad).name if pfad else _("(nicht auffindbar)"))
        orte = self.kartei.pfade_von(bild_id)
        angaben = [str(Path(pfad).parent) if pfad else ""]
        if len(orte) > 1:
            angaben.append(_("Dieses Bild liegt an {zahl} Stellen.").format(zahl=len(orte)))
        if not vorhanden and pfad:
            angaben.append(_("Die Datei ist zurzeit nicht erreichbar."))
        self.bildangaben.setText("\n".join(t for t in angaben if t))

        self._tagliste_fuellen(bild_id)

        bereit = self.speicher.holen(bild_id)
        if bereit is not None:
            self._grossbild_setzen(bereit)
        else:
            self.grossbild.clear()
        self._oeffnen_knopf_beschriften()
        if self.lupe is not None and self.lupe.isVisible():
            self._lupe_fuellen()

    def _grossbild_setzen(self, bild: QPixmap) -> None:
        platz = self.grossbild.size()
        self.grossbild.setPixmap(
            bild.scaled(platz, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    @Slot()
    def _gross_ansehen(self) -> None:
        """Das gewählte Bild in einem eigenen Fenster anzeigen."""
        from .grossansicht import Grossansicht

        if self.bilderliste.currentItem() is None:
            return
        if self.lupe is None:
            self.lupe = Grossansicht(self)
            self.lupe.blaettern.connect(self._lupe_blaettern)
        self._lupe_fuellen()
        self.lupe.show()
        self.lupe.raise_()
        self.lupe.activateWindow()

    def _lupe_fuellen(self) -> None:
        eintrag = self.bilderliste.currentItem()
        if eintrag is None or self.lupe is None:
            return
        pfad = eintrag.data(PFAD)
        if not pfad:
            return
        reihe = self.bilderliste.currentRow()
        tags = self.kartei.tags_von(eintrag.data(BILD_ID))
        beschriftung = Path(pfad).name
        if tags:
            beschriftung += " · " + ", ".join(de for de, _ in tags)
        self.lupe.zeigen(Path(pfad), bool(eintrag.data(IST_ROH)), beschriftung)
        self.lupe.blaetterknoepfe(
            reihe > 0, reihe < self.bilderliste.count() - 1
        )

    @Slot(int)
    def _lupe_blaettern(self, richtung: int) -> None:
        """Im Hauptfenster weiterschalten – die Lupe folgt von selbst."""
        neu = self.bilderliste.currentRow() + richtung
        if 0 <= neu < self.bilderliste.count():
            self.bilderliste.setCurrentRow(neu)

    @Slot()
    def _bild_oeffnen(self) -> None:
        eintrag = self.bilderliste.currentItem()
        if eintrag is None:
            return
        pfad = eintrag.data(PFAD)
        if not pfad:
            return
        roh = self._oeffnet_rohdatei(eintrag)
        programm = self.wahl.passend_fuer(roh)
        if programm is None:
            self._programm_waehlen()
            programm = self.wahl.passend_fuer(roh)
            if programm is None:
                return
        try:
            bildbearbeitung.oeffnen(programm, Path(pfad))
        except bildbearbeitung.NichtGestartet as fehler:
            QMessageBox.warning(self, _("Öffnen nicht möglich"), str(fehler))
        else:
            self.statusBar().showMessage(
                _("{name} wird in {programm} geöffnet.").format(
                    name=Path(pfad).name, programm=programm.name
                ),
                5000,
            )

    @Slot()
    def _ordner_anzeigen(self) -> None:
        """Den Ordner im Dateimanager des Systems öffnen."""
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl

        eintrag = self.bilderliste.currentItem()
        if eintrag is None or not eintrag.data(PFAD):
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(eintrag.data(PFAD)).parent)))

    def _schluessel_eingeben_wenn_noetig(self) -> bool:
        from .. import zugang

        return zugang.vorhanden() or self._schluessel_eingeben()

    @Slot()
    def _schluessel_eingeben(self) -> bool:
        """Den Zugangsschlüssel abfragen. Wahr, wenn danach einer da ist."""
        from .. import zugang
        from .schluessel import SchluesselDialog

        if SchluesselDialog(self).exec():
            zugang.in_umgebung_legen()
            self.statusBar().showMessage(
                _("Der Zugangsschlüssel ist {zustand}.").format(
                    zustand=zugang.woher()
                ),
                8000,
            )
            return True
        return zugang.vorhanden()

    @Slot()
    def _programm_waehlen(self) -> None:
        from .programmwahl import ProgrammWahl

        dialog = ProgrammWahl(self.wahl, self)
        if dialog.exec():
            self.wahl = dialog.ergebnis()
            bildbearbeitung.speichern(self.wahl)
            name = self.wahl.programm.name if self.wahl.programm else _("keinem Programm")
            self.statusBar().showMessage(
                _("Bilder werden in {name} geöffnet.").format(name=name), 5000
            )
            self._oeffnen_knopf_beschriften()

    # -- Verschlagworten ---------------------------------------------------

    @Slot()
    def _verschlagworten(self) -> None:
        """Erst fragen, was es kostet – dann erst loslegen."""
        from .. import dienst, verschlagwortung
        from ..vorschau import ZIELKANTE
        from .dienstwahl import DienstWahl

        offene = self.kartei.offene_bilder()
        if not offene:
            QMessageBox.information(
                self,
                _("Nichts zu tun"),
                _("Alle erreichbaren Bilder sind bereits verschlagwortet."),
            )
            return

        # Erst die Wahl zwischen den beiden Wegen – beide mit ihren
        # Nachteilen, die Kosten als Zahl. Danach erst der Schlüssel:
        # Es wäre unhöflich, jemanden nach einem Schlüssel zu fragen,
        # der sich womöglich für den kostenlosen Weg entscheidet.
        auswahl = DienstWahl(len(offene), parent=self)
        if not auswahl.exec():
            return
        self.dienstwahl = auswahl.ergebnis()
        dienst.speichern(self.dienstwahl)

        if self.dienstwahl.kostet and not self._schluessel_eingeben_wenn_noetig():
            return
        kann, grund = dienst.bereit(self.dienstwahl)
        if not kann:
            QMessageBox.warning(self, _("Noch nicht bereit"), grund)
            return

        if self.dienstwahl.ist_lokal:
            # Kein Kostendialog und kein Stapel: Lokal kostet nichts,
            # und ein Stapel wäre dort nur eine Warteschlange ohne
            # Preisvorteil.
            self._arbeit_anzeigen(True)
            self.statusBar().showMessage(
                _("{zahl} Bilder werden lokal beschrieben – das dauert.").format(
                zahl=len(offene)
            )
            )
            self.beschrifter = Verschlagworten(
                self.kartei_datei, dienst.werk(self.dienstwahl), parent=self
            )
            self.beschrifter.fortschritt.connect(self._beschriftfortschritt)
            self.beschrifter.fertig.connect(self._beschriften_fertig)
            self.beschrifter.gescheitert.connect(self._lesen_gescheitert)
            self.beschrifter.start()
            return

        # Die Tokenzahl aus der Zielkante rechnen statt zu raten: Dieselbe
        # Formel wie in vorschau.geschaetzte_token, auf ein quadratisches
        # Bild der Zielgröße angewandt.
        je_bild = round(ZIELKANTE * ZIELKANTE * 0.75 / 750)
        schaetzung = verschlagwortung.kosten_schaetzen(len(offene), je_bild)

        im_stapel = verschlagwortung.kosten_schaetzen(
            len(offene), je_bild, stapel=True
        )
        wie_viele_stapel = -(-len(offene) // verschlagwortung.STAPEL_GROESSE)

        frage = QMessageBox(self)
        frage.setWindowTitle(_("Bilder verschlagworten"))
        frage.setIcon(QMessageBox.Question)
        frage.setText(schaetzung.als_satz())
        frage.setInformativeText(
            _("Die Bilder werden dafür verkleinert an die Bilderkennung "
              "geschickt. Ihre Originaldateien werden dabei nicht "
              "verändert.")
            + "\n\n"
            + _("Günstiger geht es als Stapel: {satz}").format(
                satz=im_stapel.als_satz()
            )
            + " "
            + (
                _("Das wird in {zahl} Stapeln aufgegeben.").format(
                    zahl=wie_viele_stapel
                )
                + " "
                if wie_viele_stapel > 1
                else ""
            )
            + _("Dafür dauert es – meist unter einer Stunde, zugesichert "
                "sind 24. Sie können das Fenster in der Zwischenzeit "
                "schließen; beim nächsten Start wird nachgesehen.")
            + "\n\n"
            + _("Der Betrag ist jeweils eine Schätzung. Sie können den "
                "Lauf anhalten; was bis dahin fertig ist, bleibt "
                "erhalten.")
        )
        sofort = frage.addButton(_("Jetzt sofort"), QMessageBox.AcceptRole)
        stapel = frage.addButton(_("Als Stapel, halber Preis"), QMessageBox.AcceptRole)
        frage.addButton(_("Abbrechen"), QMessageBox.RejectRole)
        frage.exec()
        gewaehlt = frage.clickedButton()
        if gewaehlt not in (sofort, stapel):
            return

        if gewaehlt is stapel:
            try:
                werk = dienst.stapelwerk(self.dienstwahl)
            except verschlagwortung.VerschlagwortungFehlgeschlagen as fehler:
                QMessageBox.warning(self, _("Verschlagworten nicht möglich"), str(fehler))
                return
            self._arbeit_anzeigen(True)
            self.statusBar().showMessage(_("Die Bilder werden vorbereitet …"))
            self.beschrifter = StapelEinreichen(self.kartei_datei, werk, parent=self)
            self.beschrifter.fortschritt.connect(self._beschriftfortschritt)
            self.beschrifter.fertig.connect(self._stapel_eingereicht)
            self.beschrifter.gescheitert.connect(self._lesen_gescheitert)
            self.beschrifter.start()
            return

        try:
            werk = dienst.werk(self.dienstwahl)
        except verschlagwortung.VerschlagwortungFehlgeschlagen as fehler:
            QMessageBox.warning(self, _("Verschlagworten nicht möglich"), str(fehler))
            return

        self._arbeit_anzeigen(True)
        self.beschrifter = Verschlagworten(self.kartei_datei, werk, parent=self)
        self.beschrifter.fortschritt.connect(self._beschriftfortschritt)
        self.beschrifter.fertig.connect(self._beschriften_fertig)
        self.beschrifter.gescheitert.connect(self._lesen_gescheitert)
        self.beschrifter.start()

    @Slot(object)
    def _stapel_eingereicht(self, bilanz: Verschlagwortungsbilanz) -> None:
        self._arbeit_anzeigen(False)
        self._ordner_laden()
        if not bilanz.kennung:
            self.statusBar().showMessage(bilanz.als_satz(), 10000)
            return
        self.statusBar().showMessage(
            _("{zahl} Bilder sind als Stapel unterwegs.").format(
                zahl=bilanz.fertig
            ),
            15000,
        )
        anzahl = len(bilanz.stapel)
        wort = (
            _("Stapel")
            if anzahl == 1
            else _("{zahl} Stapeln").format(zahl=anzahl)
        )
        QMessageBox.information(
            self,
            _("Unterwegs"),
            _("{zahl} Bilder wurden in {teil} aufgegeben.").format(
                zahl=bilanz.fertig, teil=wort
            )
            + "\n\n"
            + _("Das dauert meist unter einer Stunde. Sie können das Fenster "
                "schließen – beim nächsten Start wird nachgesehen, und über "
                "»Nach dem Stapel sehen« jederzeit von Hand."),
        )
        self._stapel_knopf_pruefen()

    def _stapel_knopf_pruefen(self) -> None:
        """Den Knopf nur zeigen, wenn wirklich ein Stapel unterwegs ist."""
        offen = self.kartei.offene_stapel()
        self.tat_stapel.setVisible(bool(offen))
        if offen:
            bilder = sum(z["anzahl"] for z in offen)
            self.tat_stapel.setText(
                _("Nach dem Stapel sehen")
                if len(offen) == 1
                else _("Nach {zahl} Stapeln sehen").format(zahl=len(offen))
            )
            self.tat_stapel.setToolTip(
                _("{anzahl} Bilder sind seit {seit} unterwegs.").format(
                    anzahl=bilder,
                    seit=offen[0]["angelegt"][:16].replace("T", " "),
                )
            )

    @Slot()
    def _nach_stapel_sehen(self) -> None:
        from .. import verschlagwortung

        offen = self.kartei.offene_stapel()
        if not offen:
            self._stapel_knopf_pruefen()
            return
        try:
            werk = verschlagwortung.Stapelwerk(modell=offen[0]["modell"])
        except verschlagwortung.VerschlagwortungFehlgeschlagen as fehler:
            QMessageBox.warning(self, _("Nachsehen nicht möglich"), str(fehler))
            return
        self._arbeit_anzeigen(True)
        self.statusBar().showMessage(_("Es wird nach dem Stapel gesehen …"))
        self.beschrifter = StapelAbholen(
            self.kartei_datei, werk, [z["id"] for z in offen], parent=self
        )
        self.beschrifter.fortschritt.connect(self._beschriftfortschritt)
        self.beschrifter.fertig.connect(self._beschriften_fertig)
        self.beschrifter.gescheitert.connect(self._lesen_gescheitert)
        self.beschrifter.start()

    @Slot(int, int, str)
    def _beschriftfortschritt(self, fertig: int, gesamt: int, name: str) -> None:
        self.statusBar().showMessage(f"Bild {fertig} von {gesamt} · {name}")

    @Slot(object)
    def _beschriften_fertig(self, bilanz: Verschlagwortungsbilanz) -> None:
        self._arbeit_anzeigen(False)
        self.statusBar().showMessage(bilanz.als_satz(), 15000)
        self._stapel_knopf_pruefen()
        self._ordner_laden()
        self._schlagwoerter_laden()
        self._suchen()
        if bilanz.gruende:
            # Was übersprungen wurde, wird genannt. Eine stille Auslassung
            # sähe aus wie ein vollständiger Lauf.
            #
            # Die Gründe stehen unter einer Überschrift und nicht
            # einfach angehängt: Stephans Meldung vom 02.12.2026 war
            # eine Wand aus »Unterminated string starting at: line 1
            # column 670 (char 669)«, viermal untereinander. Was der
            # Anwender wissen muss, steht oben; die Dateinamen
            # darunter sagen ihm, welche Bilder gemeint sind.
            liste = _gruende_auflisten(bilanz.gruende)
            kasten = QMessageBox(self)
            kasten.setWindowTitle(_("Einige Bilder wurden übersprungen"))
            kasten.setIcon(QMessageBox.Information)
            kasten.setText(
                _("Ein Bild konnte nicht verschlagwortet werden. Es bleibt "
                  "offen und kommt beim nächsten Lauf erneut an die Reihe – "
                  "Sie müssen nichts weiter tun.")
                if bilanz.uebersprungen == 1
                else _("{zahl} Bilder konnten nicht verschlagwortet werden. "
                       "Sie bleiben offen und kommen beim nächsten Lauf "
                       "erneut an die Reihe – Sie müssen nichts weiter "
                       "tun.").format(zahl=bilanz.uebersprungen)
            )
            kasten.setInformativeText(liste)
            kasten.setStandardButtons(QMessageBox.Ok)
            kasten.exec()
        self._verschlagwortung_melden(bilanz)

    def _verschlagwortung_melden(self, bilanz: Verschlagwortungsbilanz) -> None:
        """Nach dem Verschlagworten sagen, dass es durch ist.

        Stephans Vorgabe vom 02.12.2026. Der Grund ist derselbe wie
        beim Aufnehmen, nur dringlicher: Ein Lauf über tausend Bilder
        dauert, und wer in der Zwischenzeit etwas anderes tut, soll
        nicht raten müssen, ob das Programm noch arbeitet. Die
        Statuszeile nimmt die Antwort nach fünfzehn Sekunden wieder
        zurück.

        Gesagt wird dabei auch, dass **nichts mehr zu tun ist** – die
        Schlagwörter stehen in der Kartei, gesucht wird kostenlos. Bei
        einem Lauf, der Geld gekostet hat, ist das die Auskunft, auf
        die es ankommt.
        """
        if bilanz.laeuft_noch or bilanz.gesamt == 0:
            return

        text = [bilanz.als_satz()]
        offen = len(self.kartei.offene_bilder())
        if bilanz.abgebrochen:
            text.append(
                _("Was bis zum Anhalten fertig wurde, steht in der Kartei "
                  "und ist bezahlt. Es geht nicht verloren.")
            )
        if offen:
            text.append(
                _("Ein Bild ist noch offen.")
                if offen == 1
                else _("{zahl} Bilder sind noch offen.").format(zahl=offen)
            )
        elif not bilanz.uebersprungen:
            # Nur wenn wirklich nichts mehr aussteht. »Damit ist alles
            # verschlagwortet« neben einer Meldung über vier
            # übersprungene Bilder wäre ein Widerspruch im selben
            # Fenster – aufgefallen beim Nachsehen, wie der Kasten
            # aussieht.
            text.append(
                _("Damit ist alles verschlagwortet. Mehr ist nicht zu tun: "
                  "Die Schlagwörter stehen in der Kartei, Suchen und "
                  "Blättern kosten nie etwas.")
            )

        # Eine Instanz und nicht QMessageBox.information(): Die
        # statische Fassung baut das Fenster selbst und führt es selbst
        # aus. Beim Nachsehen, wie der Kasten aussieht, hing der Lauf
        # genau deshalb drei Minuten – nichts konnte ihn abfangen.
        kasten = QMessageBox(self)
        kasten.setWindowTitle(_("Das Verschlagworten ist durch"))
        kasten.setIcon(QMessageBox.Information)
        kasten.setText("\n\n".join(text))
        kasten.setStandardButtons(QMessageBox.Ok)
        kasten.exec()

    # -- Schlagwörter aufräumen --------------------------------------------

    @Slot()
    def _aufraeumen(self) -> None:
        from .. import verschlagwortung
        from .aufraeumen import Sucher

        from .. import dienst as dienst_modul

        kann, grund = dienst_modul.bereit()
        if not kann and not self._schluessel_eingeben_wenn_noetig():
            QMessageBox.warning(self, _("Aufräumen nicht möglich"), grund)
            return
        tags = self.kartei.alle_tags()
        if len(tags) < 5:
            QMessageBox.information(
                self,
                _("Noch zu wenig"),
                _("Zum Aufräumen braucht es ein paar Schlagwörter mehr. "
                  "Verschlagworten Sie zuerst einige Bilder."),
            )
            return
        try:
            werk = verschlagwortung.Aufraeumer(modell=verschlagwortung.MODELL)
        except verschlagwortung.VerschlagwortungFehlgeschlagen as fehler:
            QMessageBox.warning(self, _("Aufräumen nicht möglich"), str(fehler))
            return

        self._haeufigkeit = {z["de"]: z["anzahl"] for z in tags}
        self._arbeit_anzeigen(True)
        self.statusBar().showMessage(
            _("{anzahl} Schlagwörter werden durchgesehen …").format(
                anzahl=len(tags)
            )
        )
        self.sucher = Sucher(werk, [z["de"] for z in tags], self)
        self.sucher.fertig.connect(self._vorschlaege_da)
        self.sucher.gescheitert.connect(self._lesen_gescheitert)
        self.sucher.start()

    @Slot(object)
    def _vorschlaege_da(self, gruppen) -> None:
        from .aufraeumen import Aufraeumdialog

        self._arbeit_anzeigen(False)
        if not gruppen:
            QMessageBox.information(
                self,
                _("Nichts zusammenzulegen"),
                _("Es wurden keine Schlagwörter gefunden, die dasselbe "
                  "meinen. Ihre Liste ist schon aufgeräumt."),
            )
            return

        dialog = Aufraeumdialog(gruppen, self._haeufigkeit, self)
        if not dialog.exec():
            self.statusBar().showMessage(_("Nichts verändert."), 5000)
            return

        gewaehlt = dialog.gewaehlt()
        umgehaengt = 0
        for gruppe in gewaehlt:
            for variante in gruppe.varianten:
                umgehaengt += self.kartei.zusammenlegen(
                    "tag", variante, gruppe.hauptform
                )
        self.statusBar().showMessage(
            _("{gruppen} Zusammenlegungen, {zuordnungen} Zuordnungen "
              "umgehängt. Die alten Begriffe bleiben auffindbar.").format(
                gruppen=len(gewaehlt), zuordnungen=umgehaengt
            ),
            15000,
        )
        self._schlagwoerter_laden()
        self._suchen()

    # -- Zumachen ----------------------------------------------------------

    def closeEvent(self, ereignis) -> None:  # noqa: N802
        """Alles ordentlich beenden.

        Fäden anhalten und die Kartei schließen, bevor das Fenster
        verschwindet - sonst bleibt unter Windows die Datei gesperrt und
        ein zweiter Start findet eine belegte Kartei vor.
        """
        for faden in (self.leser, self.beschrifter):
            if faden is not None and faden.isRunning():
                faden.abbrechen()
                faden.wait(5000)
        self.werkstatt.anhalten()
        self.werkstatt.wait(2000)
        self.kartei.schliessen()
        super().closeEvent(ereignis)
