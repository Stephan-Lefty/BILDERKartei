"""Die Kartei sichern – und jede Sicherung sofort nachlesen.

**Niemals mit einer Dateikopie.** Eine laufende SQLite-Datenbank besteht aus
der Hauptdatei *und* einem Schreibprotokoll; wer sie mit `cp`, `copy` oder
`shutil.copy2` wegsichert, erwischt beide zu verschiedenen Zeitpunkten. Das
Ergebnis sieht aus wie eine Sicherung, ist in sich widersprüchlich und fällt
erst beim Zurücksichern auf – also dann, wenn das Original schon weg ist.
Genau das ist bei MailBurg passiert: Eine Sicherung meldete »Kette heil« und
hatte Einträge ohne die zugehörigen Dateien.

`sqlite3.Connection.backup()` macht es richtig. Es läuft über dieselbe
Sperrlogik wie jeder andere Zugriff und liefert einen in sich stimmigen
Stand, auch wenn nebenher geschrieben wird.

**Und jede Sicherung wird sofort gelesen.** Eine Sicherung, die nie
zurückgelesen wurde, ist eine Hoffnung. Die Probe kostet Bruchteile einer
Sekunde und findet genau den Fall, der sonst erst im Ernstfall auffällt.

**Ausgedünnt wird nach Alter, nicht nach Anzahl.** »Die letzten zehn« heißt
bei täglicher Benutzung zehn Tage und bei monatlicher zehn Monate – also
gerade dann wenig Rückgriff, wenn viel passiert. Behalten werden deshalb
alle aus der jüngsten Zeit, dann eine je Tag, dann eine je Monat.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import pfade
from .datenbank import SCHEMA_FASSUNG
from .sprache import _

#: Muster der Dateinamen. Der Zeitstempel steht vorn, damit eine
#: alphabetische Sortierung zugleich eine zeitliche ist.
NAMENSMUSTER = "kartei-%Y-%m-%d_%H%M%S.sqlite"

#: Wie ausgedünnt wird: alles aus den letzten Stunden behalten, danach
#: eine je Tag, danach eine je Monat.
ALLE_BEHALTEN_STUNDEN = 48
TAEGLICH_BEHALTEN_TAGE = 30


class SicherungFehlgeschlagen(RuntimeError):
    """Die Sicherung ist nicht entstanden oder nicht lesbar."""


@dataclass(frozen=True)
class Ergebnis:
    """Was bei einer Sicherung herausgekommen ist."""

    datei: Path
    bytes_gross: int
    bilder: int
    geprueft: bool
    entfernt: tuple[Path, ...] = ()

    @property
    def lesbar(self) -> str:
        mb = self.bytes_gross / (1024 * 1024)
        return f"{self.datei.name} ({mb:.1f} MB, {self.bilder} Bilder)"


def _zeit_aus_name(datei: Path) -> datetime | None:
    """Den Zeitstempel aus dem Dateinamen lesen.

    Aus dem Namen und nicht aus der Dateizeit: Ein Kopieren auf eine andere
    Platte setzt die Dateizeit neu, der Name überlebt das.
    """
    try:
        roh = datetime.strptime(datei.name, NAMENSMUSTER)
    except ValueError:
        return None
    return roh.replace(tzinfo=timezone.utc)


def vorhandene(ordner: Path | None = None) -> list[Path]:
    """Alle Sicherungen, neueste zuerst."""
    ziel = ordner or pfade.sicherungen_dir()
    if not ziel.is_dir():
        return []
    passende = [d for d in ziel.glob("kartei-*.sqlite") if _zeit_aus_name(d)]
    return sorted(passende, reverse=True)


def pruefen(datei: Path) -> int:
    """Eine Sicherung aufmachen und nachsehen. Gibt die Bildzahl zurück.

    Geprüft werden drei Dinge, und alle drei sind schon einmal irgendwo
    schiefgegangen: ob die Datei überhaupt eine Datenbank ist, ob SQLite
    sie für heil hält, und ob die Tabellen darin stehen, die das Programm
    erwartet. Eine Datei der richtigen Größe mit dem richtigen Namen ist
    noch keine Sicherung.
    """
    if not datei.is_file():
        raise SicherungFehlgeschlagen(
            _("Die Sicherung fehlt: {datei}").format(datei=datei)
        )
    if datei.stat().st_size == 0:
        raise SicherungFehlgeschlagen(
            _("Die Sicherung ist leer: {datei}").format(datei=datei)
        )

    verbindung = sqlite3.connect(f"file:{datei}?mode=ro", uri=True)
    try:
        verbindung.row_factory = sqlite3.Row
        befund = verbindung.execute("PRAGMA integrity_check").fetchone()[0]
        if befund != "ok":
            raise SicherungFehlgeschlagen(
                _("SQLite beanstandet die Sicherung {name}: {befund}").format(
                    name=datei.name, befund=befund
                )
            )
        fassung = verbindung.execute("PRAGMA user_version").fetchone()[0]
        if fassung > SCHEMA_FASSUNG:
            raise SicherungFehlgeschlagen(
                _("Die Sicherung {name} stammt aus einer neueren Fassung "
                  "(Schema {hat}, dieses Programm kann {kann}).").format(
                    name=datei.name, hat=fassung, kann=SCHEMA_FASSUNG
                )
            )
        tabellen = {
            z["name"]
            for z in verbindung.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        fehlend = {"bild", "fundort", "tag", "bild_tag", "kategorie"} - tabellen
        if fehlend:
            raise SicherungFehlgeschlagen(
                _("In der Sicherung {name} fehlen Tabellen: {liste}").format(
                    name=datei.name, liste=", ".join(sorted(fehlend))
                )
            )
        return int(verbindung.execute("SELECT COUNT(*) FROM bild").fetchone()[0])
    except sqlite3.DatabaseError as fehler:
        raise SicherungFehlgeschlagen(
            _("Die Sicherung {name} lässt sich nicht lesen: {grund}").format(
                name=datei.name, grund=fehler
            )
        ) from fehler
    finally:
        # Ausdrücklich, nicht dem Aufräumer überlassen: Unter Windows
        # scheitert sonst jedes spätere Löschen oder Verschieben.
        verbindung.close()


def anlegen(
    quelle: Path | None = None,
    ordner: Path | None = None,
    jetzt: datetime | None = None,
    ausduennen: bool = True,
) -> Ergebnis:
    """Die Kartei sichern, die Sicherung prüfen und alte ausdünnen.

    `jetzt` ist nur für die Tests da - ohne Angabe gilt die Uhr. Einen
    Zeitpunkt von außen vorgeben zu können, ist der Unterschied zwischen
    einem Test, der das Ausdünnen über Monate prüft, und einem, der dafür
    Monate braucht.
    """
    karteidatei = quelle or pfade.kartei_datei()
    if not karteidatei.is_file():
        raise SicherungFehlgeschlagen(
            _("Es gibt noch keine Kartei zum Sichern: {datei}").format(
                datei=karteidatei
            )
        )

    zielordner = pfade.anlegen(ordner or pfade.sicherungen_dir())
    stempel = (jetzt or datetime.now(timezone.utc)).strftime(NAMENSMUSTER)
    ziel = zielordner / stempel

    # Erst neben das Ziel schreiben, dann umbenennen. Ein Abbruch mitten
    # im Sichern hinterlässt sonst eine halbe Datei mit gültigem Namen -
    # und die sähe in der Liste aus wie eine brauchbare Sicherung.
    daneben = ziel.with_name(ziel.name + ".entsteht")
    daneben.unlink(missing_ok=True)

    von = sqlite3.connect(f"file:{karteidatei}?mode=ro", uri=True)
    nach = sqlite3.connect(daneben)
    try:
        von.backup(nach)
    except sqlite3.Error as fehler:
        raise SicherungFehlgeschlagen(
            _("Das Sichern schlug fehl: {grund}").format(grund=fehler)
        ) from fehler
    finally:
        nach.close()
        von.close()

    try:
        bilder = pruefen(daneben)
    except SicherungFehlgeschlagen:
        # Eine Sicherung, die die Probe nicht besteht, wird nicht abgelegt.
        # Sie stehen zu lassen wäre schlimmer als keine: Wer die Liste
        # ansieht, zählt sie mit.
        daneben.unlink(missing_ok=True)
        raise

    daneben.replace(ziel)
    entfernt = tuple(ausgeduennt(zielordner, jetzt)) if ausduennen else ()

    return Ergebnis(
        datei=ziel,
        bytes_gross=ziel.stat().st_size,
        bilder=bilder,
        geprueft=True,
        entfernt=entfernt,
    )


def _zu_behalten(dateien: list[Path], jetzt: datetime) -> set[Path]:
    """Welche Sicherungen bleiben.

    Alles aus den letzten beiden Tagen, danach die jeweils neueste eines
    Tages, nach einem Monat die jeweils neueste eines Monats. Die neueste
    Sicherung bleibt immer - auch wenn sie älter ist als jede Regel, denn
    eine Kartei, die lange nicht benutzt wurde, soll nicht ungesichert
    dastehen.
    """
    behalten: set[Path] = set()
    tage_belegt: set[str] = set()
    monate_belegt: set[str] = set()

    for datei in sorted(dateien, reverse=True):
        zeit = _zeit_aus_name(datei)
        if zeit is None:
            behalten.add(datei)  # fremde Datei: nicht anfassen
            continue
        alter = jetzt - zeit
        if alter <= timedelta(hours=ALLE_BEHALTEN_STUNDEN):
            behalten.add(datei)
        elif alter <= timedelta(days=TAEGLICH_BEHALTEN_TAGE):
            schluessel = zeit.strftime("%Y-%m-%d")
            if schluessel not in tage_belegt:
                tage_belegt.add(schluessel)
                behalten.add(datei)
        else:
            schluessel = zeit.strftime("%Y-%m")
            if schluessel not in monate_belegt:
                monate_belegt.add(schluessel)
                behalten.add(datei)

    if dateien and not behalten:
        behalten.add(max(dateien))
    return behalten


def ausgeduennt(ordner: Path | None = None, jetzt: datetime | None = None) -> list[Path]:
    """Alte Sicherungen entfernen und zurückgeben, welche das waren."""
    ziel = ordner or pfade.sicherungen_dir()
    dateien = vorhandene(ziel)
    if len(dateien) <= 1:
        return []
    behalten = _zu_behalten(dateien, jetzt or datetime.now(timezone.utc))
    entfernt = []
    for datei in dateien:
        if datei in behalten:
            continue
        try:
            datei.unlink()
        except OSError:
            # Eine Sicherung, die sich nicht löschen lässt, ist kein Grund
            # zum Abbruch - sie belegt Platz, mehr nicht.
            continue
        entfernt.append(datei)
    return entfernt


def zuruecksichern(sicherung: Path, ziel: Path | None = None) -> Path:
    """Eine Sicherung zur Kartei machen.

    Die bestehende Kartei wird **nicht** überschrieben, sondern zur Seite
    gelegt. Wer zurücksichert, hat meistens ein Problem – und wenn die
    Sicherung das falsche enthält, soll der Weg zurück offen bleiben.
    """
    bilder = pruefen(sicherung)  # erst nachsehen, dann anfassen
    karteidatei = ziel or pfade.kartei_datei()
    pfade.anlegen(karteidatei.parent)

    if karteidatei.exists():
        stempel = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
        beiseite = karteidatei.with_name(f"{karteidatei.stem}-ersetzt-{stempel}.sqlite")
        karteidatei.replace(beiseite)
        # Das Schreibprotokoll gehört zur alten Kartei und würde zur neuen
        # nicht passen. Es bleibt bei der beiseitegelegten Datei.
        for anhang in ("-wal", "-shm"):
            alt = karteidatei.with_name(karteidatei.name + anhang)
            if alt.exists():
                alt.replace(beiseite.with_name(beiseite.name + anhang))

    # Über die Sicherungsschnittstelle statt per Kopie, damit auch hier
    # ein stimmiger Stand entsteht - und die Quelle unberührt bleibt.
    von = sqlite3.connect(f"file:{sicherung}?mode=ro", uri=True)
    nach = sqlite3.connect(karteidatei)
    try:
        von.backup(nach)
    finally:
        nach.close()
        von.close()

    nachgelesen = pruefen(karteidatei)
    if nachgelesen != bilder:
        raise SicherungFehlgeschlagen(
            _("Nach dem Zurücksichern stehen {jetzt} Bilder in der Kartei, "
              "in der Sicherung waren es {vorher}.").format(
                jetzt=nachgelesen, vorher=bilder
            )
        )
    return karteidatei
