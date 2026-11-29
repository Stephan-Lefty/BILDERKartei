"""Aus der Icon-Vorlage die Größen erzeugen, die ein Programm braucht.

Die Vorlage ist `assets/BILDERKartei.png` – ein blaues, abgerundetes Quadrat
mit Bild, Etikett und Ordner darin, auf schwarzem Grund mit Leuchtschein.
Gebraucht wird daraus etwas anderes: freigestellte, quadratische Symbole in
den Größen, die Fensterverwaltungen und Paketformate verlangen.

**Erzeugt statt gepflegt.** Neun Dateien von Hand zuzuschneiden heißt, dass
spätestens bei der zweiten Änderung eine davon abweicht – und auffallen würde
das in der kleinsten Größe, die sich niemand ansieht. Wer die Vorlage ändert,
lässt dieses Skript erneut laufen.

    python3 werkzeuge/icon.py

**Was hier bewusst wegfällt:** der schwarze Grund und der Leuchtschein. Ein
Icon wird vor beliebigem Hintergrund angezeigt – in einer hellen Leiste, in
einem dunklen Menü, auf einem Bild. Ein mitgelieferter Schein sieht dort
jeweils wie ein Fehler aus. Die Kante des Quadrats ist scharf und übernimmt
diese Aufgabe allein.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bilderkartei import farben  # noqa: E402 – erst nach dem Pfad möglich

WURZEL = Path(__file__).resolve().parent.parent
VORLAGE = WURZEL / "assets" / "BILDERKartei.png"
ZIELORDNER = WURZEL / "assets" / "icons"

#: Das Quadrat in der Vorlage (1536x1024), festgelegt am 29.11.2026.
#:
#: **Diese Zahlen sind nicht gemessen, sondern am Bild abgelesen** - und das
#: hat einen Grund, der hier stehen bleiben soll: Die Vorlage hat *keine*
#: scharfe Kante. Das Quadrat ist weichgezeichnet in einen Leuchtschein
#: übergeblendet, der dieselbe Farbe trägt. Ein Gradientenscan findet dort
#: nichts, und jede Schwellwertmessung liefert je nach Zeile einen anderen
#: Wert (zwischen 963 und 1073 Punkten Breite). Wer hier nachbessern will,
#: ändert die Zahlen und sieht sich das Ergebnis an - messen führt in die Irre.
#:
#: Lieber einen Hauch zu knapp als zu weit: Was fehlt, deckt die Eckrundung
#: ohnehin ab; was zu viel ist, bringt schwarzen Grund ins Icon.
QUADRAT_LINKS = 285
QUADRAT_OBEN = 35
QUADRAT_KANTE = 960

#: Eckradius als Anteil der Kantenlänge. Durch Augenschein bestimmt: Bei 0,14
#: und 0,18 blieben schwarze Zwickel in den Ecken stehen, bei 0,26 wird die
#: Form runder als die Vorlage. 0,22 deckt den schwarzen Grund und trifft die
#: Silhouette.
ECKRADIUS_ANTEIL = 0.22

#: Die Größen, die gebraucht werden. 16 bis 512 deckt Fensterleisten,
#: Startmenüs und Software-Verwaltungen ab; 256 ist das, was AppStream und
#: die meisten Paketformate sehen wollen.
GROESSEN = (16, 22, 24, 32, 48, 64, 128, 256, 512)

#: Welche Größen in die Windows-Datei wandern. Mehr als nötig bläht sie auf -
#: MailBurgs .ico mit allen Größen wiegt 370 KB.
ICO_GROESSEN = (16, 24, 32, 48, 64, 128, 256)

#: Ab dieser Kantenlänge wird nachgeschärft. Kleine Symbole verlieren beim
#: Verkleinern Kontur; ganz große brauchen es nicht.
SCHAERFEN_BIS = 48


def _zuschneiden(vorlage: Image.Image) -> Image.Image:
    """Das Quadrat aus der Vorlage holen, ohne Schein und schwarzen Grund."""
    kasten = (
        QUADRAT_LINKS,
        QUADRAT_OBEN,
        QUADRAT_LINKS + QUADRAT_KANTE,
        QUADRAT_OBEN + QUADRAT_KANTE,
    )
    if kasten[2] > vorlage.width or kasten[3] > vorlage.height:
        raise SystemExit(
            f"Die Vorlage ist {vorlage.width}x{vorlage.height} und damit kleiner "
            f"als der erwartete Zuschnitt {kasten}. Wurde sie ersetzt? Dann "
            "gehören die QUADRAT_-Werte oben neu festgelegt."
        )
    return vorlage.convert("RGBA").crop(kasten)


def _auf_palette(quadrat: Image.Image) -> Image.Image:
    """Den Verlauf der Vorlage durch den Verlauf der Palette ersetzen.

    Die Vorlage trägt einen eigenen Blauverlauf (#0177f8 nach #0137c1), der
    dem der Palette ähnelt und ein paar Nuancen danebenliegt. Nebeneinander
    sieht man das, einzeln nicht - und genau deshalb gehört es korrigiert:
    Ein Icon, dessen Blau nicht das Blau der Oberfläche ist, sieht nach
    Versehen aus. Entschieden am 2026-11-29.

    **Der Rotkanal ist die Maske.** Im Blau der Vorlage liegt er bei 1 bis 2,
    im Weiß der Formen bei 254. Damit lassen sich die weißen Flächen samt
    ihren weichen Kanten exakt trennen, ohne an den Rändern Treppen oder
    Farbsäume zu erzeugen - eine Schwellwertmaske täte beides.

    Der Verlauf verläuft senkrecht über die volle Höhe, von `BLAU_HELL` oben
    nach `BLAU_TIEF` unten. Das ist keine Geschmacksfrage, sondern steht so
    in `assets/farben.md`.
    """
    kante = quadrat.width
    oben, unten = farben.rgb(farben.BLAU_HELL), farben.rgb(farben.BLAU_TIEF)

    verlauf = Image.new("RGB", (1, kante))
    for y in range(kante):
        anteil = y / max(kante - 1, 1)
        verlauf.putpixel(
            (0, y),
            tuple(round(o + (u - o) * anteil) for o, u in zip(oben, unten)),
        )
    grund = verlauf.resize((kante, kante), Image.BILINEAR).convert("RGBA")

    weiss = Image.new("RGBA", (kante, kante), (255, 255, 255, 255))
    weiss.putalpha(quadrat.convert("RGBA").getchannel("R"))
    grund.alpha_composite(weiss)
    return grund


def _maske(kante: int) -> Image.Image:
    """Ein abgerundetes Quadrat als Alphakanal.

    Gezeichnet wird vierfach vergrößert und dann verkleinert. Pillow kann
    keine Kanten glätten; ohne diesen Umweg sind die Rundungen treppig, und
    das sieht man bei 512 Punkten sofort.
    """
    gross = kante * 4
    maske = Image.new("L", (gross, gross), 0)
    ImageDraw.Draw(maske).rounded_rectangle(
        (0, 0, gross - 1, gross - 1),
        radius=round(gross * ECKRADIUS_ANTEIL),
        fill=255,
    )
    return maske.resize((kante, kante), Image.LANCZOS)


def _in_groesse(quadrat: Image.Image, kante: int) -> Image.Image:
    """Eine einzelne Größe erzeugen, freigestellt und scharf."""
    bild = quadrat.resize((kante, kante), Image.LANCZOS)
    if kante <= SCHAERFEN_BIS:
        from PIL import ImageEnhance

        bild = ImageEnhance.Sharpness(bild).enhance(1.4)
    bild.putalpha(_maske(kante))
    return bild


def bauen() -> list[Path]:
    """Alle Größen erzeugen und die geschriebenen Dateien zurückgeben."""
    if not VORLAGE.exists():
        raise SystemExit(f"Die Vorlage fehlt: {VORLAGE}")

    with Image.open(VORLAGE) as geoeffnet:
        quadrat = _auf_palette(_zuschneiden(geoeffnet))

    ZIELORDNER.mkdir(parents=True, exist_ok=True)
    geschrieben: list[Path] = []

    for kante in GROESSEN:
        ziel = ZIELORDNER / f"bilderkartei-{kante}.png"
        _in_groesse(quadrat, kante).save(ziel, "PNG", optimize=True)
        geschrieben.append(ziel)

    # Windows braucht eine einzelne Datei mit mehreren Größen darin.
    ico = WURZEL / "assets" / "bilderkartei.ico"
    _in_groesse(quadrat, 256).save(
        ico, "ICO", sizes=[(k, k) for k in ICO_GROESSEN]
    )
    geschrieben.append(ico)

    # Der Name ohne Zahl ist der, auf den Desktop-Datei und AppStream zeigen.
    haupt = ZIELORDNER / "bilderkartei.png"
    _in_groesse(quadrat, 512).save(haupt, "PNG", optimize=True)
    geschrieben.append(haupt)

    return geschrieben


def main() -> int:
    dateien = bauen()
    for datei in dateien:
        groesse = datei.stat().st_size
        print(f"  {datei.relative_to(WURZEL)}  ({groesse:,} Bytes)".replace(",", "."))
    print(f"\n{len(dateien)} Dateien aus {VORLAGE.name} erzeugt.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
