"""Aus jeder Bilddatei ein JPEG machen, das die Bilderkennung lesen kann.

Die Claude-API nimmt JPEG, PNG, GIF und WebP – sonst nichts. Eine `.CR3`
aus einer Canon oder eine `.NEF` aus einer Nikon muss also umgewandelt
werden, und zwar ohne die Originaldatei anzufassen.

**Der schnelle Weg führt über die eingebettete Vorschau.** Praktisch jede
Kamera legt beim Auslösen ein fertiges JPEG mit in die Rohdatei – das ist
das Bild, das auf dem Kameradisplay erscheint. `exiftool -b` holt es in
Millisekunden heraus. Eine echte Entwicklung mit Demosaicing dauert
Sekunden je Bild; bei zehntausend Fotos ist das der Unterschied zwischen
einer Viertelstunde und einem Tag. Für die Frage »was ist auf diesem Bild
zu sehen« ist die Vorschau in jeder Hinsicht ausreichend.

**Verkleinert wird immer, und das ist eine Kostenfrage.** Ein Bild mit
2576 Punkten an der langen Kante verbraucht rund 4800 Token, eines mit
1024 Punkten etwa ein Fünftel davon. Für »Landschaft oder Bildschirmfoto«
reicht die kleine Fassung mühelos, und über ein ganzes Archiv ist das der
Unterschied zwischen einem zweistelligen und einem dreistelligen Betrag.
"""

from __future__ import annotations

import io
import subprocess
import tempfile
import warnings
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

# Sony-Kameras legen in ihre JPEG häufig ein zweites Bild (MPO, etwa für
# Panoramen). Pillow warnt dann je Datei einmal »malformed MPO file« und
# liest danach klaglos das Hauptbild - genau das, was gebraucht wird.
# Gemessen an einem Archiv mit 402 JPEG war das die einzige Warnung, und
# sie stand bei einem großen Teil davon. Eine Warnung, die bei jedem
# zweiten Bild erscheint und nichts bedeutet, bringt niemanden dazu,
# genauer hinzusehen - sie bringt dazu, Warnungen zu überblättern.
warnings.filterwarnings(
    "ignore", message=".*malformed MPO file.*", category=UserWarning
)

from . import farbpruefung, werkzeuge
from .sprache import _

#: Lange Kante der erzeugten Vorschau. Siehe Modulkopf - das ist der
#: wirksamste Hebel auf die Kosten eines Durchlaufs.
ZIELKANTE = 1024

#: Die Obergrenze, die die Bilderkennung verarbeitet. Darüber hinaus zu
#: schicken bringt nichts und kostet trotzdem: Ein zu großes Bild wird
#: auf der Gegenseite verkleinert, abgerechnet wird aber, was ankam.
#:
#: **Der Wert hängt am Modell.** 1568 Punkte nimmt jedes Modell an;
#: 2576 können erst Opus 4.7 und neuer sowie Sonnet 5. Hier steht
#: deshalb der kleinere Wert, denn eingetragen ist Haiku 4.5. Wer in
#: `verschlagwortung.MODELL` auf ein größeres Modell wechselt, kann ihn
#: anheben - muss es aber nicht: Für die Frage, was auf einem Bild zu
#: sehen ist, reicht `ZIELKANTE` ohnehin.
HOECHSTE_KANTE = 1568

#: JPEG-Güte. 85 ist der übliche Punkt, an dem mehr Güte fast nur noch
#: Dateigröße bringt.
GUETE = 85

#: Formate, die ohne Umwandlung durchgereicht werden könnten - trotzdem
#: gehen auch sie durch die Verkleinerung, sonst wandern 40-Megapixel-JPEG
#: in voller Größe durch die Leitung.
DIREKT = {"JPEG", "PNG", "GIF", "WEBP"}


class KeineVorschau(RuntimeError):
    """Aus dieser Datei ließ sich kein Bild gewinnen – mit Grund im Text."""


@dataclass(frozen=True)
class Vorschau:
    """Ein fertiges JPEG im Speicher, bereit für die Bilderkennung."""

    daten: bytes
    breite: int
    hoehe: int
    #: Woher es stammt: »direkt«, »eingebettet« oder »entwickelt«.
    herkunft: str
    #: Ob das Bild unbunt ist – `None`, wenn es sich nicht feststellen
    #: ließ. Fällt hier ohne nennenswerte Kosten ab: Das Bild liegt an
    #: dieser Stelle ohnehin dekodiert vor, und beide Wege (Pillow für
    #: JPEG, eingebettete Vorschau für Rohdaten) kommen hier vorbei.
    #: Es eigens zu messen hieße, es ein zweites Mal zu dekodieren –
    #: bei Rohdaten kann Pillow das überdies gar nicht.
    ist_unbunt: bool | None = None

    @property
    def medientyp(self) -> str:
        return "image/jpeg"

    @property
    def kilobytes(self) -> int:
        return len(self.daten) // 1024


def _verkleinern(bild: Image.Image, kante: int, deckeln: bool = True) -> Image.Image:
    """Auf die Zielkante bringen, Ausrichtung beachten, Farbraum klären.

    `exif_transpose` ist nicht optional: Viele Kameras speichern das Bild
    liegend und notieren »um 90 Grad gedreht anzeigen« im EXIF. Ohne diese
    Zeile sieht die Bilderkennung jedes Hochformat auf der Seite liegen -
    und beschreibt es entsprechend.
    """
    bild = ImageOps.exif_transpose(bild) or bild
    if bild.mode not in ("RGB", "L"):
        # RGBA, CMYK, Palettenbilder und 16-Bit-TIFF kann JPEG nicht.
        bild = bild.convert("RGB")
    grenze = min(kante, HOECHSTE_KANTE) if deckeln else kante
    if max(bild.size) > grenze:
        bild.thumbnail((grenze, grenze), Image.LANCZOS)
    return bild


def _gedreht(bild: Image.Image, pfad: Path) -> Image.Image:
    """Die Ausrichtung der Rohdatei auf das extrahierte JPEG anwenden.

    Nur wenn das JPEG selbst keine mitbringt: Manche Hersteller legen
    eine schon gedrehte Vorschau hinein, und die ein zweites Mal zu
    drehen wäre schlimmer als gar nicht.
    """
    if bild.getexif().get(274):
        return bild
    if (drehung := DREHUNG.get(_ausrichtung(pfad))) is not None:
        return bild.transpose(drehung)
    return bild


def _als_jpeg(bild: Image.Image, herkunft: str) -> Vorschau:
    puffer = io.BytesIO()
    bild.save(puffer, "JPEG", quality=GUETE, optimize=True)
    return Vorschau(
        puffer.getvalue(), bild.width, bild.height, herkunft, _unbunt(bild)
    )


def _unbunt(bild: Image.Image) -> bool | None:
    """Ob dieses Bild unbunt ist, gemessen am schon dekodierten Bild.

    Ein Graustufenbild liegt oft als Modus »L« vor – dann ist die
    Frage ohne Rechnung beantwortet. Sonst entscheidet die mittlere
    Sättigung; die Grenze und ihre Herleitung stehen in
    `farbpruefung`.
    """
    try:
        if bild.mode == "L":
            return True
        werte = list(bild.convert("HSV").split()[1].getdata())
        if not werte:
            return None
        return sum(werte) / len(werte) <= farbpruefung.GRENZE_SAETTIGUNG
    except (OSError, ValueError):
        # Eine abgeschnittene Datei kann beim zweiten Zugriff werfen,
        # obwohl das Verkleinern durchlief. Dann lieber kein
        # Farbschlagwort als ein geratenes.
        return None


#: Wie die EXIF-Ausrichtung in eine Drehung übersetzt wird.
#:
#: Nur die drei Fälle, die vorkommen – gespiegelte Ausrichtungen (2, 4,
#: 5, 7) entstehen in Kameras praktisch nie und würden hier falsch
#: behandelt, wenn man sie raten wollte.
DREHUNG = {3: Image.ROTATE_180, 6: Image.ROTATE_270, 8: Image.ROTATE_90}


def _ausrichtung(pfad: Path) -> int:
    """Was die Rohdatei über ihre Ausrichtung sagt.

    Gebraucht, weil `exiftool -b -PreviewImage` ein nacktes JPEG
    liefert: Das Drehungs-Tag steht in der Rohdatei und wandert nicht
    mit. Ohne diesen Umweg liegt jedes Hochformat auf der Seite – in
    der Übersicht **und** vor der Bilderkennung, die es dann liegend
    beschreibt.

    Aufgefallen ist das erst an Stephans Porträts: Reihenweise
    Gesichter quer in der Kachel. `ImageOps.exif_transpose` stand
    längst im Code und tat bei Rohdaten nichts, weil im extrahierten
    JPEG nichts zu transponieren war.
    """
    if not werkzeuge.exiftool_da():
        return 1
    try:
        ergebnis = werkzeuge.exiftool(["-s3", "-n", "-Orientation", str(pfad)])
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return 1
    wert = ergebnis.stdout.strip()
    return int(wert) if wert.isdigit() else 1


def _eingebettete(pfad: Path) -> bytes | None:
    """Das JPEG aus der Rohdatei holen, das die Kamera hineingelegt hat.

    Gefragt werden mehrere Tags in einem Aufruf, weil die Hersteller sie
    verschieden benennen: Canon und Nikon schreiben `PreviewImage`, Fuji
    und Sony eher `JpgFromRaw`, manche beides. exiftool gibt das erste
    zurück, das es findet.
    """
    if not werkzeuge.exiftool_da():
        return None
    for tag in ("-PreviewImage", "-JpgFromRaw", "-OtherImage", "-ThumbnailImage"):
        try:
            ergebnis = werkzeuge.exiftool(["-b", tag, str(pfad)], binaer=True)
        except (FileNotFoundError, OSError, subprocess.SubprocessError):
            return None
        daten = ergebnis.stdout
        # Nicht nur auf den Rückgabewert schauen: exiftool meldet auch
        # dann Erfolg, wenn das Tag fehlt - die Ausgabe ist dann leer.
        # Und ein Thumbnail von 160 Punkten ist zwar ein JPEG, für eine
        # Bildbeschreibung aber unbrauchbar.
        if daten and len(daten) > 8192 and daten[:3] == b"\xff\xd8\xff":
            return daten
    return None


def _entwickelt(pfad: Path) -> bytes | None:
    """Rückfall: die Rohdatei wirklich entwickeln.

    Nur für Dateien ohne brauchbare eingebettete Vorschau - das sind
    wenige, etwa aus älteren Kameras oder von Bildbearbeitungsprogrammen
    erzeugte DNG. Dauert Sekunden statt Millisekunden.

    darktable-cli braucht eine Zieldatei und einen eigenen Konfigurations-
    ordner; ohne den schreibt es in die Einstellungen des Anwenders und
    kollidiert mit einem laufenden darktable.
    """
    ort = werkzeuge.pfad_von("darktable-cli")
    if ort is None:
        return None
    with tempfile.TemporaryDirectory(prefix="bilderkartei-") as arbeit:
        ziel = Path(arbeit) / "vorschau.jpg"
        befehl = [
            ort,
            str(pfad),
            str(ziel),
            "--width", str(max(HOECHSTE_KANTE, 2400)),
            "--height", str(max(HOECHSTE_KANTE, 2400)),
            "--core",
            "--configdir", str(Path(arbeit) / "konfig"),
            "--library", ":memory:",
        ]
        try:
            werkzeuge.ausfuehren(befehl, zeitgrenze=120)
        except (OSError, subprocess.SubprocessError):
            return None
        if ziel.is_file() and ziel.stat().st_size > 0:
            return ziel.read_bytes()
    return None


def erzeugen(
    pfad: Path,
    ist_roh: bool,
    typ: str = "",
    kante: int = ZIELKANTE,
    fuer_anzeige: bool = False,
) -> Vorschau:
    """Aus einer beliebigen Bilddatei ein JPEG machen.

    Die Reihenfolge ist nach Kosten sortiert: erst das, was Pillow allein
    kann, dann die eingebettete Vorschau, zuletzt die echte Entwicklung.

    Die Originaldatei wird ausschließlich gelesen. Es entsteht keine Kopie
    auf der Platte - das Ergebnis liegt im Speicher.

    `fuer_anzeige=True` umgeht `HOECHSTE_KANTE`. Diese Grenze sagt, was
    die **Bilderkennung** annimmt, und hat auf dem Bildschirm nichts zu
    suchen: Die Großansicht forderte 2400 Punkte an und bekam 1568 - eine
    Konstante mit einem Zweck, angewandt an einer Stelle mit einem
    anderen. Aufgefallen ist das erst beim Ausprobieren an einem echten
    Bild.
    """
    if not pfad.is_file():
        raise KeineVorschau(
            _("Die Datei liegt nicht mehr an ihrem Platz: {pfad}").format(
                pfad=pfad
            )
        )

    if not ist_roh:
        try:
            with Image.open(pfad) as bild:
                return _als_jpeg(_verkleinern(bild, kante, not fuer_anzeige), "direkt")
        except (OSError, Image.DecompressionBombError, ValueError) as fehler:
            # Kein Abbruch: Eine HEIC-Datei ohne passendes Zusatzpaket
            # landet hier, und für sie kann exiftool trotzdem eine
            # Vorschau haben.
            letzter_fehler: Exception | None = fehler
        else:
            letzter_fehler = None
    else:
        letzter_fehler = None

    if (daten := _eingebettete(pfad)) is not None:
        with Image.open(io.BytesIO(daten)) as bild:
            return _als_jpeg(
                _verkleinern(
                    _gedreht(bild, pfad), kante, not fuer_anzeige
                ),
                "eingebettet",
            )

    if ist_roh and (daten := _entwickelt(pfad)) is not None:
        with Image.open(io.BytesIO(daten)) as bild:
            return _als_jpeg(
                _verkleinern(bild, kante, not fuer_anzeige), "entwickelt"
            )

    # Hier wird ausdrücklich geworfen und nicht None zurückgegeben: Ein
    # Auffangnetz, das aus »ging nicht« ein leeres Ergebnis macht, erzeugt
    # eine falsche Auskunft - und die fällt niemandem auf, weil sie
    # aussieht wie ein Ergebnis.
    grund = _("{typ} ließ sich nicht in ein Bild umwandeln").format(
        typ=typ or _("Diese Datei")
    )
    if ist_roh and not werkzeuge.exiftool_da():
        grund += ". " + _(
            "Für Rohdaten der Kameras wird exiftool gebraucht"
        )
    elif letzter_fehler is not None:
        grund += f": {letzter_fehler}"
    raise KeineVorschau(f"{grund}.\n{pfad}")


def geschaetzte_token(vorschau: Vorschau) -> int:
    """Wie viele Token dieses Bild ungefähr kostet.

    Nach der Faustformel Breite mal Höhe geteilt durch 750. Das ist eine
    Schätzung für die Vorab-Anzeige, keine Abrechnung – die wirkliche Zahl
    steht nach dem Lauf in der Antwort der Schnittstelle.
    """
    return round(vorschau.breite * vorschau.hoehe / 750)
