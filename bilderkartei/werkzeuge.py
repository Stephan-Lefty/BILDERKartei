"""Fremdprogramme, die BILDERKartei benutzt – und was fehlt.

Ein einziges Fremdprogramm ist wirklich wichtig: **exiftool**. Es beantwortet
zwei Fragen, die sonst niemand beantwortet – was eine Datei wirklich ist (und
nicht, was ihre Endung behauptet), und wie man aus einer RAW-Datei das
eingebettete Vorschaubild holt, ohne sie zu entwickeln.

Ohne exiftool läuft BILDERKartei weiter, aber nur mit JPEG, PNG und ähnlichem
– die RAW-Formate der Kameras bleiben dann draußen. Das wird gesagt, nicht
verschwiegen.

**Niemals von selbst nachinstallieren.** Der Befehl wird gezeigt, bevor er
läuft, und ausgeführt nur auf ausdrücklichen Klick. Diese Festlegung stammt
aus MailBurg und sollte nicht ohne ihren Grund aufgemacht werden.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

#: Zeitgrenze für Aufrufe, die eine einzelne Datei betreffen.
#: Großzügig, weil eine schlafende externe Platte Sekunden braucht,
#: bis sie antwortet.
ZEITGRENZE = 60


@dataclass(frozen=True)
class Nachruestweg:
    """Wie ein fehlendes Programm auf diesem System nachzurüsten ist.

    `befehl` steht in der Oberfläche auf einer **eigenen Zeile ohne
    Satzzeichen dahinter**. Der Grund ist ein echter Vorfall: Ein Komma hinter
    einem Paketnamen wurde mitkopiert und die Installation scheiterte an einem
    Paket, das es nicht gibt. Wenn das dem passiert, der das Programm gebaut
    hat, passiert es jedem.
    """

    system: str
    befehl: str
    geprueft: bool = False
    hinweis: str = ""


@dataclass(frozen=True)
class Baustein:
    """Ein Fremdprogramm, sein Zustand und der Weg dorthin."""

    name: str
    zweck: str
    pflicht: bool
    wege: tuple[Nachruestweg, ...] = field(default_factory=tuple)

    @property
    def da(self) -> bool:
        return pfad_von(self.name) is not None

    def weg_fuer_dieses_system(self) -> Nachruestweg | None:
        for weg in self.wege:
            if weg.system == sys.platform:
                return weg
        return None


# Die Paketnamen sind unterschiedlich belegt, und das steht dabei: Was hier
# nicht nachgesehen wurde, ist mit geprueft=False markiert. Eine Zeile zum
# Kopieren, die nicht funktioniert, kostet mehr Zeit als keine Zeile.
EXIFTOOL = Baustein(
    name="exiftool",
    zweck=(
        "RAW-Dateien der Kameras lesen und erkennen, was eine Datei wirklich "
        "ist. Ohne exiftool bleiben Fotos im Herstellerformat außen vor."
    ),
    pflicht=False,
    wege=(
        Nachruestweg(
            system="linux",
            befehl="sudo pacman -S perl-image-exiftool",
            geprueft=True,
            hinweis="Arch und Manjaro. Nachgesehen am 29.11.2026.",
        ),
        Nachruestweg(
            system="win32",
            befehl="winget install --id OliverBetz.ExifTool",
            geprueft=False,
            hinweis="Nicht an einem Windows-Rechner nachgesehen.",
        ),
        Nachruestweg(
            system="darwin",
            befehl="brew install exiftool",
            geprueft=False,
            hinweis="Nicht an einem Mac nachgesehen.",
        ),
    ),
)

#: Entwickelt RAW-Dateien, die kein eingebettetes Vorschaubild tragen. Selten
#: gebraucht - die allermeisten Kameras legen eine Vorschau mit hinein.
DARKTABLE_CLI = Baustein(
    name="darktable-cli",
    zweck="RAW-Dateien ohne eingebettete Vorschau entwickeln. Selten nötig.",
    pflicht=False,
    wege=(
        Nachruestweg(
            system="linux",
            befehl="sudo pacman -S darktable",
            geprueft=True,
            hinweis="Arch und Manjaro. Nachgesehen am 29.11.2026.",
        ),
    ),
)

BAUSTEINE = (EXIFTOOL, DARKTABLE_CLI)


@lru_cache(maxsize=None)
def pfad_von(programm: str) -> str | None:
    """Wo ein Programm liegt, oder None.

    Unter Windows findet `shutil.which` auch `.exe` und `.bat`, weil es
    `PATHEXT` auswertet - deshalb hier kein eigenes Suffix-Basteln.
    """
    return shutil.which(programm)


def suche_zuruecksetzen() -> None:
    """Den Zwischenspeicher der Programmsuche leeren.

    Nach einem Nachrüsten muss erneut gesucht werden: Dass ein Programm
    vorher fehlte, heißt nicht, dass es jetzt noch fehlt. Und »erledigt«
    heißt nachgesehen, nicht geglaubt - ein Paketverwalter meldet auch dann
    Erfolg, wenn er nichts zu tun fand.
    """
    pfad_von.cache_clear()


def fehlende() -> list[Baustein]:
    """Welche Bausteine fehlen – in der Reihenfolge der Dringlichkeit."""
    return [b for b in BAUSTEINE if not b.da]


def _startinfo():
    """Verhindert das schwarze Konsolenfenster unter Windows.

    Ohne das blitzt bei jedem einzelnen Aufruf ein Fenster auf - bei einem
    Lauf über tausend Bilder tausendmal.
    """
    if sys.platform != "win32":
        return None
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    return info


def ausfuehren(
    befehl: list[str],
    binaer: bool = False,
    zeitgrenze: int = ZEITGRENZE,
) -> subprocess.CompletedProcess:
    """Ein Fremdprogramm aufrufen, ohne dass ein Fenster aufblitzt.

    `binaer=True` für Aufrufe, deren Ausgabe ein Bild ist. Bei Text wird
    nachsichtig dekodiert: exiftool gibt Metadaten in der Kodierung zurück,
    die in der Datei steht, und eine krumme Angabe in einem Bild von 2006
    ist kein Grund, einen ganzen Lauf abzubrechen.
    """
    return subprocess.run(
        befehl,
        capture_output=True,
        timeout=zeitgrenze,
        startupinfo=_startinfo(),
        check=False,
        **({} if binaer else {"text": True, "errors": "replace"}),
    )


def exiftool_da() -> bool:
    """Kurzform für den häufigsten Fall."""
    return EXIFTOOL.da


def exiftool(argumente: list[str], binaer: bool = False, zeitgrenze: int = ZEITGRENZE):
    """exiftool aufrufen. Wirft `FileNotFoundError`, wenn es fehlt.

    Der Fehler wird absichtlich nicht in ein leeres Ergebnis verwandelt: Ein
    Auffangnetz, das aus einem fehlenden Programm »keine Daten gefunden«
    macht, erzeugt eine falsche Auskunft, und die fällt niemandem auf, weil
    sie aussieht wie ein Ergebnis.
    """
    ort = pfad_von(EXIFTOOL.name)
    if ort is None:
        raise FileNotFoundError(EXIFTOOL.name)
    return ausfuehren([ort, *argumente], binaer=binaer, zeitgrenze=zeitgrenze)


def version_von(programm: str) -> str | None:
    """Die Fassungsnummer eines Fremdprogramms, für die Hilfe im Programm."""
    ort = pfad_von(programm)
    if ort is None:
        return None
    for schalter in ("-ver", "--version"):
        try:
            ergebnis = ausfuehren([ort, schalter], zeitgrenze=10)
        except (OSError, subprocess.SubprocessError):
            return None
        if ergebnis.returncode == 0 and ergebnis.stdout.strip():
            return ergebnis.stdout.strip().splitlines()[0]
    return None
