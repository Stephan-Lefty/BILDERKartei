"""Schreibvarianten desselben Schlagworts finden.

Zwei Arten davon, und sie unterscheiden sich darin, wie sicher sie
sind.

Stephans Vorgabe vom 30.11.2026: *»Einzahl und Mehrzahl von
Schlagworten immer zusammenfügen und die Einzahl angeben!«* Wer nach
»berg« sucht, will die 271 Bilder unter »berge« mitbekommen.

**Die Regeln hier finden Kandidaten, sie entscheiden nicht.** Das ist
der ganze Punkt dieses Moduls, und er kam aus den Daten: Unter den 136
Paaren, die eine erste Fassung in Stephans Kartei fand, standen

    ast    → äste     richtig
    blut   → blüte    falsch, zwei Wörter
    buch   → buche    falsch, Buch und Buche
    eis    → eisen    falsch, Eis und Eisen

Deutsche Pluralbildung ist nicht umkehrbar: `ast→äste` und
`blut→blüte` sehen für eine Regel gleich aus. Blind zusammengelegt
hätten 98 Blütenbilder ihr Schlagwort an »blut« verloren – und zwar
unwiderruflich, denn welches Bild vorher was trug, steht danach
nirgends mehr.

Das Urteil fällt deshalb anderswo: beim Bildmodell oder beim
Anwender. Hier entsteht nur die Vorschlagsliste, und sie darf
großzügig sein – ein falscher Vorschlag kostet einen Blick, ein
übersehenes Paar bleibt für immer unentdeckt.
"""

from __future__ import annotations

#: Der letzte Stammvokal wird beim Plural oft umgelautet: Ast → Äste.
UMLAUT = str.maketrans("aou", "äöü")

#: Endungen, mit denen deutsche Mehrzahlformen gebildet werden.
#:
#: »nen« für die Fälle auf -in (Besucherin → Besucherinnen), »s« für
#: Fremdwörter (Auto → Autos). Ohne Endung (Nullplural wie
#: Fenster → Fenster) ist hier nichts zu finden: Die beiden Formen
#: sind gleich und stehen ohnehin als ein Schlagwort da.
ENDUNGEN = ("n", "en", "e", "er", "s", "nen")

#: Unter drei Zeichen wird jede Endung zum Zufallstreffer – aus »ei«
#: würde »eis«, und das ist ein eigenes Wort.
#:
#: Drei und nicht vier: Die erste Fassung stand auf vier und verwarf
#: damit »ast« / »äste«, ein echtes Paar mit 86 und 17 Bildern in
#: Stephans Kartei. Eine Grenze, die aus Vorsicht gewählt ist und
#: nicht aus den Daten, trifft die Falschen.
MINDESTLAENGE = 3


def mehrzahlformen(wort: str) -> set[str]:
    """Welche Mehrzahlformen zu diesem Wort passen könnten.

    Nur Formen, keine Aussage darüber, ob es sie gibt. Mehrteilige
    Begriffe (»abblätternde farbe«) werden am letzten Wort gebeugt –
    im Deutschen trägt es die Endung.
    """
    wort = wort.strip().casefold()
    if len(wort) < MINDESTLAENGE:
        return set()
    vorn, _, letztes = wort.rpartition(" ")
    vorsatz = f"{vorn} " if vorn else ""

    formen = {vorsatz + letztes + e for e in ENDUNGEN}
    for i in range(len(letztes) - 1, -1, -1):
        if letztes[i] in "aou":
            stamm = letztes[:i] + letztes[i].translate(UMLAUT) + letztes[i + 1 :]
            formen |= {vorsatz + stamm + e for e in ("e", "er", "en")}
            break
    return formen - {wort}


def paare_finden(woerter: dict[str, int]) -> list[tuple[str, str]]:
    """Mögliche Einzahl/Mehrzahl-Paare aus einer Schlagwortliste.

    Erwartet Wort → Häufigkeit und gibt `(einzahl, mehrzahl)` zurück,
    die häufigsten zuerst: Was oft vorkommt, lohnt die Prüfung mehr.

    **Ein Wort kann in mehreren Paaren stehen** (»blüte« ist Kandidat
    für »blut« und für »blüten«). Aufgelöst wird das nicht – wer
    urteilt, sieht beide und kann eines verwerfen.
    """
    paare = []
    for wort in woerter:
        for form in mehrzahlformen(wort):
            if form in woerter:
                paare.append((wort, form))
    paare.sort(key=lambda p: -(woerter[p[0]] + woerter[p[1]]))
    return paare


#: Was das Modell entscheiden soll. Die Beispiele stammen aus echten
#: Fehlpaaren – ein Hinweis »sei vorsichtig« wirkt weniger als drei
#: Fälle, an denen zu sehen ist, worauf es ankommt.
PRUEF_SYSTEM = (
    "Du prüfst Wortpaare aus einem deutschen Bildarchiv. Zu jedem Paar "
    "ist zu sagen, ob es wirklich Einzahl und Mehrzahl **desselben** "
    "Wortes sind.\n\n"
    "Viele Paare sehen nur so aus. Beispiele für falsche Paare:\n"
    "- »blut« und »blüte« – zwei verschiedene Wörter\n"
    "- »buch« und »buche« – ein Buch und ein Baum\n"
    "- »eis« und »eisen« – gefrorenes Wasser und ein Metall\n\n"
    "Beispiele für richtige Paare:\n"
    "- »ast« und »äste«\n"
    "- »blatt« und »blätter«\n"
    "- »berg« und »berge«\n\n"
    "Im Zweifel »nein«. Ein übersehenes Paar kostet nichts; ein "
    "falsch zusammengelegtes nimmt Bildern ihr Schlagwort, und das "
    "lässt sich nicht zurückholen."
)

PRUEF_SCHEMA = {
    "type": "object",
    "properties": {
        "paare": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "einzahl": {"type": "string"},
                    "mehrzahl": {"type": "string"},
                    "gehoert_zusammen": {"type": "boolean"},
                },
                "required": ["einzahl", "mehrzahl", "gehoert_zusammen"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["paare"],
    "additionalProperties": False,
}


#: Ersatzschreibweisen für Umlaute, wie sie auf Tastaturen ohne sie
#: entstehen – und gelegentlich beim Modell.
ERSATZ = (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"))


def umlautvarianten(woerter: dict[str, int]) -> list[tuple[str, str]]:
    """Paare aus Umlautform und Ersatzschreibweise.

    `(behalten, aufgeben)` – behalten wird die Form **mit** Umlaut:
    Sie ist die richtige Schreibung, und in Stephans Kartei war sie
    bei allen zehn Paaren auch die häufigere.

    **Hier ist kein Urteil nötig**, anders als bei Einzahl und
    Mehrzahl: »gebaeude« und »gebäude« sind dasselbe Wort, da gibt es
    nichts abzuwägen. Deshalb steht diese Funktion neben
    `paare_finden` und nicht darin – was sicher ist, soll nicht durch
    dieselbe Prüfung laufen wie das Unsichere und dabei dessen
    Unsicherheit erben.
    """
    paare = []
    for wort in woerter:
        ersetzt = wort
        for umlaut, ersatz in ERSATZ:
            ersetzt = ersetzt.replace(umlaut, ersatz)
        if ersetzt != wort and ersetzt in woerter:
            paare.append((wort, ersetzt))
    return sorted(paare, key=lambda p: -(woerter[p[0]] + woerter[p[1]]))


def pruefauftrag(paare: list[tuple[str, str]]) -> str:
    """Die Frage an das Modell, als Text."""
    zeilen = "\n".join(f"- »{e}« / »{m}«" for e, m in paare)
    return (
        "Welche dieser Paare sind Einzahl und Mehrzahl desselben "
        f"Wortes?\n\n{zeilen}\n\nGib zu jedem Paar an, ob es "
        "zusammengehört. Die Einzahl steht jeweils links – wenn sie "
        "vertauscht ist, antworte trotzdem mit derselben Zuordnung "
        "und setze »gehoert_zusammen« auf false."
    )
