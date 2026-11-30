"""Das Programm starten.

**Wenn PySide6 fehlt, erfährt der Anwender das – und zwar dort, wo er
hinsieht.** Ein Menüeintrag startet ohne Terminal; eine Meldung auf
`stderr` liest dann niemand, und für den Anwender »passiert gar nichts«.
Genau diesen Fall hat es bei MailBurg gegeben, samt Entschuldigung des
Betroffenen. Deshalb versucht `_sichtbar_melden()` nacheinander mehrere
Wege, einen Text auf den Bildschirm zu bringen.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def _sichtbar_melden(titel: str, text: str) -> None:
    """Eine Meldung anzeigen, auch ohne Qt und ohne Terminal."""
    if sys.stderr is not None and sys.stderr.isatty():
        print(f"{titel}\n\n{text}", file=sys.stderr)
        return
    for befehl in (
        ["zenity", "--error", "--title", titel, "--text", text],
        ["kdialog", "--error", text, "--title", titel],
        ["xmessage", "-center", f"{titel}\n\n{text}"],
        ["notify-send", titel, text],
    ):
        if shutil.which(befehl[0]) is None:
            continue
        try:
            subprocess.run(befehl, check=False, timeout=30)
            return
        except (OSError, subprocess.SubprocessError):
            continue
    print(f"{titel}\n\n{text}", file=sys.stderr)


def main(argumente: list[str] | None = None) -> int:
    """BILDERKartei starten."""
    try:
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QApplication
    except ImportError:
        _sichtbar_melden(
            "BILDERKartei kann nicht starten",
            "Das Paket PySide6 fehlt. Es wird für die Oberfläche gebraucht.\n\n"
            "Unter Arch und Manjaro:\n"
            "sudo pacman -S pyside6\n\n"
            "Unter Debian und Ubuntu:\n"
            "sudo apt install python3-pyside6.qtwidgets",
        )
        return 1

    from .. import PROGRAMM, __version__, sprache, zugang
    from .hauptfenster import Hauptfenster

    # Den hinterlegten Schlüssel in die eigene Umgebung legen, bevor
    # irgendetwas die Bibliothek anfasst. Ein Menüstart liest keine
    # Shell-Konfiguration – ohne das funktionierte das Programm aus dem
    # Terminal und aus dem Menü nicht.
    zugang.in_umgebung_legen()

    # Die Sprache vor dem ersten Fenster: Danach ist jede Beschriftung
    # schon gesetzt, und sie nachträglich zu tauschen hieße, sie ein
    # zweites Mal zu pflegen.
    sprache.setzen(sprache.laden())

    anwendung = QApplication(argumente if argumente is not None else sys.argv)
    anwendung.setApplicationName(PROGRAMM)
    anwendung.setApplicationDisplayName(PROGRAMM)
    anwendung.setApplicationVersion(__version__)
    # Für Wayland: Ohne diesen Namen ordnet der Fensterverwalter das
    # Fenster keiner Anwendung zu, und in der Leiste fehlt das Symbol.
    anwendung.setDesktopFileName("org.bilderkartei.BILDERKartei")

    symbol = Path(__file__).resolve().parent.parent.parent / "assets" / "icons"
    if (datei := symbol / "bilderkartei.png").is_file():
        anwendung.setWindowIcon(QIcon(str(datei)))

    fenster = Hauptfenster()
    fenster.show()
    return anwendung.exec()


if __name__ == "__main__":
    sys.exit(main())
