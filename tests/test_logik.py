"""Tests für die Rechenlogik des Haushaltsplans.

Läuft ohne Home-Assistant-Installation: die wenigen HA-Bausteine, die
store.py benutzt (Speicher, Signal, Uhrzeit), werden hier durch Attrappen
ersetzt. Getestet wird damit genau das, was rechnen können muss -
Punkte, Übertrag, Monatswechsel.

Aufruf:  python tests/test_logik.py
"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
import types
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Attrappen für Home Assistant
# ---------------------------------------------------------------------------

FAKE_NOW = datetime(2026, 8, 11, 12, 0, 0)
_counter = {"n": 0}


def _set_now(new: datetime) -> None:
    global FAKE_NOW
    FAKE_NOW = new


def _now() -> datetime:
    return FAKE_NOW


def _utcnow() -> datetime:
    # Streng aufsteigend, damit "letzter Eintrag" eindeutig ist.
    _counter["n"] += 1
    return datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(
        seconds=_counter["n"]
    )


def _install_fakes() -> None:
    ha = types.ModuleType("homeassistant")
    ha.__path__ = []
    core = types.ModuleType("homeassistant.core")
    core.HomeAssistant = object

    helpers = types.ModuleType("homeassistant.helpers")
    helpers.__path__ = []
    dispatcher = types.ModuleType("homeassistant.helpers.dispatcher")
    dispatcher.async_dispatcher_send = lambda *args, **kwargs: None

    storage = types.ModuleType("homeassistant.helpers.storage")

    class FakeStore:
        """Speicher im Arbeitsspeicher statt in .storage/."""

        _files: dict[str, dict] = {}

        def __init__(self, hass, version, key):
            self.key = key

        async def async_load(self):
            return FakeStore._files.get(self.key)

        async def async_save(self, data):
            # Kopie ablegen, damit spätere Mutationen nicht rückwirken.
            import copy

            FakeStore._files[self.key] = copy.deepcopy(data)

        async def async_remove(self):
            FakeStore._files.pop(self.key, None)

    storage.Store = FakeStore

    util = types.ModuleType("homeassistant.util")
    util.__path__ = []
    dt_mod = types.ModuleType("homeassistant.util.dt")
    dt_mod.now = _now
    dt_mod.utcnow = _utcnow
    util.dt = dt_mod

    ha.core = core
    ha.helpers = helpers
    ha.util = util
    helpers.dispatcher = dispatcher
    helpers.storage = storage

    for name, mod in {
        "homeassistant": ha,
        "homeassistant.core": core,
        "homeassistant.helpers": helpers,
        "homeassistant.helpers.dispatcher": dispatcher,
        "homeassistant.helpers.storage": storage,
        "homeassistant.util": util,
        "homeassistant.util.dt": dt_mod,
    }.items():
        sys.modules[name] = mod

    return FakeStore


FakeStore = _install_fakes()

COMP_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "haushaltsplan"

_pkg = types.ModuleType("hp")
_pkg.__path__ = [str(COMP_DIR)]
sys.modules["hp"] = _pkg


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"hp.{name}", COMP_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"hp.{name}"] = module
    spec.loader.exec_module(module)
    return module


const = _load("const")
store = _load("store")


class FakeHass:
    """Nur das, was store.py von hass braucht."""

    def async_create_task(self, coro):
        coro.close()  # Speichern passiert im Test ohnehin direkt
        return None


# ---------------------------------------------------------------------------
# Mini-Testgerüst
# ---------------------------------------------------------------------------

_results: list[tuple[str, str]] = []


def check(bedingung: bool, beschreibung: str) -> None:
    _results.append(("OK  " if bedingung else "FEHL", beschreibung))


def check_eq(ist, soll, beschreibung: str) -> None:
    ok = ist == soll
    text = beschreibung if ok else f"{beschreibung}  (ist={ist!r}, soll={soll!r})"
    _results.append(("OK  " if ok else "FEHL", text))


def check_raises(func, beschreibung: str) -> None:
    try:
        func()
    except store.HaushaltsplanError:
        _results.append(("OK  ", beschreibung))
    else:
        _results.append(("FEHL", f"{beschreibung}  (kein Fehler ausgelöst)"))


# ---------------------------------------------------------------------------
# Punktwerte einlesen
# ---------------------------------------------------------------------------


def test_punktwerte() -> None:
    check_eq(store.parse_points("4"), 8, "4 Punkte sind 8 halbe")
    check_eq(store.parse_points("0,5"), 1, "0,5 mit Komma")
    check_eq(store.parse_points("0.5"), 1, "0.5 mit Punkt")
    check_eq(store.parse_points("1/2"), 1, "1/2 als Bruch")
    check_eq(store.parse_points(" 3 "), 6, "Leerzeichen stören nicht")
    check_raises(lambda: store.parse_points("0,3"), "0,3 wird abgelehnt")
    check_raises(lambda: store.parse_points("abc"), "Text wird abgelehnt")
    check_raises(lambda: store.parse_points("0"), "0 Punkte werden abgelehnt")
    check_raises(lambda: store.parse_points("-2"), "negative Punkte abgelehnt")

    check_eq(store.format_points(8), "4", "8 halbe werden als 4 angezeigt")
    check_eq(store.format_points(1), "0,5", "1 halber wird als 0,5 angezeigt")


def test_aufgabenliste() -> None:
    text = store.tasks_to_text(const.DEFAULT_TASKS)
    zurueck = store.parse_tasks_text(text)
    check_eq(zurueck, const.DEFAULT_TASKS, "Aufgabenliste übersteht Text-Umweg")
    check(
        "Kochen = 4" in text and "Kaffee = 0,5" in text,
        "Textform sieht aus wie die Legende auf dem Plan",
    )
    check_eq(
        sum(t["half_points"] for t in const.DEFAULT_TASKS),
        43,
        "Summe aller Aufgabenpunkte ist 21,5 (= 43 halbe)",
    )
    check_raises(
        lambda: store.parse_tasks_text("Kochen 4"), "fehlendes = wird gemeldet"
    )
    check_raises(
        lambda: store.parse_tasks_text("Kochen = 4\nkochen = 2"),
        "doppelte Aufgabe wird gemeldet",
    )
    check_raises(lambda: store.parse_tasks_text("   "), "leere Liste wird gemeldet")
    check_eq(
        store.parse_tasks_text("Müll rausbringen = 1/2"),
        [{"key": "muell_rausbringen", "name": "Müll rausbringen", "half_points": 1}],
        "Umlaute werden im Schlüssel ersetzt",
    )


def test_kuerzel() -> None:
    check_eq(store.compute_initials(["Karin", "Tim"]), ["K", "T"], "K und T")
    check_eq(
        store.compute_initials(["Karin", "Kai"]),
        ["Kar", "Kai"],
        "gleicher Anfangsbuchstabe: verlängert bis eindeutig",
    )
    check_eq(
        store.compute_initials(["anna", "arno"]), ["An", "Ar"], "zwei Buchstaben reichen"
    )
    check_eq(
        store.compute_initials(["Tim", "Tim"]), ["T1", "T2"], "gleiche Namen: Nummern"
    )


def test_uebertrag() -> None:
    p1, p2 = "p1", "p2"
    check_eq(
        store.compute_carry({p1: 120, p2: 80}, const.CARRY_LOSER_NEGATIVE),
        {p1: 0, p2: -40},
        "Führender startet bei 0, der andere bei minus Differenz",
    )
    check_eq(
        store.compute_carry({p1: 80, p2: 120}, const.CARRY_LOSER_NEGATIVE),
        {p1: -40, p2: 0},
        "gilt auch andersherum",
    )
    check_eq(
        store.compute_carry({p1: 100, p2: 100}, const.CARRY_LOSER_NEGATIVE),
        {p1: 0, p2: 0},
        "Gleichstand: beide bei 0",
    )
    geteilt = store.compute_carry({p1: 120, p2: 80}, const.CARRY_SPLIT)
    check_eq(geteilt, {p1: 20, p2: -20}, "Variante Halbieren")
    check_eq(
        geteilt[p1] - geteilt[p2], 40, "Halbieren hält den Abstand von 40 halben Punkten"
    )
    ungerade = store.compute_carry({p1: 21, p2: 0}, const.CARRY_SPLIT)
    check_eq(
        ungerade[p1] - ungerade[p2],
        21,
        "auch bei ungeradem Abstand bleibt der Abstand exakt",
    )


def test_uebertrag_mehrere_personen() -> None:
    """Drei und mehr Personen - die Abstände müssen alle erhalten bleiben."""
    drei = {"p1": 100, "p2": 70, "p3": 40}

    fuehrend = store.compute_carry(drei, const.CARRY_LOSER_NEGATIVE)
    check_eq(
        fuehrend,
        {"p1": 0, "p2": -30, "p3": -60},
        "drei Personen: Führende bei 0, die anderen mit ihrem Rückstand",
    )
    check_eq(
        [fuehrend["p1"] - fuehrend["p2"], fuehrend["p2"] - fuehrend["p3"]],
        [30, 30],
        "alle Abstände bleiben erhalten",
    )

    schnitt = store.compute_carry(drei, const.CARRY_SPLIT)
    check_eq(schnitt, {"p1": 30, "p2": 0, "p3": -30}, "drei Personen am Durchschnitt")
    check_eq(sum(schnitt.values()), 0, "Summe ist null, wenn es glatt aufgeht")

    vier = {"p1": 10, "p2": 9, "p3": 8, "p4": 7}
    v = store.compute_carry(vier, const.CARRY_SPLIT)
    abstaende = [v["p1"] - v["p2"], v["p2"] - v["p3"], v["p3"] - v["p4"]]
    check_eq(abstaende, [1, 1, 1], "vier Personen: Abstände trotz Rundung exakt")
    check(
        all(isinstance(w, int) for w in v.values()),
        "Überträge bleiben ganze halbe Punkte, keine Kommazahlen",
    )

    check_eq(
        store.compute_carry({"p1": 50}, const.CARRY_LOSER_NEGATIVE),
        {"p1": 0},
        "eine einzelne Person startet bei 0",
    )
    check_eq(store.compute_carry({}, const.CARRY_SPLIT), {}, "leere Liste bricht nicht")


def test_personenliste() -> None:
    check_eq(
        store.parse_personen_text("Karin\nJulian\n"),
        ["Karin", "Julian"],
        "zwei Namen eingelesen",
    )
    check_eq(
        store.parse_personen_text("Karin\n\n# Kommentar\nJulian\nMia"),
        ["Karin", "Julian", "Mia"],
        "Leerzeilen und Kommentare werden übersprungen",
    )
    check_raises(
        lambda: store.parse_personen_text("Karin"), "eine Person allein wird abgelehnt"
    )
    check_raises(
        lambda: store.parse_personen_text("Karin\nkarin"),
        "doppelter Name wird abgelehnt",
    )
    check_raises(
        lambda: store.parse_personen_text("\n".join(f"P{i}" for i in range(12))),
        "zu viele Personen werden abgelehnt",
    )


def test_monatsschluessel() -> None:
    check_eq(store.period_of(date(2026, 8, 11)), "2026-08", "Monatsschlüssel")
    check_eq(store.next_period("2026-12"), "2027-01", "Jahreswechsel")
    check_eq(store.next_period("2026-01"), "2026-02", "normaler Monat")
    check(
        "2026-09" > "2026-08" and "2027-01" > "2026-12",
        "Monatsschlüssel lassen sich als Text vergleichen",
    )


# ---------------------------------------------------------------------------
# Kompletter Ablauf
# ---------------------------------------------------------------------------


async def _neuer_plan(key: str = "test") -> "store.HaushaltsplanData":
    FakeStore._files.pop(f"{const.STORAGE_KEY}.{key}", None)
    data = store.HaushaltsplanData(FakeHass(), key)
    await data.async_load(["Karin", "Tim"], const.DEFAULT_CARRY_MODE)
    return data


async def test_ablauf() -> None:
    _set_now(datetime(2026, 8, 11, 12, 0))
    data = await _neuer_plan()
    p1, p2 = data.person_ids

    check_eq(data.period, "2026-08", "Start im aktuellen Monat")
    check_eq(data.total_halves(p1), 0, "Start bei 0 Punkten")

    await data.async_add_entry(p1, "kochen")          # 4
    await data.async_add_entry(p1, "kaffee", count=3)  # 1,5
    await data.async_add_entry(p2, "badezimmer")       # 4

    check_eq(data.total_halves(p1) / 2, 5.5, "Karin: 4 + 3x0,5 = 5,5")
    check_eq(data.total_halves(p2) / 2, 4.0, "Tim: 4")
    check_eq(
        data.task_counts(p1), {"Kochen": 1, "Kaffee": 3}, "Aufgaben je Person gezählt"
    )

    # Kürzel landen tageweise im Plan, mehrfach wenn mehrfach gemacht
    matrix = data.day_matrix()
    check_eq(matrix["11"]["kaffee"], ["K", "K", "K"], "dreimal Kaffee = KKK am 11.")
    check_eq(matrix["11"]["badezimmer"], ["T"], "Tim beim Badezimmer")

    # Rückgängig trifft den letzten Eintrag der Person, nicht den letzten überhaupt
    await data.async_undo(p1)
    check_eq(data.total_halves(p1) / 2, 4.0, "Rückgängig nimmt die 3 Kaffee zurück")
    check_eq(data.total_halves(p2) / 2, 4.0, "Tim bleibt unberührt")

    # Nachtragen mit Datum
    await data.async_add_entry(p2, "einkaufen", day=date(2026, 8, 3))
    check_eq(data.total_halves(p2) / 2, 6.0, "Nachtrag zählt mit")
    check_eq(list(data.day_matrix()["03"]), ["einkaufen"], "Nachtrag am 3. sichtbar")

    # Zukunft ist keine erledigte Arbeit
    try:
        await data.async_add_entry(p1, "kochen", day=date(2026, 9, 1))
        check(False, "Datum in der Zukunft wird abgelehnt")
    except store.HaushaltsplanError:
        check(True, "Datum in der Zukunft wird abgelehnt")


async def test_feld_leeren() -> None:
    """Einzelnes Feld im Plan löschen, wie Radieren auf Papier."""
    _set_now(datetime(2026, 8, 11, 12, 0))
    data = await _neuer_plan("leeren")
    p1, p2 = data.person_ids

    await data.async_add_entry(p1, "kaffee", count=3)
    await data.async_add_entry(p2, "kochen")

    await data.async_remove_entry(None, "kaffee", date(2026, 8, 11))
    check_eq(
        data.day_matrix()["11"]["kaffee"],
        ["K", "K"],
        "von KKK bleibt KK übrig - ein Strich weg, nicht alle",
    )
    check_eq(data.total_halves(p1) / 2, 1.0, "Punkte sinken um 0,5")

    check_eq(data.total_halves(p2) / 2, 4.0, "anderes Feld unberührt")
    await data.async_remove_entry(p2, "kochen", date(2026, 8, 11))
    check_eq(data.total_halves(p2) / 2, 0.0, "Feld von Tim geleert")

    try:
        await data.async_remove_entry(None, "kochen", date(2026, 8, 11))
        check(False, "leeres Feld löschen meldet sich")
    except store.HaushaltsplanError:
        check(True, "leeres Feld löschen meldet sich")

    # Nur die eigene Person treffen, nicht die des anderen
    await data.async_add_entry(p1, "muell")
    await data.async_add_entry(p2, "muell")
    await data.async_remove_entry(p1, "muell", date(2026, 8, 11))
    check_eq(
        data.day_matrix()["11"]["muell"], ["T"], "Karins Strich weg, Tims bleibt"
    )


async def test_monatsabschluss() -> None:
    _set_now(datetime(2026, 8, 20, 12, 0))
    data = await _neuer_plan("abschluss")
    p1, p2 = data.person_ids

    for _ in range(10):
        await data.async_add_entry(p1, "kochen")   # 10 x 4 = 40
    for _ in range(5):
        await data.async_add_entry(p2, "kochen")   # 5 x 4 = 20

    record = await data.async_close_month()
    check_eq(record["period"], "2026-08", "abgerechnet wurde der August")
    check_eq(record["totals"], {p1: 80, p2: 40}, "Endstand 40 zu 20 Punkte")
    check_eq(data.period, "2026-09", "danach läuft der September")
    check_eq(data.carry_halves(p1) / 2, 0.0, "Karin startet bei 0")
    check_eq(data.carry_halves(p2) / 2, -20.0, "Tim startet bei -20")
    check_eq(data.raw_halves(p1), 0, "der neue Monat hat noch keine Einträge")

    # Schuld wird abgearbeitet, nicht vergessen
    _set_now(datetime(2026, 9, 2, 10, 0))
    for _ in range(3):
        await data.async_add_entry(p2, "kochen", day=date(2026, 9, 2))  # +12
    check_eq(data.total_halves(p2) / 2, -8.0, "-20 + 12 = -8")

    # Nachtragen in einen abgerechneten Monat würde stillschweigend nicht zählen
    try:
        await data.async_add_entry(p2, "kochen", day=date(2026, 8, 30))
        check(False, "Nachtrag in abgerechneten Monat wird abgelehnt")
    except store.HaushaltsplanError:
        check(True, "Nachtrag in abgerechneten Monat wird abgelehnt")


async def test_monatswechsel_nachholen() -> None:
    """Home Assistant war über den Monatswechsel aus."""
    _set_now(datetime(2026, 8, 20, 12, 0))
    data = await _neuer_plan("nachholen")
    p1, p2 = data.person_ids
    for _ in range(10):
        await data.async_add_entry(p1, "kochen")  # 40 Punkte Vorsprung

    _set_now(datetime(2026, 11, 3, 0, 0, 30))
    geschlossen = await data.async_check_rollover()
    check_eq(geschlossen, 3, "August, September und Oktober werden nachgeholt")
    check_eq(data.period, "2026-11", "jetzt läuft der November")
    check_eq(data.carry_halves(p2) / 2, -40.0, "Rückstand bleibt über leere Monate")
    check_eq(data.carry_halves(p1) / 2, 0.0, "Führender bleibt bei 0")

    nochmal = await data.async_check_rollover()
    check_eq(nochmal, 0, "zweiter Aufruf am selben Tag rechnet nicht doppelt ab")


async def test_punktwert_aenderung() -> None:
    """Punkte einer Aufgabe später ändern - alte Einträge bleiben, wie sie waren."""
    _set_now(datetime(2026, 8, 11, 12, 0))
    data = await _neuer_plan("aenderung")
    p1 = data.person_ids[0]

    await data.async_add_entry(p1, "kochen")
    check_eq(data.total_halves(p1) / 2, 4.0, "Kochen zählt 4")

    neue_liste = store.parse_tasks_text("Kochen = 6\nKaffee = 0,5")
    data.apply_options(["Karin", "Tim"], const.DEFAULT_CARRY_MODE, neue_liste)

    check_eq(data.total_halves(p1) / 2, 4.0, "alter Eintrag behält seine 4 Punkte")
    await data.async_add_entry(p1, "kochen")
    check_eq(data.total_halves(p1) / 2, 10.0, "der neue Eintrag zählt 6")


async def test_speichern_und_laden() -> None:
    """Nach einem Neustart von Home Assistant muss alles noch da sein."""
    _set_now(datetime(2026, 8, 11, 12, 0))
    data = await _neuer_plan("neustart")
    p1 = data.person_ids[0]
    await data.async_add_entry(p1, "boden_wischen")

    wieder = store.HaushaltsplanData(FakeHass(), "neustart")
    await wieder.async_load(["Karin", "Tim"], const.DEFAULT_CARRY_MODE)
    check_eq(wieder.total_halves(p1) / 2, 3.0, "Punkte überleben den Neustart")
    check_eq(wieder.period, "2026-08", "Monat überlebt den Neustart")

    # Umbenennen darf die Zuordnung alter Einträge nicht zerstören
    wieder.apply_options(["Karina", "Tim"], const.DEFAULT_CARRY_MODE)
    check_eq(wieder.total_halves(p1) / 2, 3.0, "Umbenennen ändert die Punkte nicht")
    check_eq(wieder.persons[0]["name"], "Karina", "neuer Name kommt an")


def test_namensaufloesung() -> None:
    async def lauf():
        data = await _neuer_plan("aufloesung")
        check_eq(data.resolve_person("Karin"), "p1", "Person über Namen")
        check_eq(data.resolve_person("karin"), "p1", "Groß/klein egal")
        check_eq(data.resolve_person("T"), "p2", "Person über Kürzel")
        check_raises(lambda: data.resolve_person("Bob"), "unbekannte Person meldet sich")
        check_eq(data.resolve_task("Kochen")["key"], "kochen", "Aufgabe über Namen")
        check_eq(
            data.resolve_task("Oberflächen wischen")["key"],
            "oberflaechen_wischen",
            "Aufgabe mit Umlaut",
        )
        check_raises(lambda: data.resolve_task("Rasen"), "unbekannte Aufgabe meldet sich")

    asyncio.run(lauf())


async def test_personen_aendern() -> None:
    """Umbenennen, dazunehmen, entfernen - ohne alte Punkte zu verlieren."""
    _set_now(datetime(2026, 8, 11, 12, 0))
    data = await _neuer_plan("personen")
    p1, p2 = data.person_ids

    await data.async_add_entry(p1, "kochen")
    await data.async_add_entry(p2, "badezimmer")

    # Umbenennen trifft dieselbe Stelle, die ID bleibt
    data.apply_options(["Karina", "Julian"], const.DEFAULT_CARRY_MODE)
    check_eq(data.person_ids, [p1, p2], "Umbenennen laesst die IDs unberuehrt")
    check_eq(data.total_halves(p1) / 2, 4.0, "Punkte bleiben nach Umbenennen")

    # Dritte Person dazu
    data.apply_options(["Karina", "Julian", "Mia"], const.DEFAULT_CARRY_MODE)
    check_eq(len(data.persons), 3, "dritte Person ist dabei")
    p3 = data.person_ids[2]
    check_eq(data.total_halves(p3), 0, "neue Person startet bei null")
    check_eq(
        [p["initial"] for p in data.persons],
        ["K", "J", "M"],
        "Kuerzel fuer drei Personen",
    )

    await data.async_add_entry(p3, "kaffee", count=2)
    check_eq(data.total_halves(p3) / 2, 1.0, "neue Person kann eintragen")

    # Abrechnung mit drei Personen
    record = await data.async_close_month()
    check_eq(
        record["totals"],
        {p1: 8, p2: 8, p3: 2},
        "Endstand aller drei wird abgerechnet",
    )
    check_eq(
        data.carry_halves(p3) / 2, -3.0, "Mia startet mit 3 Punkten Rueckstand"
    )

    # Entfernen: Punkte der Uebrigen bleiben, Eintraege gehen nicht verloren
    vorher = len(data._data["entries"])
    data.apply_options(["Karina", "Julian"], const.DEFAULT_CARRY_MODE)
    check_eq(len(data.persons), 2, "Mia ist wieder raus")
    check_eq(
        len(data._data["entries"]), vorher, "ihre Eintraege bleiben gespeichert"
    )
    check_eq(data.total_halves(p1) / 2, 0.0, "Karinas Uebertrag unveraendert")

    # Wieder dazunehmen: alte Eintraege sind wieder da, aber neue ID
    data.apply_options(["Karina", "Julian", "Mia"], const.DEFAULT_CARRY_MODE)
    check(
        data.person_ids[2] != p3,
        "wieder aufgenommene Person bekommt eine neue ID, erbt also nichts",
    )


async def test_personen_aus_benutzern() -> None:
    """Personen aus den Home-Assistant-Benutzern - ohne Punkte zu verlieren."""
    _set_now(datetime(2026, 8, 11, 12, 0))
    data = await _neuer_plan("benutzer")
    p1, p2 = data.person_ids
    await data.async_add_entry(p1, "kochen")        # Karin 4
    await data.async_add_entry(p2, "badezimmer")    # Tim 4

    # Von Hand angelegte Personen werden einmalig über den Namen zugeordnet
    check(
        data.personen_aus_benutzern([("u1", "Karin"), ("u2", "Tim")]),
        "erstmaliger Abgleich meldet eine Änderung (Kennungen kommen dazu)",
    )
    check_eq(data.person_ids, [p1, p2], "IDs bleiben, die Personen sind dieselben")
    check_eq(data.total_halves(p1) / 2, 4.0, "Karins Punkte bleiben")
    check(
        not data.personen_aus_benutzern([("u1", "Karin"), ("u2", "Tim")]),
        "gleicher Stand: keine Änderung",
    )

    # Umbenennen: erkannt an der Kennung, nicht am Namen
    data.personen_aus_benutzern([("u1", "Karina"), ("u2", "Tim")])
    check_eq(data.person_ids, [p1, p2], "umbenannter Benutzer bleibt dieselbe Person")
    check_eq(data.persons[0]["name"], "Karina", "neuer Name kommt an")
    check_eq(data.total_halves(p1) / 2, 4.0, "Punkte folgen der Umbenennung")

    # Dritter Benutzer
    data.personen_aus_benutzern(
        [("u1", "Karina"), ("u2", "Tim"), ("u3", "Mia")]
    )
    check_eq(len(data.persons), 3, "neuer Benutzer wird Person")
    p3 = data.person_ids[2]
    check(p3 not in (p1, p2), "bekommt eine eigene ID")
    check_eq(data.total_halves(p3), 0, "startet bei null")
    await data.async_add_entry(p3, "kaffee")

    # Benutzer entfernt: Person fällt raus, Einträge bleiben gespeichert
    vorher = len(data._data["entries"])
    data.personen_aus_benutzern([("u1", "Karina"), ("u3", "Mia")])
    check_eq(data.person_ids, [p1, p3], "entfernter Benutzer ist nicht mehr dabei")
    check_eq(len(data._data["entries"]), vorher, "seine Einträge bleiben gespeichert")
    check_eq(data.total_halves(p3) / 2, 0.5, "Mias Punkte bleiben")

    # Neuer Benutzer erbt nicht die ID der Person, deren Einträge noch da sind
    data.personen_aus_benutzern([("u1", "Karina"), ("u3", "Mia"), ("u4", "Tom")])
    check(
        data.person_ids[2] not in (p1, p2, p3),
        "neuer Benutzer bekommt nicht die ID eines früheren (Einträge sind noch da)",
    )

    # Zu wenige Benutzer: nichts ändern
    vor = list(data.person_ids)
    check(not data.personen_aus_benutzern([("u1", "Karina")]), "ein Benutzer: keine Änderung")
    check_eq(data.person_ids, vor, "Liste bleibt unverändert")
    check(not data.personen_aus_benutzern([]), "kein Benutzer: keine Änderung")

    # Zu viele: nur die ersten sechs
    viele = [(f"u{i}", f"Person{i}") for i in range(1, 10)]
    data.personen_aus_benutzern(viele)
    check_eq(len(data.persons), const.MAX_PERSONEN, "höchstens sechs Personen")

    # Wer zu keinem Benutzer passt, fällt beim Einschalten raus
    data2 = await _neuer_plan("benutzer2")
    q1, q2 = data2.person_ids
    await data2.async_add_entry(q1, "kochen")
    data2.personen_aus_benutzern([("a", "Anna"), ("b", "Ben")])
    check(
        q1 not in data2.person_ids or data2.persons[0]["name"] == "Anna",
        "von Hand angelegte Person ohne passenden Benutzer wird ersetzt",
    )


async def test_auto_modus_laedt_ohne_umbenennen() -> None:
    """Im Auto-Modus darf die Namenliste die Personen nicht mehr anfassen."""
    _set_now(datetime(2026, 8, 11, 12, 0))
    FakeStore._files.pop(f"{const.STORAGE_KEY}.auto", None)
    data = store.HaushaltsplanData(FakeHass(), "auto")
    await data.async_load(["Karin", "Julian"], const.DEFAULT_CARRY_MODE)
    data.personen_aus_benutzern([("u1", "Karin"), ("u2", "Julian"), ("u3", "Mia")])
    await data.async_save()

    wieder = store.HaushaltsplanData(FakeHass(), "auto")
    # Veraltete Namenliste mit nur zwei Personen: im Auto-Modus ohne Wirkung
    await wieder.async_load(
        ["Karin", "Julian"], const.DEFAULT_CARRY_MODE, personen_automatisch=True
    )
    check_eq(len(wieder.persons), 3, "dritte Person wird nicht gestrichen")
    check_eq(
        [p["name"] for p in wieder.persons], ["Karin", "Julian", "Mia"],
        "Namen bleiben, wie sie die Benutzer vorgeben",
    )

    # Ohne Auto-Modus gilt weiter die Liste (bisheriges Verhalten)
    manuell = store.HaushaltsplanData(FakeHass(), "auto")
    await manuell.async_load(["Karin", "Julian"], const.DEFAULT_CARRY_MODE)
    check_eq(len(manuell.persons), 2, "ohne Auto-Modus gilt die Liste wie früher")


def main() -> int:
    test_punktwerte()
    test_aufgabenliste()
    test_kuerzel()
    test_uebertrag()
    test_uebertrag_mehrere_personen()
    test_personenliste()
    test_monatsschluessel()
    asyncio.run(test_ablauf())
    asyncio.run(test_feld_leeren())
    asyncio.run(test_monatsabschluss())
    asyncio.run(test_monatswechsel_nachholen())
    asyncio.run(test_punktwert_aenderung())
    asyncio.run(test_speichern_und_laden())
    test_namensaufloesung()
    asyncio.run(test_personen_aendern())
    asyncio.run(test_personen_aus_benutzern())
    asyncio.run(test_auto_modus_laedt_ohne_umbenennen())

    fehler = 0
    for status, text in _results:
        if status == "FEHL":
            fehler += 1
        print(f"[{status}] {text}")
    print(f"\n{len(_results) - fehler} von {len(_results)} Prüfungen bestanden.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
