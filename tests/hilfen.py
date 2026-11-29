"""Gemeinsame Hilfen für die Tests.

Als eigenes Modul und nicht als Import aus einer anderen Testdatei: Ein
relativer Import (`from .test_erkennung import ...`) scheitert, sobald die
Tests mit `unittest discover -s tests` geladen werden, weil sie dann kein
Paket bilden. Das kostet beim ersten Lauf auf einem anderen Rechner Zeit
und sieht aus wie ein kaputter Test.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image


def bild_schreiben(ziel: Path, format_: str, groesse: tuple[int, int] = (64, 48)) -> Path:
    """Ein echtes Bild im gewünschten Format ablegen.

    Mit etwas Struktur darin: Eine einfarbige Fläche komprimiert sich auf
    wenige Bytes, und dann prüfen Größen- und Fingerabdrucktests nichts
    Aussagekräftiges mehr.
    """
    bild = Image.new("RGB", groesse, (22, 104, 227))
    for x in range(0, groesse[0], 7):
        for y in range(0, groesse[1], 5):
            bild.putpixel((x, y), (255, 255, 255))
    ziel.parent.mkdir(parents=True, exist_ok=True)
    bild.save(ziel, format_)
    return ziel
