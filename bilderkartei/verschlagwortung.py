"""Bilder von Claude ansehen und beschreiben lassen.

Das Herzstück – und die einzige Stelle, an der BILDERKartei Geld kostet.
Daraus folgen die Festlegungen hier:

**Was es kostet, steht vorher fest.** `kosten_schaetzen()` rechnet vor
dem ersten Aufruf aus, womit zu rechnen ist. Niemand soll einen Lauf
über zehntausend Bilder starten und die Zahl hinterher auf einer
Abrechnung finden.

**Das Schema erzwingt die Form der Antwort.** Mit `output_config` bekommt
man kein Fließtext-JSON, das man hoffnungsvoll zerlegt, sondern eine
Struktur, die der Dienst einhält. Ein Tag ist immer ein Paar aus
deutscher und englischer Form – einsprachige Einträge können gar nicht
entstehen.

**Kein Pydantic, sondern ein JSON-Schema von Hand.** Zwei Gründe: Der
Stapelweg kennt `messages.parse()` nicht und bräuchte ohnehin ein
Schema, und so hat das Modul eine Abhängigkeit weniger. Zwei Wege, die
dieselbe Struktur verschieden beschreiben, laufen früher oder später
auseinander.

**`anthropic` wird erst beim Aufruf geladen.** Das Modul muss sich
importieren lassen, ohne dass die Bibliothek installiert ist – sonst
scheitern Tests und Oberfläche an einer Abhängigkeit, die nur für einen
einzigen Knopf gebraucht wird.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from typing import Any

from .sprache import _
from .vorschau import Vorschau

#: Das Modell. **Haiku 4.5 auf Stephans Entscheidung vom 29.11.2026** –
#: gemessen an seinem Archiv von 2026 (809 Bilder) kostet es rund 4 statt
#: Für die Frage »was ist auf diesem Bild zu sehen« reicht es; für
#: feinere Beschreibungen wäre `claude-opus-5-5` die Wahl.
#:
#: Stand 29.11.2026 nachgesehen, nicht erinnert: In der Konsole stand
#: »Haiku 5.5«, im Programm »claude-haiku-4-5«. Die neue Fassung kostet
#: ein Zehntel - 0,10 statt 1,00 Dollar je Million Eingabe-Token. Ein
#: Durchlauf über 5405 Bilder fällt damit von 14,86 auf rund 1,50
#: Dollar. Wer hier etwas ändert, sieht in der Modellübersicht nach
#: statt im Gedächtnis.
#:
#: Wer das umstellt, sieht auch bei `vorschau.HOECHSTE_KANTE` nach: Die
#: Modelle nehmen verschieden große Bilder an, und ein zu großes wird
#: serverseitig verkleinert - bezahlt wird es trotzdem.
MODELL = "claude-haiku-5-5"

#: Preise je Million Token, Stand 2026-11-29. Sie ändern sich; wer sie
#: anpasst, setzt auch das Datum neu. Eine Schätzung mit alten Preisen
#: ist schlimmer als keine - sie sieht aus wie eine Auskunft.
#: Haiku 5.5 steht mit »ab 0,10 Dollar« in der Preisliste - das »ab«
#: deutet auf eine Staffelung. Hier steht der Grundpreis, die Schätzung
#: kann also zu niedrig liegen. Deshalb nennt die Oberfläche sie eine
#: Schätzung und keinen Preis.
PREISE = {
    "claude-fable-5-2": (8.00, 40.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-opus-4-8": (5.00, 25.00),
    "claude-haiku-4-5": (1.00, 5.00),
}
PREISE_STAND = "2026-11-29"

#: Der Stapelweg kostet die Hälfte.
STAPEL_ANTEIL = 0.5

#: So viele Token braucht die Antwort höchstens. Großzügig: Eine
#: abgeschnittene Antwort ist verlorenes Geld, denn sie lässt sich nicht
#: verwerten und der Durchgang muss wiederholt werden.
#:
#: **Stand 1500 war zu knapp.** Am 02.12.2026 scheiterten vier Bilder
#: eines Laufs mit »kein gültiges JSON«; nachgemessen an zwei davon
#: brauchten sie 1191 und 1172 Token – achtzig Prozent der Grenze.
#: Wird ein Bild etwas ausführlicher beschrieben, bricht die Antwort
#: mitten im Satz ab, und was ankommt, ist unvollständiges JSON.
#:
#: Die Grenze heraufzusetzen kostet nichts: Bezahlt wird, was erzeugt
#: wird, nicht was erlaubt war.
ANTWORT_TOKEN = 3000

#: Womit für die Kostenanzeige gerechnet wird – nicht mit der Grenze.
#:
#: Das waren einmal `ANTWORT_TOKEN // 2`, also 750. Gemessen sind es
#: rund 1180, die Schätzung lag also um ein Drittel zu niedrig. An die
#: Grenze gekoppelt wäre sie zudem mit ihr gewachsen, und eine
#: Kostenanzeige, die sich verdoppelt, weil ein Sicherheitsabstand
#: größer wurde, erzählt dem Anwender etwas Falsches.
AUSGABE_SCHAETZUNG = 1200

#: Was ein Bild an Eingabe kostet, ohne das Bild selbst: Systemprompt,
#: Schema und Anweisung. Gemessen an der Länge der Texte unten, mit
#: Aufschlag - eine zu niedrige Schätzung ist die unangenehmere.
GRUNDTOKEN = 700

#: Die fotografischen Gattungen, als feste Auswahl.
#:
#: Fest und nicht frei, weil das Modell sonst mal »makro«, mal
#: »nahaufnahme«, mal »close-up« liefert – und wer in der Liste links
#: auf eine Gattung klickt, bekäme nur ein Drittel seiner Bilder.
#: Stephans Vorgabe vom 29.11.2026 nennt Nahaufnahme, Landschaft,
#: Streetfotografie und Studio; die übrigen ergänzen das zu einem Satz,
#: der ein gewachsenes Archiv abdeckt, ohne beliebig zu werden.
#:
#: Mehrere dürfen zutreffen: Eine Drohnenaufnahme einer Bergkette ist
#: Luftaufnahme **und** Landschaft.
#: Die Kategorien, als feste Auswahl – genau eine je Bild.
#:
#: Frei gewählt zerfasert sie. In der Stichprobe vom 30.11.2026 kamen
#: bei dreißig Bildern schon zehn Kategorien heraus, darunter »Tiere«
#: **und** »Tierfotografie«, »Landschaft« **und** »Natur und
#: Landschaft« **und** »Landschaft aus der Luft«. Dasselbe Foto als
#: Rohdatei und als JPEG bekam zwei verschiedene. Hochgerechnet auf
#: 5405 Bilder wären das hunderte Einzelstücke – als Ordnungsmerkmal
#: wertlos.
#:
#: Bewusst grob gehalten: Das Feine leisten die Schlagwörter und die
#: Gattungen. Eine Kategorie soll die Kartei in eine Handvoll Fächer
#: teilen, nicht in sechzig.
KATEGORIEN: dict[str, str] = {
    "Natur": "Nature",
    "Tiere": "Animals",
    "Pflanzen": "Plants",
    "Landschaft": "Landscape",
    "Menschen": "People",
    "Architektur": "Architecture",
    "Technik": "Technology",
    "Essen": "Food",
    "Dokument": "Document",
    "Sonstiges": "Other",
}

GATTUNGEN: dict[str, str] = {
    "nahaufnahme": "close-up",
    "landschaft": "landscape",
    "natur": "nature",
    # Stephans Hobby und ein großer Teil des Archivs - als eigene
    # Gattung, weil »fahrrad« als Motivwort etwas anderes meint: Das
    # Rad am Gartenzaun ist kein Biking-Bild.
    "biking": "biking",
    "streetfotografie": "street photography",
    "porträt": "portrait",
    "studio": "studio",
    "architektur": "architecture",
    "tierfotografie": "wildlife",
    "pflanzenfotografie": "plant photography",
    "luftaufnahme": "aerial",
    "nachtaufnahme": "night",
    "innenaufnahme": "indoor",
    "schnappschuss": "snapshot",
}

SYSTEM = (
    "Du verschlagwortest Fotos für ein privates Bildarchiv. Der Anwender "
    "sucht seine Bilder später über diese Schlagwörter wieder.\n\n"
    "Gib zu jedem Bild an, was tatsächlich zu sehen ist – nicht, was es "
    "bedeuten könnte. Beschreibe keine Stimmungen und keine Vermutungen "
    "über Anlass oder Personen.\n\n"
    "Die Schlagwörter gehen vom Allgemeinen zum Besonderen: erst die Art "
    "der Aufnahme, dann die Hauptmotive, dann Einzelheiten. Jedes "
    "Schlagwort in Kleinschreibung und Einzahl, deutsch und englisch als "
    "Paar. Verwende gebräuchliche Wörter, wie sie jemand beim Suchen "
    "eintippen würde.\n\n"
    "Wenn Text im Bild steht und lesbar ist, gib ihn wörtlich wieder.\n\n"
    "Ordne das Bild genau einer Kategorie aus der vorgegebenen Liste "
    "zu – dem Fach, in das es am ehesten gehört. Im Zweifel das "
    "Hauptmotiv: Ein Reh auf einer Bergwiese ist »Tiere«, dieselbe "
    "Wiese ohne Reh ist »Landschaft«.\n\n"
    "Ordne das Bild außerdem einer oder mehreren Gattungen aus der "
    "vorgegebenen Liste zu – nimm nur die, die wirklich zutreffen. Eine "
    "Luftaufnahme einer Bergkette ist »luftaufnahme« und »landschaft«; "
    "ein Teller Essen auf dem Küchentisch ist »nahaufnahme« und "
    "»innenaufnahme«, aber kein »studio«. Trifft keine zu, lass die "
    "Liste leer – eine falsche Gattung ist schlechter als keine.\n\n"
    "Nenne keine Schlagwörter, die auf jedes Foto passen: »foto«, "
    "»bild«, »aufnahme«, »fotografie«. Sie stehen in der Kartei bei "
    "allen Bildern und helfen beim Suchen niemandem."
)

ANWEISUNG = "Verschlagworte dieses Bild."


#: Wörter, die nie als Schlagwort durchgehen.
#:
#: Sie passen auf jedes Bild und helfen beim Suchen niemandem. Der
#: Systemtext untersagt sie seit dem 29.11.2026 ausdrücklich – und
#: das Modell nimmt sie trotzdem gelegentlich. Eine Anweisung ist
#: eine Bitte; das hier ist die Zusage. Dreimal wurde »foto« schon
#: von Hand aus der Kartei entfernt.
GESPERRT = frozenset(
    {"foto", "fotografie", "bild", "aufnahme", "detail", "hintergrund",
     "gegenstand", "oberfläche", "motiv", "objekt"}
)


def systemtext() -> str:
    """Der Auftrag samt Vokabular.

    Eine Funktion und keine Konstante, weil das Vokabular aus einer
    eigenen Datei kommt und sich ändern darf, ohne dass dieses Modul
    neu geladen werden muss.

    **Das Vokabular ist eine Vorgabe, kein Zaun.** Das Modell soll
    bevorzugt daraus wählen und nur dann ein eigenes Wort nehmen,
    wenn nichts passt – sonst fehlte dem Seltenen die Sprache, und
    genau das Seltene ist beim Wiederfinden oft das Entscheidende.
    """
    from .vokabular import BEGRIFFE

    if not BEGRIFFE:
        return SYSTEM
    return (
        SYSTEM
        + "\n\nNimm die Schlagwörter **bevorzugt aus dieser Liste**. "
        "Sie stammt aus diesem Archiv und hält die Benennung über alle "
        "Bilder hinweg gleich – ohne sie entstehen zwölf Namen für "
        "dieselbe Sache.\n\n"
        "Ein eigenes Wort nur, wenn wirklich nichts passt. Dann "
        "möglichst knapp und in der Einzahl.\n\n"
        + ", ".join(BEGRIFFE)
    )

#: Die Struktur der Antwort. `additionalProperties: false` ist Pflicht,
#: sonst lehnt die Schnittstelle das Schema ab.
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kategorie": {
            "type": "string",
            "description": (
                "Das eine Fach, in das das Bild am ehesten gehört. "
                "Genau einer der vorgegebenen Werte."
            ),
            "enum": sorted(KATEGORIEN),
        },
        "gattungen": {
            "type": "array",
            "description": (
                "Die zutreffenden fotografischen Gattungen aus der Liste. "
                "Mehrere sind erlaubt, keine auch."
            ),
            "items": {"type": "string", "enum": sorted(GATTUNGEN)},
        },
        "tags": {
            "type": "array",
            "description": "Fünf bis zwölf Schlagwörter, vom Allgemeinen zum Besonderen.",
            "items": {
                "type": "object",
                "properties": {
                    "de": {"type": "string"},
                    "en": {"type": "string"},
                },
                "required": ["de", "en"],
                "additionalProperties": False,
            },
        },
        "beschreibung_de": {
            "type": "string",
            "description": "Ein bis zwei Sätze auf Deutsch.",
        },
        "beschreibung_en": {
            "type": "string",
            "description": "Dasselbe auf Englisch.",
        },
        "enthaelt_personen": {
            "type": "boolean",
            "description": "Ob erkennbare Personen zu sehen sind.",
        },
        "text_im_bild": {
            "type": ["string", "null"],
            "description": "Lesbarer Text im Bild, sonst null.",
        },
    },
    "required": [
        "kategorie",
        "gattungen",
        "tags",
        "beschreibung_de",
        "beschreibung_en",
        "enthaelt_personen",
        "text_im_bild",
    ],
    "additionalProperties": False,
}


class VerschlagwortungFehlgeschlagen(RuntimeError):
    """Ein Bild ließ sich nicht verschlagworten – mit Grund im Text."""


@dataclass(frozen=True)
class Ergebnis:
    """Was zu einem Bild zurückkam, geprüft und ausgepackt."""

    kategorie: tuple[str, str]
    tags: list[tuple[str, str]]
    beschreibung_de: str
    beschreibung_en: str
    enthaelt_personen: bool | None
    text_im_bild: str | None
    modell: str
    eingabe_token: int = 0
    ausgabe_token: int = 0

    def kosten(self, stapel: bool = False) -> float:
        """Was dieses eine Bild gekostet hat, in Euro-Cent-Genauigkeit."""
        ein, aus = preis_fuer(self.modell)[0]
        betrag = (self.eingabe_token * ein + self.ausgabe_token * aus) / 1_000_000
        return betrag * (STAPEL_ANTEIL if stapel else 1.0)


def preis_fuer(modell: str) -> tuple[tuple[float, float], bool]:
    """Der Preis je Million Token – und ob er für dieses Modell gilt.

    Zuvor stand hier `PREISE.get(modell, PREISE[MODELL])`. Das ist ein
    Auffangnetz, das eine Auskunft erfindet: Für ein Modell, das nicht
    in der Liste steht, kam stillschweigend der Preis des
    Vorgabemodells zurück, und die Oberfläche zeigte ihn als Schätzung
    an. Aufgefallen beim Umstellen auf Haiku 5.5, als
    `claude-opus-4-8` kurzzeitig aus der Liste fiel und für ein
    Opus-Modell der Haiku-Preis erschien – ein Fünfzigstel des
    richtigen Betrags, ohne jeden Hinweis.

    Jetzt kommt die Ungewissheit als zweiter Rückgabewert mit, und wer
    sie ignoriert, sieht zumindest in der Signatur, dass es sie gibt.
    """
    if (preis := PREISE.get(modell)) is not None:
        return preis, True
    return PREISE[MODELL], False


@dataclass(frozen=True)
class Schaetzung:
    """Womit bei einem Lauf zu rechnen ist."""

    bilder: int
    token_je_bild: int
    modell: str
    stapel: bool
    dollar: float
    stand: str = PREISE_STAND
    #: Ob für dieses Modell ein Preis hinterlegt ist. Bei `False` ist
    #: `dollar` mit dem Vorgabemodell gerechnet und sagt über das
    #: gewählte nichts aus.
    preis_bekannt: bool = True

    def als_satz(self) -> str:
        """Ein Satz, den jemand versteht, der keine Token kennt.

        Die Zahl wird nach oben gerundet und als »etwa« ausgewiesen: Eine
        Schätzung, die genauer aussieht, als sie ist, wird als Zusage
        gelesen.
        """
        if self.bilder == 0:
            return _("Es ist nichts zu verschlagworten.")
        if self.dollar < 0.01:
            betrag = _("unter 1 Cent")
        elif self.dollar < 1:
            betrag = _("etwa {zahl} Cent").format(
                zahl=f"{self.dollar * 100:.0f}"
            )
        else:
            betrag = _("etwa {zahl} US-Dollar").format(
                zahl=f"{self.dollar:.2f}"
            )
        if not self.preis_bekannt:
            # Lieber zugeben, dass die Zahl nichts aussagt, als eine
            # hinzuschreiben, die nach Auskunft aussieht.
            return _(
                "Für das Modell {modell} ist kein Preis hinterlegt – was "
                "{bilder} Bilder kosten, lässt sich hier nicht sagen. "
                "Nachzusehen in der Preisliste von Anthropic."
            ).format(modell=self.modell, bilder=self.bilder)
        vorlage = (
            _("{bilder} Bilder verschlagworten über die Stapelverarbeitung "
              "kostet {betrag} (Preisstand {stand}).")
            if self.stapel
            else _("{bilder} Bilder verschlagworten kostet {betrag} "
                   "(Preisstand {stand}).")
        )
        return vorlage.format(
            bilder=self.bilder, betrag=betrag, stand=self.stand
        )


def kosten_schaetzen(
    bilder: int,
    token_je_bild: int,
    modell: str = MODELL,
    stapel: bool = False,
) -> Schaetzung:
    """Vorab ausrechnen, was ein Lauf kostet.

    `token_je_bild` kommt aus `vorschau.geschaetzte_token()`; dazu
    kommen Systemprompt und Schema. Für die Antwort steht ein
    gemessener Erfahrungswert (`AUSGABE_SCHAETZUNG`) und nicht die
    Obergrenze – siehe dort.
    """
    (ein_preis, aus_preis), bekannt = preis_fuer(modell)
    ein = (token_je_bild + GRUNDTOKEN) * bilder
    aus = AUSGABE_SCHAETZUNG * bilder
    dollar = (ein * ein_preis + aus * aus_preis) / 1_000_000
    if stapel:
        dollar *= STAPEL_ANTEIL
    return Schaetzung(bilder, token_je_bild, modell, stapel, dollar, PREISE_STAND, bekannt)


def _bildblock(vorschau: Vorschau) -> dict[str, Any]:
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": vorschau.medientyp,
            "data": base64.standard_b64encode(vorschau.daten).decode("ascii"),
        },
    }


def anfrage_bauen(vorschau: Vorschau, modell: str = MODELL) -> dict[str, Any]:
    """Die Anfrage, die an die Schnittstelle geht.

    Eigene Funktion, weil Einzelabfrage und Stapel dieselbe brauchen.
    Zwei Stellen, die denselben Aufbau verschieden zusammensetzen, laufen
    auseinander - und dann liefert der Stapel andere Ergebnisse als die
    Einzelabfrage, ohne dass jemand weiß, warum.
    """
    return {
        "model": modell,
        "max_tokens": ANTWORT_TOKEN,
        # Der Systemtext wird zwischengespeichert: Er trägt das
        # Vokabular und ist bei jedem Bild derselbe – rund 2000 Token,
        # die sonst 3778-mal neu bezahlt würden. Ein Cache-Treffer
        # kostet ein Zwanzigstel. Haiku 5.5 speichert ab 512 Token;
        # unterhalb davon geschieht einfach nichts, ohne Fehler.
        "system": [
            {
                "type": "text",
                "text": systemtext(),
                "cache_control": {"type": "ephemeral"},
            }
        ],
        "output_config": {"format": {"type": "json_schema", "schema": SCHEMA}},
        "messages": [
            {
                "role": "user",
                "content": [_bildblock(vorschau), {"type": "text", "text": ANWEISUNG}],
            }
        ],
    }


def _paare(roh: Any) -> list[tuple[str, str]]:
    """Tagpaare aus der Antwort holen, Unvollständiges weglassen."""
    paare: list[tuple[str, str]] = []
    if not isinstance(roh, list):
        return paare
    for eintrag in roh:
        if not isinstance(eintrag, dict):
            continue
        de = str(eintrag.get("de", "")).strip()
        en = str(eintrag.get("en", "")).strip()
        # Beide Sprachen oder gar nicht: Ein halbes Paar wäre ein Tag,
        # das sich in der anderen Sprache nicht finden lässt - und genau
        # das ist der Zweck der Paare.
        if de and en:
            paare.append((de, en))
    return paare


def _bricht_ab(text: str) -> bool:
    """Endet der Text mitten im Satz, statt falsch gebaut zu sein?

    Eine abgeschnittene Antwort hat offene Klammern: Jede `{` und `[`
    wurde geöffnet und nicht geschlossen. Gezählt wird außerhalb von
    Zeichenketten – ein `{` in einem Bildtext zählt nicht mit, und
    gerade bei Fotos von Schildern und Graffiti steht so etwas drin.
    """
    tiefe = 0
    in_text = False
    schutz = False
    for zeichen in text:
        if schutz:
            schutz = False
        elif zeichen == "\\":
            schutz = True
        elif zeichen == '"':
            in_text = not in_text
        elif not in_text:
            if zeichen in "{[":
                tiefe += 1
            elif zeichen in "}]":
                tiefe -= 1
    return in_text or tiefe > 0


def antwort_auspacken(text: str, modell: str = MODELL) -> Ergebnis:
    """Den JSON-Text der Antwort in ein `Ergebnis` verwandeln.

    Getrennt vom Aufruf, damit der Stapelweg dieselbe Prüfung benutzt -
    und damit sich das Auspacken ohne Netz testen lässt.
    """
    try:
        inhalt = json.loads(text)
    except json.JSONDecodeError as fehler:
        # Zwei verschiedene Fälle, die verschiedene Antworten verlangen.
        #
        # Bricht der Text einfach ab, war die Beschreibung länger als
        # erlaubt – daran kann der Anwender nichts ändern, aber er soll
        # wissen, dass es am Bild liegt und nicht an ihm. Ist der Text
        # dagegen vollständig und trotzdem falsch gebaut, hat die
        # Gegenseite Unsinn geliefert.
        #
        # Was hier **nicht** steht: Zeilen- und Zeichennummern. »line 1
        # column 670 (char 669)« beschreibt eine Datei, die der
        # Anwender nie zu Gesicht bekommt.
        if _bricht_ab(text):
            raise VerschlagwortungFehlgeschlagen(
                # Nur die Ursache, nicht die Folge: Dass das Bild
                # offen bleibt, steht im Meldungsfenster schon einmal
                # über der Aufzählung.
                _("Die Beschreibung war zu lang und ist mitten im Satz "
                  "abgebrochen.")
            ) from fehler
        raise VerschlagwortungFehlgeschlagen(
            _("Die Bilderkennung hat etwas geantwortet, das sich nicht "
              "auswerten ließ.")
        ) from fehler
    if not isinstance(inhalt, dict):
        raise VerschlagwortungFehlgeschlagen(
            _("Die Bilderkennung hat etwas geantwortet, das sich nicht "
              "auswerten ließ.")
        )

    # Die Kategorie kommt als bloßer Name und wird hier übersetzt –
    # wie bei den Gattungen die englische Form aus der Tabelle, nicht
    # aus der Antwort.
    kategorie_roh = inhalt.get("kategorie")
    if isinstance(kategorie_roh, dict):
        # Eine Antwort nach dem alten Schema, etwa aus einem Stapel,
        # der vor dieser Umstellung eingereicht wurde. Sie wegzuwerfen
        # hieße, sie noch einmal zu bezahlen.
        kategorie_roh = str(kategorie_roh.get("de", "")).strip()
    name = str(kategorie_roh or "").strip()
    treffer = {k.casefold(): k for k in KATEGORIEN}.get(name.casefold())
    if treffer is not None:
        kategorie = (treffer, KATEGORIEN[treffer])
    elif name:
        kategorie = (name, name)
    else:
        raise VerschlagwortungFehlgeschlagen(
            _("In der Antwort fehlt die Kategorie.")
        )

    tags = _paare(inhalt.get("tags"))
    if not tags:
        raise VerschlagwortungFehlgeschlagen(
            _("In der Antwort fehlen die Schlagwörter.")
        )

    # Die Gattungen kommen als bloße Namen zurück und werden hier zu
    # Schlagwörtern - mit der englischen Form aus GATTUNGEN, nicht mit
    # der des Modells. Sonst stünde mal »close-up«, mal »closeup« in
    # der Kartei, und die feste Auswahl hätte nichts gebracht.
    #
    # Sie stehen vorn, weil die Liste vom Allgemeinen zum Besonderen
    # geht und eine Gattung das Allgemeinste ist, was ein Bild hat.
    gattungen = [
        (name, GATTUNGEN[name])
        for name in inhalt.get("gattungen") or []
        if isinstance(name, str) and name in GATTUNGEN
    ]
    bekannt = {de.casefold() for de, _ in gattungen}
    tags = gattungen + [p for p in tags if p[0].casefold() not in bekannt]
    # Allerweltswörter fallen hier und nicht im Auftragstext: Der
    # bittet darum, das hier setzt es durch.
    tags = [p for p in tags if p[0].strip().casefold() not in GESPERRT]
    if not tags:
        raise VerschlagwortungFehlgeschlagen(
            _("In der Antwort fehlen die Schlagwörter.")
        )

    text_im_bild = inhalt.get("text_im_bild")
    personen = inhalt.get("enthaelt_personen")

    return Ergebnis(
        kategorie=kategorie,
        tags=tags,
        beschreibung_de=str(inhalt.get("beschreibung_de", "")).strip(),
        beschreibung_en=str(inhalt.get("beschreibung_en", "")).strip(),
        enthaelt_personen=personen if isinstance(personen, bool) else None,
        text_im_bild=str(text_im_bild).strip() if text_im_bild else None,
        modell=modell,
    )


def _text_aus_antwort(antwort: Any) -> str:
    """Den ersten Textblock aus einer Antwort holen.

    Nicht `content[0].text`: Steht ein Denkblock davor, greift das ins
    Leere. Gesucht wird der erste Block, der wirklich Text ist.
    """
    for block in getattr(antwort, "content", []):
        if getattr(block, "type", None) == "text":
            return block.text
    raise VerschlagwortungFehlgeschlagen(
        _("Die Antwort enthielt keinen Text. Grund laut Schnittstelle: "
          "{grund}").format(
            grund=getattr(antwort, "stop_reason", "unbekannt")
        )
    )


@dataclass
class Verschlagworter:
    """Der Weg zur Schnittstelle.

    `client` wird von außen gereicht, damit die Tests einen nachgestellten
    Dienst einsetzen können, ohne dass das Modul davon weiß.
    """

    client: Any = None
    modell: str = MODELL
    #: Summe der verbrauchten Token, für die Anzeige nach dem Lauf.
    eingabe_token: int = field(default=0, init=False)
    ausgabe_token: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        if self.client is None:
            self.client = _client_bauen()

    def einzeln(self, vorschau: Vorschau) -> Ergebnis:
        """Ein Bild verschlagworten.

        Für laufend hinzukommende Bilder. Für einen Erstlauf über ein
        ganzes Archiv ist der Stapelweg richtig - er kostet die Hälfte.
        """
        anfrage = anfrage_bauen(vorschau, self.modell)
        try:
            antwort = self.client.messages.create(**anfrage)
        except Exception as fehler:  # noqa: BLE001 – die Bibliothek wirft Eigenes
            raise VerschlagwortungFehlgeschlagen(
                _("Die Bilderkennung antwortete nicht: {grund}").format(
                    grund=fehler
                )
            ) from fehler

        if getattr(antwort, "stop_reason", None) == "refusal":
            raise VerschlagwortungFehlgeschlagen(
                _("Die Bilderkennung hat dieses Bild abgelehnt.")
            )

        verbrauch = getattr(antwort, "usage", None)
        ein = getattr(verbrauch, "input_tokens", 0) or 0
        aus = getattr(verbrauch, "output_tokens", 0) or 0
        self.eingabe_token += ein
        self.ausgabe_token += aus

        ergebnis = antwort_auspacken(_text_aus_antwort(antwort), self.modell)
        return Ergebnis(
            **{
                **ergebnis.__dict__,
                "eingabe_token": ein,
                "ausgabe_token": aus,
            }
        )

    def kosten_bisher(self) -> float:
        ein, aus = PREISE.get(self.modell, PREISE[MODELL])
        return (self.eingabe_token * ein + self.ausgabe_token * aus) / 1_000_000


# -- Stapelverarbeitung ----------------------------------------------------
#
# Der Stapelweg kostet die Hälfte und ist der richtige für einen Erstlauf
# über ein ganzes Archiv. Dafür dauert er: meist unter einer Stunde,
# zugesichert sind 24.
#
# **Ein Stapel überlebt das Programm.** Das ist die Eigenschaft, um die
# herum alles gebaut ist – die Kennung steht in der Kartei, nicht im
# Arbeitsspeicher, und beim nächsten Start wird nachgesehen statt neu
# eingereicht.


#: Höchstens so viele Bilder je Stapel. Die Gegenseite nimmt 100.000
#: Anfragen oder 256 MB – bei rund 110 KB je Bild (JPEG plus ein Drittel
#: durch die Base64-Kodierung) wäre bei etwa 2300 Schluss. Tausend ist
#: der sichere Abstand dazu, und ein Stapel, der in Teilen ankommt, ist
#: besser als einer, der am Ende abgelehnt wird.
STAPEL_GROESSE = 1000


@dataclass(frozen=True)
class StapelStand:
    """Wie weit ein eingereichter Stapel ist."""

    kennung: str
    zustand: str          # was die Gegenseite meldet
    fertig: int
    verarbeitet: int
    gescheitert: int
    gesamt: int

    @property
    def abgeschlossen(self) -> bool:
        return self.zustand == "ended"

    def als_satz(self) -> str:
        if self.abgeschlossen:
            teil = _("{fertig} von {gesamt} Bildern fertig").format(
                fertig=self.fertig, gesamt=self.gesamt
            )
            if self.gescheitert:
                teil += ", " + _("{zahl} gescheitert").format(
                    zahl=self.gescheitert
                )
            return _("Der Stapel ist durch: {teil}.").format(teil=teil)
        if self.verarbeitet:
            return _(
                "Der Stapel läuft: {zahl} von {gesamt} Bildern sind noch in "
                "Arbeit."
            ).format(zahl=self.verarbeitet, gesamt=self.gesamt)
        return _("Der Stapel mit {gesamt} Bildern wurde eingereicht.").format(
            gesamt=self.gesamt
        )


def stapel_anfrage(bild_id: int, vorschau: Vorschau, modell: str = MODELL) -> dict:
    """Eine einzelne Anfrage innerhalb eines Stapels.

    Die Kennung ist die Bildnummer der Kartei. **Die Ergebnisse kommen in
    beliebiger Reihenfolge zurück** – zugeordnet wird über diese Kennung,
    niemals über die Position in der Liste.
    """
    return {
        "custom_id": f"bild-{bild_id}",
        "params": anfrage_bauen(vorschau, modell),
    }


def bild_id_aus_kennung(kennung: str) -> int | None:
    """Aus »bild-123« wieder die 123 machen."""
    if not kennung.startswith("bild-"):
        return None
    try:
        return int(kennung[5:])
    except ValueError:
        return None


class Stapelwerk:
    """Stapel einreichen, nach ihnen sehen und sie abholen."""

    def __init__(self, client: Any = None, modell: str = MODELL) -> None:
        self.client = client if client is not None else _client_bauen()
        self.modell = modell

    def einreichen(self, anfragen: list[dict]) -> str:
        """Einen Stapel aufgeben und seine Kennung zurückgeben."""
        if not anfragen:
            raise VerschlagwortungFehlgeschlagen(_("Ein leerer Stapel geht nicht."))
        if len(anfragen) > STAPEL_GROESSE:
            raise VerschlagwortungFehlgeschlagen(
                _("Ein Stapel fasst höchstens {grenze} Bilder, hier sind "
                  "es {zahl}.").format(
                    grenze=STAPEL_GROESSE, zahl=len(anfragen)
                )
            )
        try:
            stapel = self.client.messages.batches.create(requests=anfragen)
        except Exception as fehler:  # noqa: BLE001
            raise VerschlagwortungFehlgeschlagen(
                _("Der Stapel ließ sich nicht aufgeben: {grund}").format(
                    grund=fehler
                )
            ) from fehler
        return str(stapel.id)

    def stand(self, kennung: str) -> StapelStand:
        """Nachsehen, wie weit ein Stapel ist."""
        try:
            stapel = self.client.messages.batches.retrieve(kennung)
        except Exception as fehler:  # noqa: BLE001
            raise VerschlagwortungFehlgeschlagen(
                _("Der Stand des Stapels ist nicht zu erfahren: "
                  "{grund}").format(grund=fehler)
            ) from fehler
        zahlen = getattr(stapel, "request_counts", None)
        fertig = getattr(zahlen, "succeeded", 0) or 0
        laeuft = getattr(zahlen, "processing", 0) or 0
        schief = (getattr(zahlen, "errored", 0) or 0) + (
            getattr(zahlen, "expired", 0) or 0
        ) + (getattr(zahlen, "canceled", 0) or 0)
        return StapelStand(
            kennung=kennung,
            zustand=str(getattr(stapel, "processing_status", "")),
            fertig=fertig,
            verarbeitet=laeuft,
            gescheitert=schief,
            gesamt=fertig + laeuft + schief,
        )

    def abholen(self, kennung: str):
        """Die Ergebnisse durchgehen – als Paare aus Bildnummer und Befund.

        Gibt je Bild entweder ein `Ergebnis` oder eine Fehlermeldung
        zurück. Ein einzelnes gescheitertes Bild darf die übrigen nicht
        mitnehmen: Es sind getrennte Anfragen, und bezahlt sind die
        erfolgreichen unabhängig davon.
        """
        try:
            posten = self.client.messages.batches.results(kennung)
        except Exception as fehler:  # noqa: BLE001
            raise VerschlagwortungFehlgeschlagen(
                _("Die Ergebnisse des Stapels sind nicht abzuholen: "
                  "{grund}").format(grund=fehler)
            ) from fehler

        for eintrag in posten:
            bild_id = bild_id_aus_kennung(str(getattr(eintrag, "custom_id", "")))
            if bild_id is None:
                continue
            befund = getattr(eintrag, "result", None)
            art = str(getattr(befund, "type", ""))
            if art != "succeeded":
                # »errored« trennt zwischen Anfrage- und Serverfehler;
                # »expired« heißt, die 24 Stunden sind abgelaufen. Für den
                # Anwender ist beides dasselbe: Das Bild bleibt offen.
                grund = getattr(getattr(befund, "error", None), "type", art or "unbekannt")
                yield bild_id, VerschlagwortungFehlgeschlagen(
                    f"Die Bilderkennung meldet »{grund}«."
                )
                continue
            nachricht = getattr(befund, "message", None)
            try:
                ergebnis = antwort_auspacken(
                    _text_aus_antwort(nachricht), self.modell
                )
            except VerschlagwortungFehlgeschlagen as fehler:
                yield bild_id, fehler
                continue
            verbrauch = getattr(nachricht, "usage", None)
            yield bild_id, Ergebnis(
                **{
                    **ergebnis.__dict__,
                    "eingabe_token": getattr(verbrauch, "input_tokens", 0) or 0,
                    "ausgabe_token": getattr(verbrauch, "output_tokens", 0) or 0,
                }
            )


def _client_bauen() -> Any:
    """Die Verbindung zur Schnittstelle aufbauen.

    Der Import steht hier und nicht oben: Das Modul soll sich auch ohne
    die Bibliothek importieren lassen. Und die Meldung sagt, was zu tun
    ist – der Befehl auf einer eigenen Zeile, ohne Satzzeichen dahinter.
    """
    try:
        import anthropic
    except ImportError as fehler:
        raise VerschlagwortungFehlgeschlagen(
            _("Für das Verschlagworten wird das Paket anthropic "
              "gebraucht.")
            + "\n\n"
            + _("So rüsten Sie es nach:")
            + "\n\npip install anthropic"
        ) from fehler
    try:
        return anthropic.Anthropic()
    except Exception as fehler:  # noqa: BLE001
        raise VerschlagwortungFehlgeschlagen(
            _("Es ist kein Zugangsschlüssel hinterlegt. BILDERKartei "
              "braucht einen eigenen Schlüssel für die Bilderkennung.")
            + f"\n\n{fehler}"
        ) from fehler


# -- Schlagwörter aufräumen ------------------------------------------------
#
# Wenn Claude die Begriffe frei wählt, entstehen über tausende Bilder
# hinweg Varianten desselben Gedankens: »berg«, »gebirge«, »bergkette«.
# Jede für sich richtig, zusammen eine Suche, die nur die Hälfte findet.
#
# **Dieser Durchgang kostet fast nichts.** Er schickt nur die Wortliste,
# keine Bilder – bei tausend Schlagwörtern sind das ein paar tausend
# Token statt mehrerer Millionen.
#
# **Vorgeschlagen, nicht ausgeführt.** Was zusammengelegt wird, entscheidet
# der Anwender. Eine automatische Zusammenlegung, die daneben greift,
# nimmt ihm ein Suchwort weg, ohne dass er davon erfährt.

#: So viele Schlagwörter gehen in einen Durchgang. Darüber hinaus wird
#: geteilt – eine sehr lange Liste verwässert die Aufmerksamkeit des
#: Modells, und die Vorschläge werden schlechter statt mehr.
AUFRAEUM_GROESSE = 300

AUFRAEUM_SYSTEM = (
    "Du räumst die Schlagwortliste eines privaten Bildarchivs auf.\n\n"
    "Suche Begriffe, die **dasselbe** meinen und deshalb zusammengehören – "
    "Einzahl und Mehrzahl, Synonyme, verschiedene Schreibweisen, "
    "zusammengesetzte Wörter mit gleicher Bedeutung.\n\n"
    "Lege **nichts** zusammen, was nur verwandt ist. »hund« und »katze« "
    "sind beide Tiere und bleiben getrennt. »berg« und »tal« gehören zur "
    "selben Landschaft und bleiben getrennt. »baum« und »baumrinde« "
    "bezeichnen Verschiedenes – ein ganzer Baum ist nicht dasselbe wie "
    "seine Rinde.\n\n"
    "Im Zweifel nicht zusammenlegen. Ein zu Unrecht zusammengelegtes "
    "Schlagwort nimmt dem Anwender ein Suchwort weg.\n\n"
    "Als Hauptform wähle den Begriff, den jemand beim Suchen am ehesten "
    "eintippen würde – meist der kürzere und gebräuchlichere."
)

AUFRAEUM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "gruppen": {
            "type": "array",
            "description": "Nur Begriffe, die wirklich dasselbe meinen.",
            "items": {
                "type": "object",
                "properties": {
                    "hauptform": {"type": "string"},
                    "varianten": {
                        "type": "array",
                        "description": "Begriffe, die in der Hauptform aufgehen.",
                        "items": {"type": "string"},
                    },
                    "grund": {
                        "type": "string",
                        "description": "In wenigen Worten, warum das dasselbe ist.",
                    },
                },
                "required": ["hauptform", "varianten", "grund"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["gruppen"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Gruppe:
    """Ein Vorschlag: Diese Begriffe meinen dasselbe."""

    hauptform: str
    varianten: tuple[str, ...]
    grund: str

    def als_satz(self) -> str:
        return f"{', '.join(self.varianten)} → {self.hauptform}"


def aufraeum_anfrage(woerter: list[str], modell: str = MODELL) -> dict[str, Any]:
    """Die Anfrage für einen Aufräumdurchgang."""
    liste = "\n".join(f"- {w}" for w in woerter)
    return {
        "model": modell,
        "max_tokens": 4000,
        "system": AUFRAEUM_SYSTEM,
        "output_config": {"format": {"type": "json_schema", "schema": AUFRAEUM_SCHEMA}},
        "messages": [
            {
                "role": "user",
                "content": f"Welche dieser Schlagwörter meinen dasselbe?\n\n{liste}",
            }
        ],
    }


def gruppen_auspacken(text: str, bekannt: set[str]) -> list[Gruppe]:
    """Die Antwort prüfen und in Gruppen verwandeln.

    `bekannt` ist die Liste der Begriffe, die wirklich in der Kartei
    stehen. Alles andere wird verworfen: Ein Modell, das eine Hauptform
    erfindet, die es nicht gibt, würde sonst ein neues Schlagwort
    anlegen – und das Aufräumen machte die Liste länger statt kürzer.
    """
    try:
        inhalt = json.loads(text)
    except json.JSONDecodeError as fehler:
        raise VerschlagwortungFehlgeschlagen(
            _("Der Vorschlag zum Aufräumen ließ sich nicht auswerten. "
              "An Ihren Schlagwörtern wurde nichts geändert; versuchen "
              "Sie es noch einmal.")
        ) from fehler

    gruppen: list[Gruppe] = []
    for roh in inhalt.get("gruppen", []) if isinstance(inhalt, dict) else []:
        if not isinstance(roh, dict):
            continue
        haupt = str(roh.get("hauptform", "")).strip().casefold()
        if haupt not in bekannt:
            continue
        varianten = tuple(
            v
            for v in (
                str(x).strip().casefold() for x in roh.get("varianten", []) or []
            )
            if v in bekannt and v != haupt
        )
        if not varianten:
            continue
        gruppen.append(
            Gruppe(haupt, varianten, str(roh.get("grund", "")).strip())
        )
    return gruppen


class Aufraeumer:
    """Fragt nach, welche Schlagwörter dasselbe meinen."""

    def __init__(self, client: Any = None, modell: str = MODELL) -> None:
        self.client = client if client is not None else _client_bauen()
        self.modell = modell
        self.eingabe_token = 0
        self.ausgabe_token = 0

    def vorschlagen(self, woerter: list[str]) -> list[Gruppe]:
        """Für eine Wortliste Zusammenlegungen vorschlagen.

        Lange Listen werden geteilt. Dass dabei eine Variante im einen
        und ihre Hauptform im anderen Teil landen kann, ist in Kauf
        genommen: Die Liste ist nach Häufigkeit sortiert, und verwandte
        Begriffe liegen dort meist beieinander. Beim nächsten Durchgang
        trifft es den Rest.
        """
        bekannt = {w.strip().casefold() for w in woerter}
        alle: list[Gruppe] = []
        for anfang in range(0, len(woerter), AUFRAEUM_GROESSE):
            teil = woerter[anfang : anfang + AUFRAEUM_GROESSE]
            try:
                antwort = self.client.messages.create(
                    **aufraeum_anfrage(teil, self.modell)
                )
            except Exception as fehler:  # noqa: BLE001
                raise VerschlagwortungFehlgeschlagen(
                    _("Das Aufräumen ist gescheitert: {grund}").format(
                        grund=fehler
                    )
                ) from fehler
            verbrauch = getattr(antwort, "usage", None)
            self.eingabe_token += getattr(verbrauch, "input_tokens", 0) or 0
            self.ausgabe_token += getattr(verbrauch, "output_tokens", 0) or 0
            alle.extend(gruppen_auspacken(_text_aus_antwort(antwort), bekannt))
        return alle

    def kosten_bisher(self) -> float:
        ein, aus = PREISE.get(self.modell, PREISE[MODELL])
        return (self.eingabe_token * ein + self.ausgabe_token * aus) / 1_000_000
