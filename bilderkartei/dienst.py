"""Womit verschlagwortet wird – Claude oder ein lokales Modell.

Die Stelle, die entscheidet. Es gibt genau eine: Zwei Stellen, die
dieselbe Wahl treffen, laufen auseinander, und dann verschlagwortet die
Oberfläche mit dem einen Dienst und der Stapel mit dem anderen.

Ein eigenes Modul, weil es beide kennen muss – läge die Entscheidung in
`verschlagwortung`, entstünde ein Importkreis mit `lokal`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import lokal, pfade, verschlagwortung, zugang
from .sprache import _

#: Wo die Wahl liegt.
EINSTELLUNGSDATEI = "dienst.json"

CLAUDE = "claude"
LOKAL = "lokal"


@dataclass(frozen=True)
class Wahl:
    """Welcher Dienst, mit welchem Modell."""

    art: str = CLAUDE
    modell: str = ""

    @property
    def ist_lokal(self) -> bool:
        return self.art == LOKAL

    @property
    def modellname(self) -> str:
        if self.modell:
            return self.modell
        return lokal.MODELL if self.ist_lokal else verschlagwortung.MODELL

    @property
    def kostet(self) -> bool:
        return not self.ist_lokal

    def als_satz(self) -> str:
        if self.ist_lokal:
            return _("Lokales Modell {modell} – kostenlos, dafür "
                     "langsamer").format(modell=self.modellname)
        return _("Claude {modell} – kostet, dafür besser und "
                 "schneller").format(modell=self.modellname)


def laden(ordner: Path | None = None) -> Wahl:
    """Die gemerkte Wahl. Vorgabe ist Claude."""
    ziel = (ordner or pfade.einstellungen_dir()) / EINSTELLUNGSDATEI
    try:
        inhalt = json.loads(ziel.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return Wahl()
    if not isinstance(inhalt, dict):
        return Wahl()
    art = str(inhalt.get("art", CLAUDE))
    return Wahl(
        art=art if art in (CLAUDE, LOKAL) else CLAUDE,
        modell=str(inhalt.get("modell", "")),
    )


def speichern(wahl: Wahl, ordner: Path | None = None) -> Path:
    ziel_ordner = pfade.anlegen(ordner or pfade.einstellungen_dir())
    ziel = ziel_ordner / EINSTELLUNGSDATEI
    daneben = ziel.with_name(ziel.name + ".neu")
    daneben.write_text(
        json.dumps({"art": wahl.art, "modell": wahl.modell}, indent=2) + "\n",
        encoding="utf-8",
    )
    daneben.replace(ziel)
    return ziel


def vorschlag() -> Wahl:
    """Was sinnvoll ist, bevor jemand etwas eingestellt hat.

    Läuft schon ein lokales Modell, ist das die freundlichere Vorgabe –
    es kostet nichts, und wer Ollama betreibt, hat sich dafür
    entschieden. Sonst Claude.
    """
    if lokal.laeuft():
        vorhandene = lokal.modelle()
        return Wahl(LOKAL, vorhandene[0] if vorhandene else lokal.MODELL)
    return Wahl(CLAUDE)


def bereit(wahl: Wahl | None = None) -> tuple[bool, str]:
    """Ob losgelegt werden kann – und wenn nicht, woran es fehlt."""
    wahl = wahl or laden()
    if wahl.ist_lokal:
        if not lokal.laeuft():
            return False, (
                _("Das lokale Modell ist nicht erreichbar.")
                + "\n\n"
                + lokal.einrichtung()
            )
        return True, ""
    if not zugang.vorhanden():
        return False, _("Es ist kein Zugangsschlüssel hinterlegt.")
    return True, ""


def werk(wahl: Wahl | None = None):
    """Den Verschlagworter für die gewählte Art.

    Beide haben dieselbe Schnittstelle – `einzeln(vorschau)` und
    `kosten_bisher()`. Wer das hier aufruft, muss nicht wissen, welcher
    es geworden ist.
    """
    wahl = wahl or laden()
    if wahl.ist_lokal:
        return lokal.LokalerVerschlagworter(modell=wahl.modellname)
    return verschlagwortung.Verschlagworter(modell=wahl.modellname)


def stapelwerk(wahl: Wahl | None = None):
    """Das Stapelwerk – nur bei Claude. Lokal gibt es keine Stapel.

    Ein lokales Modell rechnet ohnehin eines nach dem anderen; ein
    Stapel wäre dort nur eine Warteschlange ohne Preisvorteil.
    """
    wahl = wahl or laden()
    if wahl.ist_lokal:
        return None
    return verschlagwortung.Stapelwerk(modell=wahl.modellname)
