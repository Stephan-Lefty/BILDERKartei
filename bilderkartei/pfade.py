"""Wo die Kartei und ihre Sicherungen liegen – je Betriebssystem.

BILDERKartei soll unter Linux, Windows und macOS gleich benutzbar sein. Die
Orte für Daten und Einstellungen heißen dort aber verschieden, und wer einen
davon rät, legt die Kartei im Zweifel in ein Verzeichnis, das beim nächsten
Systemstart leer ist.

Die Kartei liegt **nicht** bei den Bildern. Das ist Absicht: Ein Archiv auf
einer externen Platte oder in einem Cloud-Ordner soll keine Datenbank
enthalten, die beim Abgleich zerschossen wird. Die Verknüpfung läuft über
den Fingerabdruck der Datei, nicht über Nachbarschaft.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from . import PROGRAMM

#: Unter Linux kleingeschrieben, wie dort üblich; sonst der Programmname.
_ORDNERNAME = PROGRAMM if sys.platform in ("win32", "darwin") else PROGRAMM.lower()


def _umgebung(name: str) -> Path | None:
    """Einen Pfad aus der Umgebung, falls er gesetzt *und* absolut ist.

    Ein relativer Pfad in einer solchen Variablen ist laut XDG-Spezifikation
    unwirksam - er wäre sonst vom Arbeitsverzeichnis abhängig, und das ist
    bei einem Programm mit Menüeintrag unvorhersehbar.
    """
    wert = os.environ.get(name, "").strip()
    if not wert:
        return None
    pfad = Path(wert)
    return pfad if pfad.is_absolute() else None


def daten_dir() -> Path:
    """Das Verzeichnis für die Kartei selbst.

    `BILDERKARTEI_DATEN` schlägt alles andere - gedacht für einen Betrieb von
    einem Stick oder für Tests, die nichts im Benutzerprofil hinterlassen
    dürfen.
    """
    if (eigen := _umgebung("BILDERKARTEI_DATEN")) is not None:
        return eigen
    if sys.platform == "win32":
        grund = _umgebung("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
        return grund / _ORDNERNAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / _ORDNERNAME
    grund = _umgebung("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return grund / _ORDNERNAME


def einstellungen_dir() -> Path:
    """Das Verzeichnis für Einstellungen.

    Unter Windows und macOS ist das derselbe Ort wie für die Daten; dort gibt
    es die Trennung nicht, und zwei Ordner mit demselben Namen in verschiedenen
    Bäumen verwirren mehr, als sie ordnen.
    """
    if (eigen := _umgebung("BILDERKARTEI_EINSTELLUNGEN")) is not None:
        return eigen
    if sys.platform in ("win32", "darwin"):
        return daten_dir()
    grund = _umgebung("XDG_CONFIG_HOME") or Path.home() / ".config"
    return grund / _ORDNERNAME


def kartei_datei() -> Path:
    """Die Datenbankdatei."""
    return daten_dir() / "kartei.sqlite"


def sicherungen_dir() -> Path:
    """Wohin die Sicherungen der Kartei gehen."""
    return daten_dir() / "sicherungen"


def arbeitsablage() -> Path:
    """Für Vorschaubilder, die nur bis zur nächsten Abfrage gebraucht werden.

    Bewusst kein `/tmp`: Dort kann ein Vorschaubild mit personenbezogenem
    Inhalt für jeden anderen Benutzer des Rechners lesbar liegen. Der Ordner
    wird mit 0700 angelegt, soweit das Betriebssystem das kennt.
    """
    if (eigen := _umgebung("BILDERKARTEI_ARBEIT")) is not None:
        return eigen
    if sys.platform == "win32":
        grund = _umgebung("TEMP") or daten_dir()
        return grund / _ORDNERNAME / "vorschau"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / _ORDNERNAME / "vorschau"
    grund = _umgebung("XDG_CACHE_HOME") or Path.home() / ".cache"
    return grund / _ORDNERNAME / "vorschau"


def anlegen(verzeichnis: Path, nur_fuer_mich: bool = False) -> Path:
    """Ein Verzeichnis samt Elternverzeichnissen anlegen und zurückgeben.

    `nur_fuer_mich` setzt 0700, wo das Betriebssystem es unterstützt. Unter
    Windows wird der Modus von `mkdir` ignoriert - das ist kein Fehler, dort
    greifen die Rechte des Benutzerprofils.
    """
    verzeichnis.mkdir(parents=True, exist_ok=True)
    if nur_fuer_mich and sys.platform != "win32":
        try:
            verzeichnis.chmod(0o700)
        except OSError:
            # Auf manchen Netz- und FAT-Dateisystemen gibt es keine Modi.
            # Das ist kein Grund, das Programm anzuhalten.
            pass
    return verzeichnis
