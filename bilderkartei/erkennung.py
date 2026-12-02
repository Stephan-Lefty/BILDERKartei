"""Was eine Datei wirklich ist – und wie man sie wiedererkennt.

Zwei Dinge, die in einem gewachsenen Bildarchiv regelmäßig vorkommen und
beide Ärger machen, wenn man sich auf die Dateiendung verlässt:

* Eine Datei heißt `.jpg` und ist ein PNG. Das passiert beim Umbenennen von
  Hand, beim Herunterladen aus Messengern und bei älteren Programmen.
* Eine RAW-Datei heißt `.tif`. Mehrere Hersteller bauen ihr Rohformat auf
  TIFF auf, und manche Werkzeuge benennen es entsprechend.

Deshalb entscheidet hier der **Inhalt**, nicht der Name. Die Endung wird
trotzdem festgehalten: Weicht sie ab, ist das ein Befund für den Anwender -
umbenannt wird nichts, denn BILDERKartei fasst keine Datei an.

**Wiedererkennen ohne Kopie.** Ein Bild darf verschoben und umbenannt werden,
ohne dass es erneut verschlagwortet (und bezahlt) wird. Dafür steht ein
Fingerabdruck in der Kartei: Dateigröße plus Hash über das erste Megabyte.
Nicht über die ganze Datei - bei 50-MB-RAWs ist das der Unterschied zwischen
Minuten und Stunden, und im ersten Megabyte stehen bei jedem Kameraformat
Modell, Seriennummer und Aufnahmezeit. Das ist eindeutig genug; die Größe
daneben fängt den theoretischen Rest.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from . import werkzeuge

#: Wie viel vom Dateianfang in den Fingerabdruck eingeht.
FINGERABDRUCK_BYTES = 1024 * 1024

#: Soviel wird für die Formaterkennung gelesen.
_KOPF_BYTES = 32

#: Formate, die BILDERKartei ohne Fremdprogramm an ihrem Dateikopf erkennt.
#: Die Reihenfolge zählt: Das längere Muster muss vor dem kürzeren stehen,
#: sonst gewinnt bei CR2 das allgemeine TIFF.
_KOEPFE: tuple[tuple[bytes, str, bool], ...] = (
    # (Muster am Anfang, Typ, ist_roh)
    (b"\xff\xd8\xff", "JPEG", False),
    (b"\x89PNG\r\n\x1a\n", "PNG", False),
    (b"GIF87a", "GIF", False),
    (b"GIF89a", "GIF", False),
    (b"BM", "BMP", False),
    (b"FUJIFILMCCD-RAW", "RAF", True),      # Fuji
    (b"FOVb", "X3F", True),                 # Sigma
    (b"\x00MRM", "MRW", True),              # Minolta
    (b"IIRO", "ORF", True),                 # Olympus
    (b"IIRS", "ORF", True),
    (b"MMOR", "ORF", True),
    (b"IIU\x00", "RW2", True),              # Panasonic
    (b"II*\x00", "TIFF", False),            # auch CR2, NEF, ARW, DNG, PEF …
    (b"MM\x00*", "TIFF", False),
    (b"II+\x00", "BigTIFF", False),
    (b"MM\x00+", "BigTIFF", False),
)

#: Rohdatenformate, die exiftool unterscheidet und die ein TIFF-Kopf
#: allein nicht verrät. Quelle: `exiftool -listr`, nachgesehen am 29.11.2026.
ROHFORMATE = frozenset(
    {
        "3FR", "ARW", "ARQ", "CR2", "CR3", "CRW", "CS1", "DCR", "DNG", "ERF",
        "FFF", "GPR", "IIQ", "K25", "KDC", "MEF", "MOS", "MRW", "NEF", "NRW",
        "ORF", "ORI", "PEF", "RAF", "RAW", "RW2", "RWL", "SR2", "SRF", "SRW",
        "X3F",
    }
)

def ist_rohdatei(pfad: Path) -> bool:
    """Ob diese Datei nach ihrer Endung eine Rohdatei ist.

    Nach der Endung und nicht nach dem Inhalt: Hier geht es um die
    Frage, welches Programm die Datei öffnen soll, und die ist in
    Millisekunden zu beantworten – für jede Kachel neu. Den Inhalt
    liest `ansehen()`, einmal beim Aufnehmen.

    Gebraucht, seit Rohdatei und JPEG als **ein** Bild geführt
    werden: Am Bild steht dann eine Angabe, die Datei daneben kann
    eine andere sein. In Stephans Kartei traf das 1275 Bilder – der
    Knopf bot GIMP an und hätte eine ARW dorthin geschickt.
    """
    return pfad.suffix.lstrip(".").upper() in ROHFORMATE


#: Fertige Bildformate, die ohne Umweg an die Bilderkennung gehen können.
DIREKTFORMATE = frozenset({"JPEG", "PNG", "GIF", "WEBP"})

#: Was ein Durchlauf überhaupt ansieht. Alles andere wird übergangen und
#: gezählt - eine stille Auslassung wäre schlimmer als keine.
BILDFORMATE = DIREKTFORMATE | ROHFORMATE | frozenset({"TIFF", "BigTIFF", "BMP", "HEIC", "HEIF", "AVIF", "JXL"})


@dataclass(frozen=True)
class Befund:
    """Was über eine Datei festgestellt wurde, ohne sie zu verändern."""

    pfad: Path
    groesse: int
    kopf_hash: str
    typ: str
    #: Die Endung, die zum Inhalt passen würde (»JPG« bei einem JPEG).
    typ_endung: str
    #: Falsch, wenn die tatsächliche Endung dem Inhalt widerspricht.
    endung_passt: bool
    ist_roh: bool
    #: Wann ausgelöst wurde, als »JJJJ-MM-TT hh:mm:ss«. Kommt aus dem
    #: EXIF und kostet nichts - das Datum steht in der Datei, es muss
    #: niemand erraten.
    aufnahme_zeit: str = ""
    #: Das Kameramodell, soweit vermerkt.
    kamera: str = ""

    @property
    def ist_bild(self) -> bool:
        return self.typ in BILDFORMATE

    @property
    def fingerabdruck(self) -> tuple[int, str]:
        """Woran dieselbe Datei an einem anderen Ort wiedererkannt wird."""
        return (self.groesse, self.kopf_hash)


def fingerabdruck(pfad: Path) -> tuple[int, str]:
    """Größe und Hash über das erste Megabyte.

    Liest in Blöcken, nicht in einem Stück: Eine Datei kann zwischen dem
    `stat()` und dem Lesen gewachsen sein, und 1 MiB auf einmal in den
    Speicher zu holen ist bei tausenden Dateien unnötig.
    """
    groesse = pfad.stat().st_size
    digest = hashlib.sha256()
    offen = 0
    with pfad.open("rb") as datei:
        while offen < FINGERABDRUCK_BYTES:
            block = datei.read(min(65536, FINGERABDRUCK_BYTES - offen))
            if not block:
                break
            digest.update(block)
            offen += len(block)
    return groesse, digest.hexdigest()


def _typ_aus_kopf(kopf: bytes) -> tuple[str, bool] | None:
    """Format aus den ersten Bytes, ohne Fremdprogramm."""
    for muster, typ, ist_roh in _KOEPFE:
        if kopf.startswith(muster):
            return typ, ist_roh
    # ISO-BMFF: HEIC, HEIF, AVIF und Canons CR3 tragen ihren Untertyp
    # an Byte 8. Die Länge davor gehört zur Box und ist nicht konstant.
    if len(kopf) >= 12 and kopf[4:8] == b"ftyp":
        marke = kopf[8:12]
        if marke == b"crx ":
            return "CR3", True
        if marke in (b"heic", b"heix", b"hevc", b"heim", b"heis"):
            return "HEIC", False
        if marke in (b"mif1", b"msf1"):
            return "HEIF", False
        if marke == b"avif":
            return "AVIF", False
    if kopf.startswith(b"RIFF") and len(kopf) >= 12 and kopf[8:12] == b"WEBP":
        return "WEBP", False
    if kopf.startswith(b"\xff\x0a") or kopf.startswith(b"\x00\x00\x00\x0cJXL "):
        return "JXL", False
    return None


def _zeit_vereinheitlichen(roh: str) -> str:
    """Aus »2026:02:14 09:48:35« ein »2026-02-14 09:48:35« machen.

    EXIF trennt das Datum mit Doppelpunkten – so lässt es sich weder
    sortieren noch mit einem anderen Datum vergleichen. Zeitzonen und
    Sekundenbruchteile werden abgeschnitten: Für die Frage, aus welchem
    Monat ein Bild stammt, spielen sie keine Rolle.
    """
    roh = roh.strip()
    if len(roh) < 10:
        return ""
    datum = roh[:10].replace(":", "-")
    rest = roh[11:19].strip()
    if not datum[:4].isdigit() or datum[:4] == "0000":
        return ""
    return f"{datum} {rest}".strip()


def kameraname(hersteller: str, modell: str) -> str:
    """Hersteller und Modell zu einem Namen zusammenziehen.

    An einer Stelle, weil es zwei Wege hierher gibt – Pillow für JPEG,
    exiftool für Rohdaten. Lieferten sie Verschiedenes, stünde dieselbe
    Kamera als zwei Schlagwörter in der Kartei. Genau das ist passiert:
    »ILCE-6600« aus exiftool neben »sony ilce-6600« aus Pillow.

    Zwei Eigenheiten der EXIF-Felder werden dabei geglättet:
    Füllzeichen innerhalb der Werte (»DJI␣␣␣␣␣␣␣␣FC7703«) und ein
    Hersteller, den das Modell schon enthält (»DJI DJI Osmo Action«).
    """
    hersteller = " ".join(hersteller.split())
    modell = " ".join(modell.split())
    if not modell:
        return hersteller
    if hersteller and not modell.casefold().startswith(hersteller.casefold()):
        return f"{hersteller} {modell}"
    return modell


def _exif_von_pillow(pfad: Path) -> tuple[str, str]:
    """Aufnahmezeit und Kamera aus einem JPEG oder TIFF.

    Gemessen 15 ms je Bild – schnell genug, um es beim Einlesen
    mitzunehmen, und es erspart einen Prozessstart je Datei.
    """
    try:
        with Image.open(pfad) as bild:
            exif = bild.getexif()
            # 36867 ist DateTimeOriginal im Exif-IFD, 306 das allgemeine
            # DateTime im Hauptverzeichnis. Das erste ist der
            # Auslösezeitpunkt und damit das, was gemeint ist.
            zeit = exif.get_ifd(0x8769).get(36867) or exif.get(306) or ""
            kamera = kameraname(
                str(exif.get(271, "")), str(exif.get(272, ""))
            )
    except Exception:  # noqa: BLE001 – ein kaputtes EXIF bricht nichts ab
        return "", ""
    return _zeit_vereinheitlichen(str(zeit)), kamera


def _typ_von_exiftool(pfad: Path) -> tuple[str, str, str, str] | None:
    """Typ, Endung, Aufnahmezeit und Kamera von exiftool erfragen.

    Nötig für alle Rohformate, die auf TIFF aufbauen: Ein `II*\\x00` am Anfang
    steht bei einem gewöhnlichen Scan genauso wie bei einer Nikon-NEF, und ohne
    das IFD zu lesen lässt sich das nicht unterscheiden.
    """
    try:
        # Datum und Modell gleich mitnehmen: Der Prozessstart ist das
        # Teure an exiftool (gemessen 160 ms), die zusätzlichen Felder
        # kosten nichts. Ein zweiter Aufruf je Datei würde den Durchlauf
        # über ein Archiv verdoppeln.
        ergebnis = werkzeuge.exiftool(
            [
                "-s3",
                "-FileType",
                "-FileTypeExtension",
                "-DateTimeOriginal",
                "-Make",
                "-Model",
                str(pfad),
            ],
            zeitgrenze=30,
        )
    except (FileNotFoundError, OSError):
        return None
    except Exception:  # noqa: BLE001 – subprocess.TimeoutExpired und Verwandte
        return None
    if ergebnis.returncode != 0:
        return None
    # -s3 gibt je angefragtem Tag eine Zeile - fehlt ein Tag, fehlt die
    # Zeile. Deshalb wird nicht nach Position gelesen, sondern aufgefüllt.
    zeilen = [z.strip() for z in ergebnis.stdout.splitlines()]
    while len(zeilen) < 5:
        zeilen.append("")
    if not zeilen[0] or not zeilen[1]:
        return None
    return (
        zeilen[0].upper(),
        zeilen[1].upper(),
        _zeit_vereinheitlichen(zeilen[2]),
        kameraname(zeilen[3], zeilen[4]),
    )


def ansehen(pfad: Path) -> Befund:
    """Eine Datei beurteilen, ohne sie zu verändern.

    Der Ablauf ist absichtlich gestuft: Erst der eigene Dateikopf, weil das
    ohne Fremdprogramm und ohne Prozessstart geht. exiftool wird nur gefragt,
    wenn der Kopf die Frage nicht beantwortet - also bei TIFF-artigen Dateien,
    die eine Rohdatei sein könnten, und bei allem Unbekannten.
    """
    groesse, kopf_hash = fingerabdruck(pfad)
    with pfad.open("rb") as datei:
        kopf = datei.read(_KOPF_BYTES)

    aus_kopf = _typ_aus_kopf(kopf)
    typ, ist_roh = aus_kopf if aus_kopf else ("", False)
    typ_endung = typ

    aufnahme_zeit = kamera = ""
    braucht_nachfrage = typ in ("", "TIFF", "BigTIFF")
    if braucht_nachfrage:
        if (genauer := _typ_von_exiftool(pfad)) is not None:
            typ, typ_endung, aufnahme_zeit, kamera = genauer
            ist_roh = typ in ROHFORMATE
        elif typ == "":
            typ = typ_endung = "unbekannt"
    elif typ in ("JPEG", "TIFF", "PNG", "WEBP"):
        aufnahme_zeit, kamera = _exif_von_pillow(pfad)

    if typ_endung in ("", "unbekannt"):
        typ_endung = typ
    # JPEG heißt als Endung JPG, und exiftool sagt das auch so. Beim Weg über
    # den Dateikopf müssen wir es selbst wissen.
    if typ == "JPEG" and typ_endung == "JPEG":
        typ_endung = "JPG"

    tatsaechlich = pfad.suffix.lstrip(".").upper()
    passt = tatsaechlich == typ_endung or (
        tatsaechlich in ("JPEG", "JPG") and typ_endung in ("JPEG", "JPG")
    ) or (tatsaechlich in ("TIF", "TIFF") and typ_endung in ("TIF", "TIFF"))

    return Befund(
        pfad=pfad,
        groesse=groesse,
        kopf_hash=kopf_hash,
        typ=typ,
        typ_endung=typ_endung,
        endung_passt=passt,
        ist_roh=ist_roh,
        aufnahme_zeit=aufnahme_zeit,
        kamera=kamera,
    )


def durchsuchen(wurzel: Path, mit_unterordnern: bool = True):
    """Alle Bilder unter einem Ordner finden – als Generator.

    Generator und keine Liste, damit die Oberfläche schon Zahlen zeigen kann,
    während noch gesucht wird. Bei einem Archiv mit zehntausenden Dateien auf
    einer externen Platte dauert allein das Auflisten Minuten, und ein Fenster,
    das dabei nichts sagt, sieht kaputt aus.

    Was nicht lesbar ist, wird übersprungen statt den Lauf abzubrechen: Eine
    einzige defekte Datei darf ein Archiv nicht unverschlagwortbar machen.
    Was übersprungen wurde, erfährt der Aufrufer über `fehler`.
    """
    muster = "**/*" if mit_unterordnern else "*"
    for eintrag in sorted(wurzel.glob(muster)):
        try:
            if not eintrag.is_file() or eintrag.is_symlink():
                continue
            if eintrag.stat().st_size < len(b"\xff\xd8\xff"):
                continue
            befund = ansehen(eintrag)
        except OSError as fehler:
            yield eintrag, fehler
            continue
        if befund.ist_bild:
            yield befund, None
