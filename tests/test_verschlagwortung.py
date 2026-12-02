"""Verschlagwortung – gegen einen nachgestellten Dienst.

Kein Netz, kein Schlüssel, kein Geld. Geprüft wird, was ohne die echte
Schnittstelle prüfbar ist: der Aufbau der Anfrage, das Auspacken der
Antwort und die Kostenrechnung.

**Was das hier nicht beweist**, steht in der TODO: ob die echte
Schnittstelle dieses Schema annimmt und brauchbare Schlagwörter liefert.
Das zeigt erst der erste Lauf mit einem Schlüssel.
"""

from __future__ import annotations

import json
import unittest
from dataclasses import dataclass
from typing import Any

from bilderkartei import verschlagwortung as v
from bilderkartei.vorschau import Vorschau

GUTE_ANTWORT = {
    "kategorie": {"de": "Landschaft", "en": "landscape"},
    "tags": [
        {"de": "berg", "en": "mountain"},
        {"de": "schnee", "en": "snow"},
        {"de": "see", "en": "lake"},
    ],
    "beschreibung_de": "Ein verschneiter Berg über einem See.",
    "beschreibung_en": "A snowy mountain above a lake.",
    "enthaelt_personen": False,
    "text_im_bild": None,
}


# -- Der nachgestellte Dienst ---------------------------------------------


@dataclass
class _Block:
    type: str
    text: str = ""


@dataclass
class _Verbrauch:
    input_tokens: int = 1200
    output_tokens: int = 180


@dataclass
class _Antwort:
    content: list[_Block]
    usage: _Verbrauch
    stop_reason: str = "end_turn"


class _Dienst:
    """Nimmt Anfragen entgegen und gibt zurück, was vorgegeben wurde."""

    def __init__(self, antwort: Any = None, wirft: Exception | None = None) -> None:
        self._antwort = antwort if antwort is not None else GUTE_ANTWORT
        self._wirft = wirft
        self.anfragen: list[dict] = []
        self.messages = self

    def create(self, **anfrage):  # noqa: D102 – stellt die Bibliothek nach
        self.anfragen.append(anfrage)
        if self._wirft is not None:
            raise self._wirft
        if isinstance(self._antwort, _Antwort):
            return self._antwort
        text = (
            self._antwort
            if isinstance(self._antwort, str)
            else json.dumps(self._antwort)
        )
        return _Antwort([_Block("text", text)], _Verbrauch())


def _vorschau() -> Vorschau:
    return Vorschau(b"\xff\xd8\xff-nicht-echt", 1024, 768, "direkt")


# -- Die Anfrage -----------------------------------------------------------


class AnfrageTest(unittest.TestCase):
    def test_anfrage_enthaelt_bild_und_anweisung(self):
        anfrage = v.anfrage_bauen(_vorschau())
        inhalt = anfrage["messages"][0]["content"]
        self.assertEqual(inhalt[0]["type"], "image")
        self.assertEqual(inhalt[0]["source"]["media_type"], "image/jpeg")
        self.assertEqual(inhalt[1]["type"], "text")

    def test_bild_geht_als_base64(self):
        anfrage = v.anfrage_bauen(_vorschau())
        import base64

        roh = anfrage["messages"][0]["content"][0]["source"]["data"]
        self.assertEqual(base64.standard_b64decode(roh), _vorschau().daten)

    def test_anfrage_erzwingt_das_schema(self):
        anfrage = v.anfrage_bauen(_vorschau())
        self.assertEqual(
            anfrage["output_config"]["format"]["schema"], v.SCHEMA
        )

    def test_modell_laesst_sich_umstellen(self):
        anfrage = v.anfrage_bauen(_vorschau(), modell="claude-haiku-4-5")
        self.assertEqual(anfrage["model"], "claude-haiku-4-5")

    def test_schema_verlangt_beide_sprachen(self):
        tag = v.SCHEMA["properties"]["tags"]["items"]
        self.assertEqual(sorted(tag["required"]), ["de", "en"])
        self.assertFalse(tag["additionalProperties"])

    def test_schema_hat_ueberall_additionalproperties_false(self):
        """Sonst lehnt die Schnittstelle das Schema ab."""

        def pruefen(teil):
            if isinstance(teil, dict):
                if teil.get("type") == "object":
                    self.assertFalse(
                        teil.get("additionalProperties", True),
                        f"additionalProperties fehlt in {teil.get('properties', {}).keys()}",
                    )
                for wert in teil.values():
                    pruefen(wert)
            elif isinstance(teil, list):
                for wert in teil:
                    pruefen(wert)

        pruefen(v.SCHEMA)


# -- Die Antwort -----------------------------------------------------------


class AuspackenTest(unittest.TestCase):
    def test_gute_antwort_wird_ausgepackt(self):
        ergebnis = v.antwort_auspacken(json.dumps(GUTE_ANTWORT))
        self.assertEqual(ergebnis.kategorie, ("Landschaft", "Landscape"))
        self.assertEqual(ergebnis.tags[0], ("berg", "mountain"))
        self.assertEqual(len(ergebnis.tags), 3)
        self.assertFalse(ergebnis.enthaelt_personen)
        self.assertIsNone(ergebnis.text_im_bild)

    def test_halbes_tagpaar_wird_verworfen(self):
        """Ein Tag ohne englische Form wäre in der Suche unauffindbar."""
        antwort = dict(GUTE_ANTWORT)
        antwort["tags"] = [
            {"de": "berg", "en": "mountain"},
            {"de": "nurdeutsch", "en": ""},
            {"de": "", "en": "onlyenglish"},
        ]
        ergebnis = v.antwort_auspacken(json.dumps(antwort))
        self.assertEqual(ergebnis.tags, [("berg", "mountain")])

    def test_kein_json_wirft(self):
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen):
            v.antwort_auspacken("Das ist kein JSON.")

    def test_fehlende_kategorie_wirft(self):
        antwort = dict(GUTE_ANTWORT)
        del antwort["kategorie"]
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen):
            v.antwort_auspacken(json.dumps(antwort))

    def test_leere_tagliste_wirft(self):
        """Ein Bild ohne Schlagwörter gilt sonst als verschlagwortet."""
        antwort = dict(GUTE_ANTWORT)
        antwort["tags"] = []
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen):
            v.antwort_auspacken(json.dumps(antwort))

    def test_text_im_bild_wird_uebernommen(self):
        antwort = dict(GUTE_ANTWORT)
        antwort["text_im_bild"] = "Zugspitze 2962 m"
        self.assertEqual(
            v.antwort_auspacken(json.dumps(antwort)).text_im_bild, "Zugspitze 2962 m"
        )


# -- Der Weg über den Dienst ----------------------------------------------


class VerschlagworterTest(unittest.TestCase):
    def test_einzelnes_bild_geht_durch(self):
        dienst = _Dienst()
        werk = v.Verschlagworter(client=dienst)
        ergebnis = werk.einzeln(_vorschau())
        self.assertEqual(ergebnis.kategorie[0], "Landschaft")
        self.assertEqual(len(dienst.anfragen), 1)

    def test_verbrauch_wird_mitgezaehlt(self):
        werk = v.Verschlagworter(client=_Dienst())
        werk.einzeln(_vorschau())
        werk.einzeln(_vorschau())
        self.assertEqual(werk.eingabe_token, 2400)
        self.assertEqual(werk.ausgabe_token, 360)
        self.assertGreater(werk.kosten_bisher(), 0)

    def test_ablehnung_wird_gemeldet_statt_verschluckt(self):
        abgelehnt = _Antwort([], _Verbrauch(0, 0), stop_reason="refusal")
        werk = v.Verschlagworter(client=_Dienst(antwort=abgelehnt))
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen) as fall:
            werk.einzeln(_vorschau())
        self.assertIn("abgelehnt", str(fall.exception))

    def test_netzfehler_wird_zu_verstaendlicher_meldung(self):
        werk = v.Verschlagworter(client=_Dienst(wirft=OSError("Verbindung weg")))
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen) as fall:
            werk.einzeln(_vorschau())
        self.assertIn("Verbindung weg", str(fall.exception))

    def test_denkblock_vor_dem_text_stoert_nicht(self):
        """content[0] ist nicht zwingend der Text."""
        mit_denkblock = _Antwort(
            [_Block("thinking", ""), _Block("text", json.dumps(GUTE_ANTWORT))],
            _Verbrauch(),
        )
        werk = v.Verschlagworter(client=_Dienst(antwort=mit_denkblock))
        self.assertEqual(werk.einzeln(_vorschau()).kategorie[0], "Landschaft")

    def test_antwort_ohne_text_wirft_mit_grund(self):
        leer = _Antwort([], _Verbrauch(), stop_reason="max_tokens")
        werk = v.Verschlagworter(client=_Dienst(antwort=leer))
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen) as fall:
            werk.einzeln(_vorschau())
        self.assertIn("max_tokens", str(fall.exception))


# -- Die Kosten ------------------------------------------------------------


class KostenTest(unittest.TestCase):
    def test_schaetzung_waechst_mit_der_bilderzahl(self):
        eins = v.kosten_schaetzen(1, 350)
        hundert = v.kosten_schaetzen(100, 350)
        self.assertAlmostEqual(hundert.dollar / eins.dollar, 100, places=3)

    def test_stapel_kostet_die_haelfte(self):
        einzeln = v.kosten_schaetzen(100, 350)
        stapel = v.kosten_schaetzen(100, 350, stapel=True)
        self.assertAlmostEqual(stapel.dollar, einzeln.dollar / 2, places=6)

    def test_haiku_ist_deutlich_billiger_als_opus(self):
        opus = v.kosten_schaetzen(100, 350, modell="claude-opus-5-5")
        haiku = v.kosten_schaetzen(100, 350, modell="claude-haiku-5-5")
        self.assertGreater(opus.dollar / haiku.dollar, 4)

    def test_unbekanntes_modell_erfindet_keinen_preis(self):
        """Ein Auffangnetz darf keine Auskunft erfinden.

        Vorher kam für ein Modell ohne Preiseintrag stillschweigend der
        Preis des Vorgabemodells zurück. Aufgefallen, als
        `claude-opus-4-8` kurz aus der Liste fiel und für ein
        Opus-Modell der Haiku-Preis erschien – ein Fünfzigstel.
        """
        s = v.kosten_schaetzen(100, 350, modell="claude-gibtesnicht-9")
        self.assertFalse(s.preis_bekannt)
        self.assertIn("kein Preis hinterlegt", s.als_satz())
        self.assertNotIn("kostet etwa", s.als_satz())

    def test_bekanntes_modell_sagt_den_preis(self):
        s = v.kosten_schaetzen(100, 350, modell="claude-haiku-5-5")
        self.assertTrue(s.preis_bekannt)
        self.assertIn("kostet", s.als_satz())

    def test_groessere_bilder_kosten_mehr(self):
        klein = v.kosten_schaetzen(100, 350)
        gross = v.kosten_schaetzen(100, 4800)
        self.assertGreater(gross.dollar, klein.dollar)

    def test_satz_nennt_zahl_und_preisstand(self):
        satz = v.kosten_schaetzen(1000, 350).als_satz()
        self.assertIn("1000 Bilder", satz)
        self.assertIn(v.PREISE_STAND, satz)

    def test_satz_bei_nichts_zu_tun(self):
        self.assertIn("nichts", v.kosten_schaetzen(0, 350).als_satz())

    def test_satz_rechnet_kleine_betraege_in_cent(self):
        self.assertIn("Cent", v.kosten_schaetzen(5, 350).als_satz())

    def test_unbekanntes_modell_faellt_auf_die_vorgabe_zurueck(self):
        """Lieber mit dem teureren Preis rechnen als gar nicht."""
        unbekannt = v.kosten_schaetzen(10, 350, modell="claude-gibtsnicht")
        vorgabe = v.kosten_schaetzen(10, 350, modell=v.MODELL)
        self.assertAlmostEqual(unbekannt.dollar, vorgabe.dollar, places=6)

    def test_jeder_preis_hat_eingabe_und_ausgabe(self):
        for modell, preise in v.PREISE.items():
            with self.subTest(modell=modell):
                self.assertEqual(len(preise), 2)
                self.assertLess(preise[0], preise[1], "Ausgabe kostet mehr als Eingabe")


class ModulTest(unittest.TestCase):
    def test_modul_laedt_ohne_die_bibliothek(self):
        """Tests und Oberfläche dürfen nicht an anthropic scheitern."""
        import importlib
        import sys

        self.assertNotIn("anthropic", sys.modules)
        importlib.reload(v)

    def test_vorgabemodell_hat_einen_preis(self):
        self.assertIn(v.MODELL, v.PREISE)


if __name__ == "__main__":
    unittest.main()


# -- Stapelverarbeitung ----------------------------------------------------


@dataclass
class _Zahlen:
    succeeded: int = 0
    processing: int = 0
    errored: int = 0
    expired: int = 0
    canceled: int = 0


@dataclass
class _Stapel:
    id: str
    processing_status: str = "in_progress"
    request_counts: _Zahlen = None  # type: ignore[assignment]


@dataclass
class _Befund:
    type: str
    message: Any = None
    error: Any = None


@dataclass
class _Posten:
    custom_id: str
    result: _Befund


class _Fehlerart:
    def __init__(self, type_: str) -> None:
        self.type = type_


class _StapelDienst:
    """Stellt messages.batches nach."""

    def __init__(self, ergebnisse=None, zahlen=None, zustand="ended") -> None:
        self._ergebnisse = ergebnisse or []
        self._zahlen = zahlen or _Zahlen(succeeded=len(self._ergebnisse))
        self._zustand = zustand
        self.eingereicht: list[list[dict]] = []
        self.batches = self
        self.messages = self

    def create(self, requests):  # noqa: D102
        self.eingereicht.append(requests)
        return _Stapel(id="msgbatch_test01")

    def retrieve(self, kennung):  # noqa: D102
        return _Stapel(id=kennung, processing_status=self._zustand,
                       request_counts=self._zahlen)

    def results(self, kennung):  # noqa: D102
        return iter(self._ergebnisse)


def _gelungen(bild_id: int, inhalt=None) -> _Posten:
    text = json.dumps(inhalt or GUTE_ANTWORT)
    return _Posten(f"bild-{bild_id}",
                   _Befund("succeeded", _Antwort([_Block("text", text)], _Verbrauch())))


class StapelTest(unittest.TestCase):
    def test_anfrage_traegt_die_bildnummer_als_kennung(self):
        a = v.stapel_anfrage(42, _vorschau())
        self.assertEqual(a["custom_id"], "bild-42")
        self.assertEqual(a["params"]["model"], v.MODELL)

    def test_kennung_laesst_sich_zurueckrechnen(self):
        self.assertEqual(v.bild_id_aus_kennung("bild-42"), 42)
        self.assertIsNone(v.bild_id_aus_kennung("etwas-anderes"))
        self.assertIsNone(v.bild_id_aus_kennung("bild-keine-zahl"))

    def test_einreichen_gibt_die_kennung_zurueck(self):
        dienst = _StapelDienst()
        werk = v.Stapelwerk(client=dienst)
        kennung = werk.einreichen([v.stapel_anfrage(1, _vorschau())])
        self.assertEqual(kennung, "msgbatch_test01")
        self.assertEqual(len(dienst.eingereicht[0]), 1)

    def test_leerer_stapel_wird_abgelehnt(self):
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen):
            v.Stapelwerk(client=_StapelDienst()).einreichen([])

    def test_zu_grosser_stapel_wird_abgelehnt(self):
        """Besser hier scheitern als nach der Übertragung von 300 MB."""
        zuviel = [v.stapel_anfrage(i, _vorschau()) for i in range(v.STAPEL_GROESSE + 1)]
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen) as fall:
            v.Stapelwerk(client=_StapelDienst()).einreichen(zuviel)
        self.assertIn(str(v.STAPEL_GROESSE), str(fall.exception))

    def test_ergebnisse_werden_ueber_die_kennung_zugeordnet(self):
        """Der Kernpunkt: Die Reihenfolge der Antworten ist beliebig."""
        # Absichtlich verdreht - 7, 3, 9 statt 3, 7, 9
        dienst = _StapelDienst([_gelungen(7), _gelungen(3), _gelungen(9)])
        werk = v.Stapelwerk(client=dienst)
        zugeordnet = {bid: e for bid, e in werk.abholen("msgbatch_test01")}
        self.assertEqual(sorted(zugeordnet), [3, 7, 9])
        for ergebnis in zugeordnet.values():
            self.assertIsInstance(ergebnis, v.Ergebnis)

    def test_ein_gescheitertes_bild_nimmt_die_anderen_nicht_mit(self):
        dienst = _StapelDienst([
            _gelungen(1),
            _Posten("bild-2", _Befund("errored", error=_Fehlerart("invalid_request"))),
            _gelungen(3),
        ])
        befunde = dict(v.Stapelwerk(client=dienst).abholen("msgbatch_test01"))
        self.assertIsInstance(befunde[1], v.Ergebnis)
        self.assertIsInstance(befunde[2], v.VerschlagwortungFehlgeschlagen)
        self.assertIn("invalid_request", str(befunde[2]))
        self.assertIsInstance(befunde[3], v.Ergebnis)

    def test_abgelaufener_posten_wird_als_fehler_gemeldet(self):
        dienst = _StapelDienst([_Posten("bild-5", _Befund("expired"))])
        befunde = dict(v.Stapelwerk(client=dienst).abholen("msgbatch_test01"))
        self.assertIsInstance(befunde[5], v.VerschlagwortungFehlgeschlagen)

    def test_unbrauchbare_antwort_trifft_nur_ihr_bild(self):
        dienst = _StapelDienst([
            _Posten("bild-1", _Befund("succeeded",
                    _Antwort([_Block("text", "kein JSON")], _Verbrauch()))),
            _gelungen(2),
        ])
        befunde = dict(v.Stapelwerk(client=dienst).abholen("msgbatch_test01"))
        self.assertIsInstance(befunde[1], v.VerschlagwortungFehlgeschlagen)
        self.assertIsInstance(befunde[2], v.Ergebnis)

    def test_fremde_kennung_wird_uebergangen(self):
        dienst = _StapelDienst([_Posten("etwas-fremdes", _Befund("succeeded")), _gelungen(1)])
        befunde = dict(v.Stapelwerk(client=dienst).abholen("msgbatch_test01"))
        self.assertEqual(list(befunde), [1])

    def test_stand_waehrend_der_arbeit(self):
        dienst = _StapelDienst(zahlen=_Zahlen(succeeded=40, processing=60),
                               zustand="in_progress")
        stand = v.Stapelwerk(client=dienst).stand("msgbatch_test01")
        self.assertFalse(stand.abgeschlossen)
        self.assertEqual(stand.gesamt, 100)
        self.assertIn("60", stand.als_satz())

    def test_stand_nach_dem_abschluss(self):
        dienst = _StapelDienst(zahlen=_Zahlen(succeeded=98, errored=2), zustand="ended")
        stand = v.Stapelwerk(client=dienst).stand("msgbatch_test01")
        self.assertTrue(stand.abgeschlossen)
        self.assertEqual(stand.gescheitert, 2)
        self.assertIn("durch", stand.als_satz())

    def test_stapel_kostet_die_haelfte(self):
        einzeln = v.kosten_schaetzen(1000, 900)
        stapel = v.kosten_schaetzen(1000, 900, stapel=True)
        self.assertAlmostEqual(stapel.dollar * 2, einzeln.dollar, places=6)


# -- Schlagwörter aufräumen ------------------------------------------------


class AufraeumenTest(unittest.TestCase):
    def test_anfrage_enthaelt_die_woerter_und_kein_bild(self):
        anfrage = v.aufraeum_anfrage(["berg", "gebirge"])
        inhalt = anfrage["messages"][0]["content"]
        self.assertIsInstance(inhalt, str, "Hier gehört kein Bildblock hinein")
        self.assertIn("berg", inhalt)
        self.assertIn("gebirge", inhalt)

    def test_gruppen_werden_ausgepackt(self):
        antwort = json.dumps({"gruppen": [
            {"hauptform": "berg", "varianten": ["gebirge"], "grund": "dasselbe"}
        ]})
        gruppen = v.gruppen_auspacken(antwort, {"berg", "gebirge"})
        self.assertEqual(gruppen[0].hauptform, "berg")
        self.assertEqual(gruppen[0].varianten, ("gebirge",))

    def test_erfundene_begriffe_werden_verworfen(self):
        """Sonst macht das Aufräumen die Liste länger statt kürzer."""
        antwort = json.dumps({"gruppen": [
            {"hauptform": "gibtsnicht", "varianten": ["berg"], "grund": ""},
            {"hauptform": "berg", "varianten": ["auchnicht", "gebirge"], "grund": ""},
        ]})
        gruppen = v.gruppen_auspacken(antwort, {"berg", "gebirge"})
        self.assertEqual(len(gruppen), 1)
        self.assertEqual(gruppen[0].varianten, ("gebirge",))

    def test_gruppe_ohne_gueltige_variante_faellt_weg(self):
        antwort = json.dumps({"gruppen": [
            {"hauptform": "berg", "varianten": ["erfunden"], "grund": ""}
        ]})
        self.assertEqual(v.gruppen_auspacken(antwort, {"berg"}), [])

    def test_hauptform_als_eigene_variante_wird_ignoriert(self):
        antwort = json.dumps({"gruppen": [
            {"hauptform": "berg", "varianten": ["berg", "gebirge"], "grund": ""}
        ]})
        gruppen = v.gruppen_auspacken(antwort, {"berg", "gebirge"})
        self.assertEqual(gruppen[0].varianten, ("gebirge",))

    def test_lange_liste_wird_geteilt(self):
        v.AUFRAEUM_GROESSE, alt = 10, v.AUFRAEUM_GROESSE
        try:
            dienst = _Dienst(antwort={"gruppen": []})
            v.Aufraeumer(client=dienst).vorschlagen([f"w{i}" for i in range(25)])
            self.assertEqual(len(dienst.anfragen), 3)
        finally:
            v.AUFRAEUM_GROESSE = alt

    def test_aufraeumen_ist_viel_billiger_als_verschlagworten(self):
        """Keine Bilder, nur Wörter – das ist der ganze Punkt."""
        dienst = _Dienst(antwort={"gruppen": []})
        werk = v.Aufraeumer(client=dienst)
        werk.vorschlagen(["berg", "gebirge"])
        bild_lauf = v.kosten_schaetzen(1, 900).dollar
        self.assertLess(werk.kosten_bisher(), bild_lauf)


class GattungenTest(unittest.TestCase):
    """Die festen fotografischen Gattungen.

    Stephans Vorgabe vom 29.11.2026: »sowas wie nahaufnahme,
    Landschaft, Streetfotografie, farbig, schwarzweiss, Studio«,
    ergänzt um »Natur« und »Biking«.
    """

    def _antwort(self, gattungen, tags=None):
        return json.dumps({
            "kategorie": {"de": "Natur", "en": "Nature"},
            "gattungen": gattungen,
            "tags": tags or [{"de": "berg", "en": "mountain"}],
            "beschreibung_de": "x", "beschreibung_en": "x",
            "enthaelt_personen": False, "text_im_bild": None,
        })

    def test_gattung_wird_zum_schlagwort(self):
        e = v.antwort_auspacken(self._antwort(["landschaft"]))
        self.assertIn(("landschaft", "landscape"), e.tags)

    def test_gattungen_stehen_vorn(self):
        """Die Liste geht vom Allgemeinen zum Besonderen."""
        e = v.antwort_auspacken(self._antwort(["luftaufnahme"]))
        self.assertEqual(e.tags[0], ("luftaufnahme", "aerial"))

    def test_englische_form_kommt_aus_der_tabelle(self):
        """Sonst stünde mal »close-up«, mal »closeup« in der Kartei.

        Das Modell liefert nur den deutschen Namen; die Übersetzung
        hier zu nehmen statt dort ist der ganze Zweck der festen Liste.
        """
        e = v.antwort_auspacken(self._antwort(["nahaufnahme"]))
        self.assertIn(("nahaufnahme", "close-up"), e.tags)

    def test_erfundene_gattung_wird_verworfen(self):
        e = v.antwort_auspacken(self._antwort(["gibtesnicht", "studio"]))
        namen = [de for de, _ in e.tags]
        self.assertIn("studio", namen)
        self.assertNotIn("gibtesnicht", namen)

    def test_keine_doppelung_mit_den_freien_schlagwoertern(self):
        """Nennt das Modell »landschaft« beides Mal, bleibt eines."""
        e = v.antwort_auspacken(
            self._antwort(["landschaft"], [{"de": "landschaft", "en": "scenery"}])
        )
        self.assertEqual(sum(1 for de, _ in e.tags if de == "landschaft"), 1)
        self.assertIn(("landschaft", "landscape"), e.tags)

    def test_ohne_gattung_geht_es_auch(self):
        """Eine falsche Gattung ist schlechter als keine."""
        e = v.antwort_auspacken(self._antwort([]))
        self.assertEqual(e.tags, [("berg", "mountain")])

    def test_stephans_vorgaben_sind_alle_da(self):
        for name in ("nahaufnahme", "landschaft", "streetfotografie",
                     "studio", "natur", "biking"):
            with self.subTest(gattung=name):
                self.assertIn(name, v.GATTUNGEN)

    def test_das_schema_verlangt_die_gattungen(self):
        """Ohne »required« lässt das Modell das Feld gelegentlich weg."""
        self.assertIn("gattungen", v.SCHEMA["required"])
        enum = v.SCHEMA["properties"]["gattungen"]["items"]["enum"]
        self.assertEqual(sorted(enum), sorted(v.GATTUNGEN))

    def test_allerweltswoerter_sind_untersagt(self):
        """»foto« stand im ersten echten Lauf in der Antwort."""
        for wort in ("»foto«", "»bild«", "»aufnahme«"):
            self.assertIn(wort, v.SYSTEM)


class KategorienTest(unittest.TestCase):
    """Die feste Kategorienliste.

    Frei gewählt zerfaserte sie: In der Stichprobe vom 30.11.2026 kamen
    bei dreißig Bildern zehn Kategorien heraus, darunter »Tiere« und
    »Tierfotografie« nebeneinander.
    """

    def _antwort(self, kategorie):
        return json.dumps({
            "kategorie": kategorie, "gattungen": [],
            "tags": [{"de": "berg", "en": "mountain"}],
            "beschreibung_de": "x", "beschreibung_en": "x",
            "enthaelt_personen": False, "text_im_bild": None,
        })

    def test_name_wird_uebersetzt(self):
        """Die englische Form kommt aus der Tabelle, nicht aus der Antwort."""
        e = v.antwort_auspacken(self._antwort("Tiere"))
        self.assertEqual(e.kategorie, ("Tiere", "Animals"))

    def test_schreibweise_ist_egal(self):
        e = v.antwort_auspacken(self._antwort("tiere"))
        self.assertEqual(e.kategorie, ("Tiere", "Animals"))

    def test_das_schema_laesst_nur_die_liste_zu(self):
        self.assertEqual(v.SCHEMA["properties"]["kategorie"]["type"], "string")
        self.assertEqual(
            sorted(v.SCHEMA["properties"]["kategorie"]["enum"]), sorted(v.KATEGORIEN)
        )

    def test_alte_antwort_mit_objekt_geht_noch(self):
        """Ein Stapel, der vor der Umstellung eingereicht wurde.

        Er ist bezahlt; die Antwort wegzuwerfen hieße, sie noch einmal
        zu bezahlen.
        """
        e = v.antwort_auspacken(self._antwort({"de": "Natur", "en": "Nature"}))
        self.assertEqual(e.kategorie, ("Natur", "Nature"))

    def test_unbekannte_kategorie_bleibt_stehen(self):
        """Lieber eine fremde Kategorie als ein verworfener Durchgang."""
        e = v.antwort_auspacken(self._antwort("Unterwasser"))
        self.assertEqual(e.kategorie, ("Unterwasser", "Unterwasser"))

    def test_ohne_kategorie_wird_geworfen(self):
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen):
            v.antwort_auspacken(self._antwort(""))

    def test_die_liste_bleibt_knapp(self):
        """Das Feine leisten Schlagwörter und Gattungen."""
        self.assertLessEqual(len(v.KATEGORIEN), 12)


class VokabularTest(unittest.TestCase):
    """Das feste Vokabular und die Sperrliste.

    Stephan nannte die Schlagwörter chaotisch, und er hatte recht:
    3206 Stück, 70 Prozent an höchstens drei Bildern, zwölf Namen für
    ein Futterhaus. Ursache war eine Entscheidung – bei Kategorien und
    Gattungen gab es eine feste Liste, bei den Schlagwörtern nicht.
    """

    def _antwort(self, tags):
        return json.dumps({
            "kategorie": "Natur", "gattungen": [],
            "tags": [{"de": t, "en": t} for t in tags],
            "beschreibung_de": "x", "beschreibung_en": "x",
            "enthaelt_personen": False, "text_im_bild": None,
        })

    def test_das_vokabular_steht_im_auftrag(self):
        from bilderkartei import vokabular

        text = v.systemtext()
        self.assertIn(vokabular.BEGRIFFE[0], text)
        self.assertIn("bevorzugt aus dieser Liste", text)

    def test_eigene_woerter_bleiben_erlaubt(self):
        """Eine Vorgabe, kein Zaun – sonst fehlte dem Seltenen die
        Sprache, und das Seltene ist beim Wiederfinden das
        Entscheidende."""
        e = v.antwort_auspacken(self._antwort(["gibtesnichtimvokabular"]))
        self.assertEqual([de for de, _ in e.tags], ["gibtesnichtimvokabular"])

    def test_allerweltswoerter_werden_verworfen(self):
        """Der Auftragstext bittet darum, die Sperrliste setzt es
        durch. »foto« tauchte trotz Verbot dreimal wieder auf."""
        e = v.antwort_auspacken(self._antwort(["foto", "baum", "Detail"]))
        self.assertEqual([de for de, _ in e.tags], ["baum"])

    def test_nur_allerweltswoerter_gilt_als_fehlschlag(self):
        """Ein Bild ohne Schlagwort ist kein Ergebnis."""
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen):
            v.antwort_auspacken(self._antwort(["foto", "bild"]))

    def test_das_vokabular_enthaelt_die_gesetzten_begriffe(self):
        """Farben, Gattungen und Monate werden gemessen oder gelesen –
        das Modell darf sie nicht zur Abstimmung stellen."""
        from bilderkartei import vokabular

        for wort in ("farbig", "nahaufnahme", "landschaft"):
            with self.subTest(wort=wort):
                self.assertIn(wort, vokabular.BEGRIFFE)

    def test_kein_gesperrtes_wort_steht_im_vokabular(self):
        from bilderkartei import vokabular

        self.assertEqual(set(vokabular.BEGRIFFE) & v.GESPERRT, set())

    def test_der_systemtext_ist_lang_genug_zum_zwischenspeichern(self):
        """Haiku 5.5 speichert ab 512 Token – darunter geschieht
        einfach nichts, ohne Fehler. Bei 3778 Bildern wäre das der
        Unterschied zwischen einem und zwanzig Dollar."""
        self.assertGreater(len(v.systemtext()) // 4, 512)

    def test_die_anfrage_bittet_um_zwischenspeicherung(self):
        from bilderkartei.vorschau import Vorschau

        anfrage = v.anfrage_bauen(Vorschau(b"x", 10, 10, "direkt"))
        self.assertEqual(
            anfrage["system"][0]["cache_control"], {"type": "ephemeral"}
        )


class AbgeschnitteneAntwortTest(unittest.TestCase):
    """Eine abgebrochene Antwort ist etwas anderes als eine kaputte.

    Am 02.12.2026 bekam Stephan viermal »Unterminated string starting
    at: line 1 column 670 (char 669)« zu lesen. Die Zeichennummer
    beschreibt eine Datei, die er nie zu Gesicht bekommt; was ihm fehlte,
    war die Auskunft, ob er etwas tun muss.
    """

    def test_abgeschnitten_wird_erkannt(self):
        text = '{"kategorie": "Natur", "beschreibung_de": "Ein Baum im'
        self.assertTrue(v._bricht_ab(text))

    def test_vollstaendiges_json_bricht_nicht_ab(self):
        self.assertFalse(v._bricht_ab('{"a": [1, 2], "b": {"c": "d"}}'))

    def test_klammer_im_text_zaehlt_nicht_mit(self):
        """Auf Schildern und Graffiti steht so etwas."""
        self.assertFalse(v._bricht_ab('{"text_im_bild": "Zimmer {12} frei"}'))

    def test_maskiertes_anfuehrungszeichen_schliesst_nicht(self):
        self.assertFalse(v._bricht_ab('{"text_im_bild": "Schild \\"Halt\\""}'))

    def test_meldung_nennt_die_laenge_und_keine_zeichennummer(self):
        text = '{"kategorie": "Natur", "beschreibung_de": "Ein Baum im'
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen) as fall:
            v.antwort_auspacken(text)
        satz = str(fall.exception)
        self.assertIn("zu lang", satz)
        for jargon in ("JSON", "column", "char", "line"):
            self.assertNotIn(jargon, satz, f"»{jargon}« gehört nicht in eine Meldung")

    def test_kaputtes_json_meldet_etwas_anderes(self):
        with self.assertRaises(v.VerschlagwortungFehlgeschlagen) as fall:
            v.antwort_auspacken('{"a": 1,, }')
        satz = str(fall.exception)
        self.assertIn("nicht auswerten", satz)
        self.assertNotIn("JSON", satz)

    def test_die_grenze_hat_abstand_zum_gemessenen_bedarf(self):
        """Gemessen am 02.12.2026: 1191 und 1172 Token je Bild."""
        self.assertGreaterEqual(
            v.ANTWORT_TOKEN, 2 * v.AUSGABE_SCHAETZUNG,
            "Die Obergrenze braucht Luft über dem Erfahrungswert",
        )

    def test_die_schaetzung_haengt_nicht_an_der_grenze(self):
        """Sonst verdoppelt sich die Kostenanzeige, wenn jemand den
        Sicherheitsabstand vergrößert."""
        vorher = v.kosten_schaetzen(100, 350).dollar
        alt = v.ANTWORT_TOKEN
        try:
            v.ANTWORT_TOKEN = alt * 2
            self.assertEqual(v.kosten_schaetzen(100, 350).dollar, vorher)
        finally:
            v.ANTWORT_TOKEN = alt
