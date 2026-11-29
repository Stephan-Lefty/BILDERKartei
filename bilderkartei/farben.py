"""Die gemeinsame Farbpalette, an einer Stelle.

Sie ist in MailBurg entstanden und gilt seit 2026-08-28 für alle Programme.
Erklärt sind die Farben in [assets/farben.md](../assets/farben.md); hier stehen
nur die Werte, damit Oberfläche, Bilder und Ausgaben nicht jeweils eigene
Zahlen führen.

Warum eine eigene Datei und keine Konstanten im Oberflächencode: Weil die
Palette in mehr als einem Programm gilt. Diese Datei hat keine Abhängigkeiten
und liegt in jedem Repository gleich - Abweichungen nur, wenn ausdrücklich
etwas anderes gesagt wird.

Die Server-Edition-Farben aus MailBurg stehen hier nicht: Sie gehören zu dessen
rotem Wappen, nicht zur gemeinsamen Palette.
"""

from __future__ import annotations

# -- Blau, die Leitfarbe ---------------------------------------------------

BLAU_HELL = "#0e8af6"    # oberes Ende des Verlaufs im Icon
BLAU = "#1668e3"         # Flächen, Knöpfe, Hervorhebungen
BLAU_TIEF = "#0047a7"    # unteres Ende des Verlaufs im Icon
BLAU_DUNKEL = "#0d3a8a"  # Ränder und Schatten auf blauem Grund
BLAU_NACHT = "#0d2141"   # Hintergründe im dunklen Thema
BLAU_LEUCHT = "#6cb6ff"  # Verweise auf dunklem Grund; auf hellem zu blass

# -- Grau, alles andere ----------------------------------------------------

GRAU_PAPIER = "#f7f9fc"  # Seitenhintergrund, helles Thema
GRAU_HELL = "#d6dde8"    # Linien, Trenner, Rahmen
GRAU_MITTE = "#97a1ad"   # zurückgenommener Text auf *dunklem* Grund
# Für zurückgenommenen Text auf hellem Grund. GRAU_MITTE taugt dort nicht:
# Auf GRAU_PAPIER erreicht es nur 2,48 Kontrast und verfehlt damit sogar die
# 3,0 für große Schrift. Aufgefallen ist das nicht beim Hinsehen, sondern
# durch den Test - solche Werte sieht man nicht, man rechnet sie. Auf hellem
# Grund kommt dieser Ton auf 4,75 und ist damit auch für Fließtext zulässig.
GRAU_LEISE = "#667080"
GRAU = "#5b6672"         # Fließtext auf hellem Grund
GRAU_DUNKEL = "#3a4048"  # Überschriften
GRAU_KOHLE = "#2b323c"   # Flächen im dunklen Thema
GRAU_NACHT = "#20262f"   # Seitenhintergrund, dunkles Thema
WEISS = "#ffffff"

# -- Signalfarben ----------------------------------------------------------
#
# Sparsam verwenden. Sie sagen »hier ist etwas passiert«, und das verlieren
# sie, sobald sie zur Dekoration werden.

ROT = "#c62828"         # Fehler, Gescheitertes
ROT_HELL = "#ef9a9a"    # dasselbe auf dunklem Grund
GRUEN = "#2e7d32"       # Erledigtes, Gesendetes
GRUEN_HELL = "#81c784"  # dasselbe auf dunklem Grund

#: Der Verlauf des Icons, von oben nach unten.
ICON_VERLAUF = (BLAU_HELL, BLAU_TIEF)


def rgb(farbe: str) -> tuple[int, int, int]:
    """»#1668e3« zu (22, 104, 227) – für Bildbearbeitung und Kontrastrechnung."""
    roh = farbe.lstrip("#")
    if len(roh) == 3:
        roh = "".join(z * 2 for z in roh)
    if len(roh) != 6:
        raise ValueError(f"Keine Farbe im Format #rrggbb: {farbe!r}")
    return int(roh[0:2], 16), int(roh[2:4], 16), int(roh[4:6], 16)


def _helligkeit(farbe: str) -> float:
    """Relative Helligkeit nach WCAG 2.1."""

    def kanal(wert: int) -> float:
        anteil = wert / 255
        return anteil / 12.92 if anteil <= 0.03928 else ((anteil + 0.055) / 1.055) ** 2.4

    r, g, b = (kanal(k) for k in rgb(farbe))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def kontrast(vorne: str, hinten: str) -> float:
    """Kontrastverhältnis zweier Farben, 1 bis 21.

    WCAG verlangt 4.5 für Fließtext und 3.0 für große Schrift. Die Prüfung
    steht in den Tests, weil man diese Zahlen nicht sieht, sondern rechnet.
    """
    hell, dunkel = sorted((_helligkeit(vorne), _helligkeit(hinten)), reverse=True)
    return (hell + 0.05) / (dunkel + 0.05)
