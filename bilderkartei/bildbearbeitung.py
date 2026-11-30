"""Das Bild im eigenen Bildbearbeitungsprogramm öffnen.

BILDERKartei bearbeitet keine Bilder. Es verschlagwortet sie und findet sie
wieder – und wenn man eines gefunden hat, will man es in dem Programm öffnen,
mit dem man ohnehin arbeitet. Welches das ist, entscheidet der Anwender.

**Ein Programm für alles – und optional eines für RAW.** Die Vorgabe ist eine
einzige Wahl: Wer darktable einrichtet, bekommt darktable, bei einer Rohdatei
genauso wie bei einem JPEG. Wer es anders will, kann zusätzlich ein eigenes
Programm für Rohdaten hinterlegen; bleibt das leer, gilt überall das erste.

Die Reihenfolge ist Absicht. Zwei gleichrangige Felder zwängen jeden zu zwei
Entscheidungen, auch den, dem eine reicht. Ein Hauptprogramm mit einer
Ausnahme daneben verlangt nur dann eine zweite Entscheidung, wenn jemand sie
treffen will.

**Es wird immer das Original geöffnet, nie eine Kopie.** Das ist die
Grundentscheidung des Programms, und sie hat hier eine Folge, die benannt
gehört: Wer in GIMP ein JPEG bearbeitet und speichert, verändert sein
Original. RAW-Entwickler wie darktable und RawTherapee schreiben ihre
Änderungen dagegen in eine Begleitdatei und lassen die Rohdatei unberührt.
Die Oberfläche sagt das beim Einrichten.

**Gefunden wird, nicht geraten.** Die Programme liegen auf jedem System
anders, und ein geratener Pfad ist schlimmer als keiner: Er sieht eingerichtet
aus und tut nichts.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import pfade, werkzeuge
from .sprache import _

#: Wo die Wahl des Anwenders liegt.
EINSTELLUNGSDATEI = "bildbearbeitung.json"


@dataclass(frozen=True)
class Programm:
    """Ein Bildbearbeitungsprogramm, so wie es gestartet wird."""

    name: str
    befehl: tuple[str, ...]
    #: Ob es Rohdaten entwickeln kann. Nur für die Reihenfolge der
    #: Vorschlagsliste - ein Programm, das auch RAW öffnet, ist die
    #: sicherere Vorauswahl, wenn es nur eine Wahl gibt.
    kann_roh: bool = True
    #: Ob es Änderungen in eine Begleitdatei schreibt statt ins Original.
    #: Wird dem Anwender beim Einrichten gesagt, nicht verschwiegen.
    schont_original: bool = False

    def startbar(self) -> bool:
        if not self.befehl:
            return False
        erstes = self.befehl[0]
        # Unter macOS steht in befehl[0] »open« und der Pfad zur .app dahinter.
        if erstes == "open" and len(self.befehl) >= 3:
            return Path(self.befehl[2]).exists()
        return Path(erstes).exists() or werkzeuge.pfad_von(erstes) is not None


@dataclass(frozen=True)
class _Kandidat:
    """Wonach gesucht wird, um ein Programm zu finden."""

    name: str
    kann_roh: bool
    schont_original: bool
    #: Name im Suchpfad (Linux, Windows mit PATHEXT).
    befehle: tuple[str, ...] = ()
    #: Unterpfade unterhalb der Programmverzeichnisse von Windows.
    windows_pfade: tuple[str, ...] = ()
    #: Namen von Programmpaketen unter macOS.
    macos_apps: tuple[str, ...] = ()


# Die Liste ist bewusst kurz und bekannt. Wer etwas anderes benutzt, wählt es
# im Einstellungsfenster von Hand - dafür gibt es `aus_pfad()`.
KANDIDATEN: tuple[_Kandidat, ...] = (
    _Kandidat(
        name="darktable",
        kann_roh=True,
        schont_original=True,
        befehle=("darktable",),
        windows_pfade=("darktable/bin/darktable.exe",),
        macos_apps=("darktable.app",),
    ),
    _Kandidat(
        name="RawTherapee",
        kann_roh=True,
        schont_original=True,
        befehle=("rawtherapee",),
        windows_pfade=("RawTherapee/rawtherapee.exe",),
        macos_apps=("RawTherapee.app",),
    ),
    _Kandidat(
        name="digiKam",
        kann_roh=True,
        schont_original=True,
        befehle=("digikam",),
        windows_pfade=("digiKam/digikam.exe",),
        macos_apps=("digikam.app",),
    ),
    _Kandidat(
        name="Affinity Photo",
        kann_roh=True,
        schont_original=False,
        windows_pfade=("Affinity/Photo 2/Photo.exe", "Affinity/Photo/Photo.exe"),
        macos_apps=("Affinity Photo 2.app", "Affinity Photo.app"),
    ),
    _Kandidat(
        name="Adobe Photoshop",
        kann_roh=True,
        schont_original=False,
        windows_pfade=(
            "Adobe/Adobe Photoshop 2026/Photoshop.exe",
            "Adobe/Adobe Photoshop 2025/Photoshop.exe",
        ),
        macos_apps=("Adobe Photoshop 2026/Adobe Photoshop 2026.app",),
    ),
    _Kandidat(
        name="GIMP",
        kann_roh=False,
        schont_original=False,
        befehle=("gimp", "gimp-3.0", "gimp-2.10"),
        windows_pfade=("GIMP 3/bin/gimp-3.0.exe", "GIMP 2/bin/gimp-2.10.exe"),
        macos_apps=("GIMP.app", "GIMP-2.10.app"),
    ),
    _Kandidat(
        name="Krita",
        kann_roh=False,
        schont_original=False,
        befehle=("krita",),
        windows_pfade=("Krita (x64)/bin/krita.exe",),
        macos_apps=("krita.app",),
    ),
    _Kandidat(
        name="IrfanView",
        kann_roh=False,
        schont_original=False,
        windows_pfade=("IrfanView/i_view64.exe", "IrfanView/i_view32.exe"),
    ),
)


def _windows_grundordner() -> list[Path]:
    """Die Programmverzeichnisse, in denen Windows Software ablegt."""
    namen = ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "LOCALAPPDATA")
    ordner: list[Path] = []
    for name in namen:
        if wert := os.environ.get(name, "").strip():
            ordner.append(Path(wert))
            if name == "LOCALAPPDATA":
                ordner.append(Path(wert) / "Programs")
    return ordner


def _suchen(kandidat: _Kandidat) -> Programm | None:
    """Einen einzelnen Kandidaten auf diesem System finden."""
    for name in kandidat.befehle:
        if (ort := werkzeuge.pfad_von(name)) is not None:
            return Programm(kandidat.name, (ort,), kandidat.kann_roh, kandidat.schont_original)

    if sys.platform == "win32":
        for grund in _windows_grundordner():
            for teil in kandidat.windows_pfade:
                if (ort := grund / teil).exists():
                    return Programm(
                        kandidat.name, (str(ort),), kandidat.kann_roh, kandidat.schont_original
                    )

    if sys.platform == "darwin":
        for grund in (Path("/Applications"), Path.home() / "Applications"):
            for app in kandidat.macos_apps:
                if (ort := grund / app).exists():
                    # »open -a« ist der von Apple vorgesehene Weg. Die Binärdatei
                    # im Paket direkt zu starten umgeht das Fenstersystem und
                    # führt bei manchen Programmen zu einem Fenster ohne Menü.
                    return Programm(
                        kandidat.name,
                        ("open", "-a", str(ort)),
                        kandidat.kann_roh,
                        kandidat.schont_original,
                    )
    return None


def gefundene() -> list[Programm]:
    """Alle Bildbearbeitungsprogramme, die auf diesem Rechner liegen.

    Rohdatenfähige zuerst: Weil es nur eine Wahl gibt, ist ein Programm, das
    auch RAW öffnet, die verlässlichere Vorauswahl.
    """
    treffer = [p for k in KANDIDATEN if (p := _suchen(k)) is not None]
    return sorted(treffer, key=lambda p: (not p.kann_roh, p.name))


def aus_pfad(pfad: Path, name: str = "") -> Programm:
    """Ein selbst gewähltes Programm.

    Für alles, was nicht in `KANDIDATEN` steht. Über die Fähigkeiten eines
    fremden Programms wird nichts behauptet: `kann_roh` ist wahr, weil der
    Anwender es ausgewählt hat und es besser weiß als diese Liste, und
    `schont_original` ist falsch, weil das die vorsichtigere Annahme ist.
    """
    if sys.platform == "darwin" and pfad.suffix == ".app":
        befehl: tuple[str, ...] = ("open", "-a", str(pfad))
    else:
        befehl = (str(pfad),)
    return Programm(
        name=name or pfad.stem,
        befehl=befehl,
        kann_roh=True,
        schont_original=False,
    )


# -- Die Wahl des Anwenders ------------------------------------------------


@dataclass
class Wahl:
    """Was der Anwender eingerichtet hat.

    `programm` gilt für alle Bilder. `fuer_roh` ist die Ausnahme und darf leer
    bleiben – dann öffnet auch eine Rohdatei im Hauptprogramm.
    """

    programm: Programm | None = None
    fuer_roh: Programm | None = None

    def passend_fuer(self, ist_roh: bool) -> Programm | None:
        """Das Programm für dieses Bild.

        Die Ausnahme greift nur, wenn sie gesetzt *und* das Bild eine Rohdatei
        ist. Sonst gilt immer das Hauptprogramm – auch dann, wenn nur die
        Ausnahme eingerichtet wurde und das Hauptprogramm fehlt, denn ein
        Knopf, der bei manchen Bildern nichts tut, ist schlimmer als einer,
        der ein vielleicht unpassendes Programm startet und es sagen lässt.
        """
        if ist_roh and self.fuer_roh is not None:
            return self.fuer_roh
        return self.programm or self.fuer_roh

    @property
    def eingerichtet(self) -> bool:
        return self.programm is not None or self.fuer_roh is not None


def _als_text(programm: Programm | None) -> dict | None:
    if programm is None:
        return None
    return {
        "name": programm.name,
        "befehl": list(programm.befehl),
        "kann_roh": programm.kann_roh,
        "schont_original": programm.schont_original,
    }


def _aus_text(roh: object) -> Programm | None:
    if not isinstance(roh, dict):
        return None
    befehl = roh.get("befehl")
    if not isinstance(befehl, list) or not befehl:
        return None
    if not all(isinstance(teil, str) for teil in befehl):
        return None
    return Programm(
        name=str(roh.get("name", "")) or Path(befehl[0]).stem,
        befehl=tuple(befehl),
        kann_roh=bool(roh.get("kann_roh", True)),
        schont_original=bool(roh.get("schont_original", False)),
    )


def laden(ordner: Path | None = None) -> Wahl:
    """Die gemerkte Wahl lesen. Fehlt sie, ist nichts eingerichtet.

    Eine kaputte Einstellungsdatei führt zu einer leeren Wahl und nicht zu
    einem Absturz - aber auch nicht zu einem stillen Zurückfallen auf
    irgendein gefundenes Programm. Wer eingestellt hat, dass Bilder in
    darktable aufgehen, soll nicht ohne Vorwarnung in GIMP landen.
    """
    ziel = (ordner or pfade.einstellungen_dir()) / EINSTELLUNGSDATEI
    try:
        inhalt = json.loads(ziel.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return Wahl()
    if not isinstance(inhalt, dict):
        return Wahl()
    return Wahl(
        programm=_aus_text(inhalt.get("programm")),
        fuer_roh=_aus_text(inhalt.get("fuer_roh")),
    )


def speichern(wahl: Wahl, ordner: Path | None = None) -> Path:
    """Die Wahl merken.

    Geschrieben wird erst daneben und dann umbenannt. Ein Absturz mitten im
    Schreiben hinterließe sonst eine halbe Datei, und beim nächsten Start
    wäre die Einstellung weg, ohne dass jemand etwas angefasst hat.
    """
    ziel_ordner = pfade.anlegen(ordner or pfade.einstellungen_dir())
    ziel = ziel_ordner / EINSTELLUNGSDATEI
    daneben = ziel.with_name(ziel.name + ".neu")
    daneben.write_text(
        json.dumps(
            {"programm": _als_text(wahl.programm), "fuer_roh": _als_text(wahl.fuer_roh)},
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    daneben.replace(ziel)
    return ziel


def vorschlag() -> Wahl:
    """Eine Vorauswahl aus dem, was auf dem Rechner liegt.

    Vorgeschlagen wird nur das Hauptprogramm – die RAW-Ausnahme bleibt leer,
    weil sie eine bewusste Entscheidung ist und keine, die ein Programm für
    jemanden trifft. Gespeichert wird der Vorschlag erst, wenn der Anwender
    ihn bestätigt: Was vorgeschlagen wird, muss sichtbar sein, bevor es gilt.
    """
    return Wahl(programm=next(iter(gefundene()), None))


class NichtGestartet(RuntimeError):
    """Das Programm ließ sich nicht starten – mit dem Grund im Text."""


def oeffnen(programm: Programm, bild: Path) -> None:
    """Ein Bild im gewählten Programm öffnen.

    Es wird nicht gewartet: Ein Bildbearbeitungsprogramm läuft Minuten oder
    Stunden, und BILDERKartei soll weiter benutzbar bleiben.

    Der Befehl geht als Liste an das Betriebssystem, nie als Zeile durch eine
    Shell. Ein Dateiname mit Leerzeichen, Anführungszeichen oder einem
    Semikolon ist sonst eine offene Tür - und in einem Bildarchiv heißen
    Dateien, wie sie wollen.
    """
    if not bild.exists():
        raise NichtGestartet(
            _("Die Bilddatei liegt nicht mehr an ihrem Platz:") + f"\n{bild}"
        )
    if not programm.startbar():
        raise NichtGestartet(
            _("{name} ist an seinem gemerkten Ort nicht mehr zu finden.").format(
                name=programm.name
            )
            + "\n"
            + _("Bitte unter »Einstellungen« erneut auswählen.")
        )
    try:
        subprocess.Popen(  # noqa: S603 – Liste, keine Shell
            [*programm.befehl, str(bild)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            startupinfo=werkzeuge._startinfo(),
        )
    except OSError as fehler:
        raise NichtGestartet(
            _("{name} ließ sich nicht starten: {grund}").format(
                name=programm.name, grund=fehler
            )
        ) from fehler
