#!/usr/bin/env bash
#
# BILDERKartei unter Linux einrichten – mit Menüeintrag und Symbol.
#
#     ./install.sh              einrichten oder aktualisieren
#     ./install.sh --entfernen  wieder entfernen
#
# **Qt kommt aus der Distribution, nicht aus pip.** Die venv wird mit
# --system-site-packages angelegt, damit PySide6 und Pillow die Pakete des
# Systems sind. Das spart nicht nur 150 MB: Qt bekommt so seine
# Sicherheitsupdates über die Paketverwaltung, und es gibt keine zweite
# Qt-Fassung, die sich mit der ersten um Bibliotheken streitet.
#
# **Entfernen gehört dazu.** Der Rückweg wird sonst gebaut und nie benutzt,
# bis ihn jemand braucht.

set -euo pipefail

PROGRAMM="BILDERKartei"
KURZ="bilderkartei"
KENNUNG="org.bilderkartei.BILDERKartei"

QUELLE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ZIEL="${XDG_DATA_HOME:-$HOME/.local/share}/$KURZ"
VENV="$ZIEL/venv"
STARTER="$HOME/.local/bin/$KURZ"
MENUE="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
SYMBOLE="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
METADATEN="${XDG_DATA_HOME:-$HOME/.local/share}/metainfo"

blau()  { printf '\033[1;34m%s\033[0m\n' "$*"; }
gruen() { printf '\033[1;32m%s\033[0m\n' "$*"; }
gelb()  { printf '\033[1;33m%s\033[0m\n' "$*"; }
rot()   { printf '\033[1;31m%s\033[0m\n' "$*" >&2; }

# -- Entfernen -------------------------------------------------------------

if [[ "${1:-}" == "--entfernen" ]]; then
    blau "$PROGRAMM wird entfernt."
    # NUR die Umgebung, nicht $ZIEL! Darin liegt auch die Kartei samt
    # Sicherungen. Der erste Entwurf löschte $ZIEL und meldete zwei
    # Zeilen später, die Kartei sei nicht angetastet worden - eine
    # Meldung, die das Gegenteil dessen sagt, was das Skript tut. Gesehen
    # hat das nur der Probelauf des Rückwegs; dieselbe Lehre wie bei
    # MailBurg, wo der Restore gebaut und nie benutzt wurde.
    rm -rf "$VENV"
    # Der Zwischenspeicher der Vorschaubilder darf weg: Er ist jederzeit
    # neu herstellbar und enthält nichts, was nicht auch im Archiv
    # stünde. Ihn liegen zu lassen hieße, nach dem Entfernen tausende
    # Dateien im Cache-Ordner zu hinterlassen, von denen niemand mehr
    # weiß, wozu sie gehören.
    rm -rf "${XDG_CACHE_HOME:-$HOME/.cache}/bilderkartei"
    rm -f  "$STARTER" "$MENUE/$KENNUNG.desktop" "$METADATEN/$KENNUNG.metainfo.xml"
    find "$SYMBOLE" -name "$KURZ.png" -delete 2>/dev/null || true
    command -v update-desktop-database >/dev/null && update-desktop-database "$MENUE" 2>/dev/null || true
    command -v gtk-update-icon-cache  >/dev/null && gtk-update-icon-cache -qtf "$SYMBOLE" 2>/dev/null || true
    gruen "Entfernt."
    echo
    # Was *nicht* mitgelöscht wird, gehört genannt. Eine Kartei mit der
    # Arbeit mehrerer Stunden still wegzuwerfen, weil jemand das Programm
    # deinstalliert, wäre nicht wiedergutzumachen.
    if [[ -e "$ZIEL/kartei.sqlite" ]]; then
        gelb "Ihre Kartei wurde nicht gelöscht."
        echo "Sie liegt samt Sicherungen unter:"
        echo
        echo "  $ZIEL"
        echo
        echo "Wenn Sie auch die Schlagwörter loswerden wollen, löschen Sie"
        echo "diesen Ordner von Hand. Ihre Bilddateien sind davon nicht"
        echo "betroffen – $PROGRAMM hat sie nie angefasst."
    else
        # Nichts behaupten, was nicht stimmt: Wer nie etwas aufgenommen
        # hat, soll keinen Hinweis auf eine Kartei bekommen, die es
        # nicht gibt.
        rmdir "$ZIEL" 2>/dev/null || true
        echo "Eine Kartei war nicht angelegt."
    fi
    exit 0
fi

# -- Prüfen ----------------------------------------------------------------

blau "$PROGRAMM wird eingerichtet."
echo "  Quelle:  $QUELLE"
echo "  Ziel:    $ZIEL"
echo

if ! python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"; then
    rot "Es wird Python 3.11 oder neuer gebraucht."
    exit 1
fi

fehlend=()
python3 -c "import PySide6" 2>/dev/null || fehlend+=("PySide6")
python3 -c "import PIL"     2>/dev/null || fehlend+=("Pillow")

if (( ${#fehlend[@]} )); then
    rot "Es fehlen Systempakete: ${fehlend[*]}"
    echo
    echo "Unter Arch und Manjaro:"
    echo
    echo "sudo pacman -S pyside6 python-pillow"
    echo
    echo "Unter Debian und Ubuntu:"
    echo
    echo "sudo apt install python3-pyside6.qtwidgets python3-pil"
    exit 1
fi

if ! command -v exiftool >/dev/null; then
    gelb "Hinweis: exiftool fehlt."
    echo "Ohne es verarbeitet $PROGRAMM nur JPEG, PNG und ähnliche Formate –"
    echo "die Rohdaten Ihrer Kamera bleiben außen vor. Nachrüsten mit:"
    echo
    echo "sudo pacman -S perl-image-exiftool"
    echo
fi

# -- Einrichten ------------------------------------------------------------

mkdir -p "$ZIEL" "$(dirname "$STARTER")" "$MENUE" "$METADATEN"

if [[ ! -d "$VENV" ]]; then
    echo "Umgebung wird angelegt …"
    python3 -m venv --system-site-packages "$VENV"
fi

echo "Programm wird installiert …"
# --no-deps, weil PySide6 und Pillow aus dem System kommen; sonst lädt pip
# sie trotzdem herunter und legt eine zweite Qt-Fassung daneben.
# Editierbar (-e), damit ein »git pull« unmittelbar wirkt.
#
# Die Ausgabe wird aufgefangen und nur bei einem Fehlschlag gezeigt.
# setuptools warnt bei jedem editierbaren Einbau vor gleichnamigen
# Ordnern im Arbeitsverzeichnis; das sieht nach einem Problem aus und ist
# keines. Verschluckt wird sie nicht - geht etwas schief, steht alles da.
#
# anthropic wird ausdrücklich dazu installiert. Es steht als Zusatz in
# der pyproject, und --no-deps überging auch den - die Umgebung war
# damit fertig eingerichtet und konnte trotzdem kein einziges Bild
# verschlagworten. Aufgefallen beim ersten echten Lauf, nicht beim
# Testen: Die Tests bauen die Antworten nach und brauchen das Paket
# nicht. Es ist reines Python, ohne Qt daneben.
if ! ausgabe="$("$VENV/bin/pip" install --quiet --upgrade pip 2>&1 \
        && "$VENV/bin/pip" install --quiet --no-deps -e "$QUELLE" 2>&1 \
        && "$VENV/bin/pip" install --quiet "anthropic>=0.40" 2>&1)"; then
    rot "Die Installation ist fehlgeschlagen:"
    echo "$ausgabe"
    exit 1
fi

cat > "$STARTER" <<STARTSKRIPT
#!/usr/bin/env bash
# Erzeugt von install.sh – Änderungen gehen beim nächsten Lauf verloren.
exec "$VENV/bin/python3" -m bilderkartei.ui.app "\$@"
STARTSKRIPT
chmod +x "$STARTER"

# Das Symbol in allen Größen, damit Leiste, Menü und Fensterrahmen es
# jeweils scharf bekommen statt ein skaliertes.
for datei in "$QUELLE"/assets/icons/$KURZ-*.png; do
    kante="$(basename "$datei" .png | sed "s/$KURZ-//")"
    [[ "$kante" =~ ^[0-9]+$ ]] || continue
    ordner="$SYMBOLE/${kante}x${kante}/apps"
    mkdir -p "$ordner"
    cp "$datei" "$ordner/$KURZ.png"
done

sed "s|^Exec=.*|Exec=$STARTER %F|" \
    "$QUELLE/assets/$KENNUNG.desktop" > "$MENUE/$KENNUNG.desktop"
chmod +x "$MENUE/$KENNUNG.desktop"

# Die AppStream-Datei gehört an die Stelle, an der die Software-Verwaltung
# danach sucht – nicht irgendwohin ins Paket.
cp "$QUELLE/assets/$KENNUNG.metainfo.xml" "$METADATEN/"

command -v update-desktop-database >/dev/null && update-desktop-database "$MENUE" 2>/dev/null || true
command -v gtk-update-icon-cache  >/dev/null && gtk-update-icon-cache -qtf "$SYMBOLE" 2>/dev/null || true

# -- Probe -----------------------------------------------------------------

echo "Probe …"
if ! QT_QPA_PLATFORM=offscreen "$VENV/bin/python3" -c "
from bilderkartei.ui.hauptfenster import Hauptfenster
from PySide6.QtWidgets import QApplication
import bilderkartei
app = QApplication([])
f = Hauptfenster(); f.close()
print(f'  {bilderkartei.PROGRAMM} {bilderkartei.__version__} startet.')
" 2>/dev/null; then
    rot "Das Programm ließ sich nicht starten."
    echo "Zum Nachsehen ohne Unterdrückung der Meldungen:"
    echo
    echo "$STARTER"
    exit 1
fi

echo
gruen "Fertig."
echo
echo "Starten über das Anwendungsmenü (»$PROGRAMM«) oder im Terminal mit:"
echo
echo "$KURZ"
echo

if [[ ":$PATH:" != *":$HOME/.local/bin:"* ]]; then
    gelb "Hinweis: $HOME/.local/bin liegt nicht in Ihrem Suchpfad."
    echo "Der Menüeintrag funktioniert trotzdem – er benutzt den vollen Pfad."
    echo "Für den Terminalbefehl ergänzen Sie in Ihrer Shell-Konfiguration:"
    echo
    echo "export PATH=\"\$HOME/.local/bin:\$PATH\""
    echo
fi

echo "Später aktualisieren:"
echo
echo "cd \"$QUELLE\" && git pull && ./install.sh"
