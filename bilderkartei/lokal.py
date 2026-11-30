"""Verschlagworten ohne Netz und ohne Kosten – über ein lokales Modell.

Die zweite Möglichkeit neben Claude, für alle, die kein Geld ausgeben
wollen oder ihre Bilder nicht aus dem Haus geben möchten. Angesprochen
wird **Ollama**, weil das der verbreitetste Weg ist, ein Bildmodell auf
einem eigenen Rechner zu betreiben, und weil es eine einfache
Schnittstelle über HTTP anbietet.

**Dieselbe Schnittstelle wie bei Claude.** `einzeln(vorschau)` liefert
ein `Ergebnis`, genau wie `verschlagwortung.Verschlagworter`. Die
Oberfläche und die Arbeitsfäden müssen nicht wissen, womit sie reden –
sonst gäbe es zwei Wege durch das Programm, die auseinanderlaufen.

**Was das kostet: nichts. Was es taugt: weniger.** Das gehört gesagt und
nicht beschönigt. Die offenen Modelle sind überwiegend auf Englisch
trainiert; deutsche Schlagwörter kommen holpriger, und je kleiner das
Modell, desto allgemeiner die Begriffe – »baum« statt »buchenrinde«.
Dafür bleibt jedes Bild auf dem eigenen Rechner.

**Keine neue Abhängigkeit.** Angesprochen wird über `urllib` aus der
Standardbibliothek. Ein Programm, das für eine einzige HTTP-Anfrage ein
Paket nachinstalliert, ist eines mehr, das beim Anwender fehlen kann.
"""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .verschlagwortung import (
    ANWEISUNG,
    Ergebnis,
    SCHEMA,
    SYSTEM,
    VerschlagwortungFehlgeschlagen,
    antwort_auspacken,
)
from .vorschau import Vorschau
from .sprache import _

#: Wo Ollama üblicherweise lauscht.
ADRESSE = "http://localhost:11434"

#: Vorgabemodell. `qwen2.5vl:7b` passt in 8 GB Grafikspeicher und ist
#: unter den frei verfügbaren das brauchbarste für Bildbeschreibungen.
#: Wer weniger Speicher hat, nimmt `moondream` (knapp 2 GB); wer mehr
#: hat, `llama3.2-vision:11b`.
MODELL = "qwen2.5vl:7b"

#: Ein lokales Modell braucht auf einer Mittelklassekarte Sekunden je
#: Bild; bei einem kalten Start lädt es zuerst Gigabytes in den
#: Grafikspeicher. Die Grenze ist deshalb großzügig.
ZEITGRENZE = 300


@dataclass
class LokalerVerschlagworter:
    """Spricht mit einem Modell auf diesem Rechner.

    Dieselben Methoden wie `verschlagwortung.Verschlagworter`, damit
    beide austauschbar sind.
    """

    modell: str = MODELL
    adresse: str = ADRESSE
    #: Nur zur Anzeige – lokal kostet nichts.
    eingabe_token: int = field(default=0, init=False)
    ausgabe_token: int = field(default=0, init=False)

    def _anfragen(self, pfad: str, inhalt: dict, zeitgrenze: int = ZEITGRENZE) -> dict:
        daten = json.dumps(inhalt).encode("utf-8")
        anfrage = urllib.request.Request(
            f"{self.adresse}{pfad}",
            data=daten,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(anfrage, timeout=zeitgrenze) as antwort:
                return json.loads(antwort.read().decode("utf-8"))
        except urllib.error.URLError as fehler:
            # Der häufigste Fall ist, dass Ollama gar nicht läuft. Das
            # soll dastehen, statt als »Verbindung abgelehnt« zu
            # erscheinen - damit kann ein Hobbyfotograf nichts anfangen.
            raise VerschlagwortungFehlgeschlagen(
                _("Das lokale Modell ist nicht erreichbar ({adresse}).").format(
                    adresse=self.adresse
                )
                + "\n\n"
                + _("Läuft Ollama? Starten mit:")
                + "\n\nollama serve\n\n"
                + _("Grund: {grund}").format(
                    grund=getattr(fehler, "reason", fehler)
                )
            ) from fehler
        except (TimeoutError, OSError) as fehler:
            raise VerschlagwortungFehlgeschlagen(
                _("Das lokale Modell hat nicht geantwortet: {grund}").format(
                    grund=fehler
                )
            ) from fehler
        except json.JSONDecodeError as fehler:
            raise VerschlagwortungFehlgeschlagen(
                _("Die Antwort des lokalen Modells war unlesbar: "
                  "{grund}").format(grund=fehler)
            ) from fehler

    def einzeln(self, vorschau: Vorschau) -> Ergebnis:
        """Ein Bild verschlagworten lassen.

        Das Schema geht als `format` mit – Ollama kann die Ausgabe seit
        geraumer Zeit danach ausrichten. Verlässlich wie bei Claude ist
        das nicht: Ein kleines Modell hält sich nicht immer daran,
        deshalb prüft `antwort_auspacken` dieselbe Struktur nach.
        """
        antwort = self._anfragen(
            "/api/chat",
            {
                "model": self.modell,
                "stream": False,
                "format": SCHEMA,
                "options": {
                    # Wenig Zufall: Für eine Beschreibung ist Variation
                    # kein Wert an sich, und sie kostet Verlässlichkeit
                    # beim Einhalten des Schemas.
                    "temperature": 0.2,
                },
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {
                        "role": "user",
                        "content": ANWEISUNG,
                        "images": [
                            base64.standard_b64encode(vorschau.daten).decode("ascii")
                        ],
                    },
                ],
            },
        )
        text = (antwort.get("message") or {}).get("content", "")
        if not text:
            raise VerschlagwortungFehlgeschlagen(
                _("Das Modell {modell} hat nichts geantwortet. Ist es ein "
                  "Bildmodell?").format(modell=self.modell)
            )
        return antwort_auspacken(text, f"ollama/{self.modell}")

    def kosten_bisher(self) -> float:
        """Immer null – das ist der Sinn dieser Möglichkeit."""
        return 0.0


def laeuft(adresse: str = ADRESSE) -> bool:
    """Ob Ollama erreichbar ist."""
    try:
        with urllib.request.urlopen(f"{adresse}/api/tags", timeout=3) as antwort:
            return antwort.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def modelle(adresse: str = ADRESSE) -> list[str]:
    """Welche Modelle auf diesem Rechner bereitliegen.

    Ohne Filterung auf Bildmodelle: Ollama sagt im Verzeichnis nicht
    verlässlich, welches Bilder kann, und eine Liste zu raten wäre
    schlechter als eine vollständige. Wer ein reines Textmodell wählt,
    bekommt beim ersten Bild eine verständliche Meldung.
    """
    try:
        with urllib.request.urlopen(f"{adresse}/api/tags", timeout=5) as antwort:
            inhalt = json.loads(antwort.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return []
    return sorted(
        str(m.get("name", "")) for m in inhalt.get("models", []) if m.get("name")
    )


#: Was in der Oberfläche steht, wenn jemand das Lokale wählt. Hier und
#: nicht im Fenster, damit die Aussage an einer Stelle steht - sie ist
#: eine Zusage über Qualität, und solche gehören nicht verstreut.
def hinweis() -> str:
    """Was in der Oberfläche steht, wenn jemand das Lokale wählt.

    Eine Funktion und keine Konstante: Der Text hängt an der
    eingestellten Sprache, und die steht beim Laden des Moduls noch
    nicht fest.
    """
    return _(
        "Das lokale Modell rechnet auf Ihrem Rechner: keine Kosten, keine "
        "Bilder außer Haus. Dafür dauert es deutlich länger – mit einer "
        "Mittelklasse-Grafikkarte einige Sekunden je Bild –, und die "
        "Schlagwörter sind gröber als bei Claude. Die offenen Modelle sind "
        "überwiegend auf Englisch trainiert; deutsche Begriffe geraten "
        "holpriger."
    )


def einrichtung() -> str:
    """Wie ein lokales Modell nachzurüsten ist.

    Die Befehle bleiben unübersetzt – sie werden kopiert, nicht
    gelesen.
    """
    return (
        _("Ollama installieren und ein Bildmodell holen:")
        + "\n\nsudo pacman -S ollama"
        + "\n\nsystemctl --user enable --now ollama"
        + "\n\nollama pull qwen2.5vl:7b"
    )
