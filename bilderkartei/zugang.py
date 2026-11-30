"""Der Zugangsschlüssel für die Bilderkennung.

**Warum nicht einfach die Umgebungsvariable?** Weil ein Menüeintrag
`Terminal=false` setzt und damit weder `~/.zshrc` noch `~/.bashrc`
liest. Wer den Schlüssel dort einträgt, bekommt ein Programm, das aus
dem Terminal funktioniert und aus dem Menü nicht – und das sieht nach
einem Programmfehler aus, nicht nach einer fehlenden Einstellung.

**Warum kein Schlüsselbund?** Er wäre der naheliegende Ort, und bei
MailBurg ist genau daran ein Tag draufgegangen: Laufen zwei Dienste
nebeneinander (ksecretd und gnome-keyring), antwortet der falsche, und
von außen sieht das aus wie ein leerer Schlüsselbund. Dazu käme eine
Abhängigkeit, die auf manchen Systemen fehlt. Eine Datei mit 0600 ist
für diesen Zweck nicht schlechter geschützt – ein Schlüsselbund-Backend
ohne Anmeldung speichert ebenfalls im Klartext – und sie funktioniert
überall gleich.

**Die Umgebungsvariable hat trotzdem Vorrang.** Wer BILDERKartei in
einem Skript oder auf einem Server benutzt, soll den Schlüssel nicht in
eine Datei schreiben müssen.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from . import pfade
from .sprache import _

#: Name der Datei im Einstellungsordner.
SCHLUESSELDATEI = "zugangsschluessel"

#: Die Umgebungsvariable, die auch die Bibliothek selbst auswertet.
UMGEBUNG = "ANTHROPIC_API_KEY"

#: Woran ein Schlüssel zu erkennen ist. Bewusst locker gehalten - eine
#: strenge Prüfung lehnt irgendwann einen gültigen Schlüssel ab, weil
#: sich das Format geändert hat, und niemand findet den Grund.
VORSILBE = "sk-ant-"


def aus_umgebung() -> str | None:
    """Der Schlüssel aus der Umgebung, falls gesetzt."""
    wert = os.environ.get(UMGEBUNG, "").strip()
    return wert or None


def _datei() -> Path:
    return pfade.einstellungen_dir() / SCHLUESSELDATEI


def gespeicherter() -> str | None:
    """Der hinterlegte Schlüssel, falls vorhanden."""
    try:
        wert = _datei().read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return wert or None


def holen() -> str | None:
    """Der Schlüssel, der gilt – Umgebung vor Datei."""
    return aus_umgebung() or gespeicherter()


def vorhanden() -> bool:
    return holen() is not None


def woher() -> str:
    """Für die Anzeige: Wo der gültige Schlüssel herkommt."""
    if aus_umgebung():
        return _("aus der Umgebungsvariablen {name}").format(name=UMGEBUNG)
    if gespeicherter():
        return _("in BILDERKartei hinterlegt")
    return _("nicht hinterlegt")


def sieht_aus_wie_schluessel(wert: str) -> bool:
    """Eine grobe Vorabprüfung, damit ein Tippfehler sofort auffällt.

    Kein Ersatz für den ersten echten Aufruf – ob der Schlüssel gültig
    ist, weiß nur die Gegenseite.
    """
    wert = wert.strip()
    return wert.startswith(VORSILBE) and len(wert) > 30


def speichern(schluessel: str) -> Path:
    """Den Schlüssel hinterlegen, nur für den eigenen Benutzer lesbar."""
    ordner = pfade.anlegen(pfade.einstellungen_dir(), nur_fuer_mich=True)
    ziel = ordner / SCHLUESSELDATEI
    # Erst daneben schreiben, dann umbenennen - ein Abbruch mitten im
    # Schreiben hinterlässt sonst einen halben Schlüssel, und der sieht
    # aus wie ein falscher.
    daneben = ziel.with_name(ziel.name + ".neu")
    daneben.write_text(schluessel.strip() + "\n", encoding="utf-8")
    if sys.platform != "win32":
        try:
            daneben.chmod(0o600)
        except OSError:
            pass
    daneben.replace(ziel)
    return ziel


def entfernen() -> None:
    """Den hinterlegten Schlüssel löschen."""
    _datei().unlink(missing_ok=True)


def in_umgebung_legen() -> bool:
    """Den hinterlegten Schlüssel für die Bibliothek sichtbar machen.

    Die Bibliothek liest `ANTHROPIC_API_KEY` selbst. Statt ihr den
    Schlüssel durchzureichen - was an jeder Aufrufstelle zu bedenken
    wäre - wird er einmal beim Start in die Umgebung des eigenen
    Prozesses gelegt. Das betrifft nur diesen Prozess, nicht das System.
    """
    if aus_umgebung():
        return False
    schluessel = gespeicherter()
    if not schluessel:
        return False
    os.environ[UMGEBUNG] = schluessel
    return True
