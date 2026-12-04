"""Datenhaltung, Punkteberechnung und Monatsabschluss."""

from __future__ import annotations

import logging
import re
import uuid
from datetime import date, datetime
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CARRY_LOSER_NEGATIVE,
    CARRY_SPLIT,
    DEFAULT_CARRY_MODE,
    DEFAULT_TASKS,
    DOMAIN,
    HALF,
    MAX_PERSONEN,
    MIN_PERSONEN,
    SIGNAL_UPDATE,
    STORAGE_KEY,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)


class HaushaltsplanError(Exception):
    """Fehler, der als Klartext beim Nutzer ankommen soll."""


def period_of(day: date) -> str:
    """Monatsschlüssel, z.B. '2026-08'."""
    return f"{day.year:04d}-{day.month:02d}"


def next_period(period: str) -> str:
    """Folgemonat zu einem Monatsschlüssel."""
    year, month = (int(part) for part in period.split("-"))
    if month == 12:
        return f"{year + 1:04d}-01"
    return f"{year:04d}-{month + 1:02d}"


def first_day_of(period: str) -> date:
    """Erster Tag eines Monatsschlüssels."""
    year, month = (int(part) for part in period.split("-"))
    return date(year, month, 1)


def slugify_key(name: str) -> str:
    """Aufgabenname zu einem stabilen Schlüssel."""
    text = name.strip().lower()
    for src, dst in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(src, dst)
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    return text or "aufgabe"


def parse_points(text: str) -> int:
    """'4', '0,5', '0.5' oder '1/2' zu halben Punkten (Ganzzahl)."""
    raw = text.strip().replace(",", ".")
    if "/" in raw:
        zaehler, _, nenner = raw.partition("/")
        try:
            value = float(zaehler) / float(nenner)
        except (ValueError, ZeroDivisionError) as err:
            raise HaushaltsplanError(f"Punktwert nicht lesbar: {text!r}") from err
    else:
        try:
            value = float(raw)
        except ValueError as err:
            raise HaushaltsplanError(f"Punktwert nicht lesbar: {text!r}") from err

    halves = value * HALF
    if abs(halves - round(halves)) > 1e-9:
        raise HaushaltsplanError(
            f"Punktwert {text!r} ist keine ganze oder halbe Zahl."
        )
    halves = int(round(halves))
    if halves <= 0:
        raise HaushaltsplanError(f"Punktwert {text!r} muss größer als 0 sein.")
    return halves


def parse_tasks_text(text: str) -> list[dict[str, Any]]:
    """Mehrzeiligen Text 'Name = Punkte' zu einer Aufgabenliste."""
    tasks: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line_no, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, sep, points = line.partition("=")
        if not sep:
            raise HaushaltsplanError(
                f"Zeile {line_no}: erwartet wird 'Name = Punkte', gelesen: {line!r}"
            )
        name = name.strip()
        if not name:
            raise HaushaltsplanError(f"Zeile {line_no}: Name fehlt.")
        key = slugify_key(name)
        if key in seen:
            raise HaushaltsplanError(f"Aufgabe {name!r} kommt doppelt vor.")
        seen.add(key)
        tasks.append({"key": key, "name": name, "half_points": parse_points(points)})
    if not tasks:
        raise HaushaltsplanError("Es muss mindestens eine Aufgabe übrig bleiben.")
    return tasks


def parse_personen_text(text: str) -> list[str]:
    """Mehrzeiligen Text zu einer Namensliste, eine Person je Zeile."""
    namen: list[str] = []
    gesehen: set[str] = set()
    for nummer, zeile in enumerate(text.splitlines(), start=1):
        name = zeile.strip()
        if not name or name.startswith("#"):
            continue
        if name.casefold() in gesehen:
            raise HaushaltsplanError(f"Der Name {name!r} kommt doppelt vor.")
        gesehen.add(name.casefold())
        namen.append(name)
        if nummer > 200:
            break
    if len(namen) < MIN_PERSONEN:
        raise HaushaltsplanError(
            f"Es müssen mindestens {MIN_PERSONEN} Personen eingetragen sein."
        )
    if len(namen) > MAX_PERSONEN:
        raise HaushaltsplanError(
            f"Höchstens {MAX_PERSONEN} Personen. Mehr würde den Plan am Handy "
            "unbrauchbar machen."
        )
    return namen


def personen_to_text(namen: list[str]) -> str:
    return "\n".join(namen)


def tasks_to_text(tasks: list[dict[str, Any]]) -> str:
    """Aufgabenliste zurück in das bearbeitbare Textformat."""
    lines = []
    for task in tasks:
        lines.append(f"{task['name']} = {format_points(task['half_points'])}")
    return "\n".join(lines)


def format_points(halves: int) -> str:
    """Halbe Punkte als deutsche Zahl: 8 -> '4', 1 -> '0,5'."""
    value = halves / HALF
    if value == int(value):
        return str(int(value))
    return f"{value:.1f}".replace(".", ",")


def compute_initials(names: list[str]) -> list[str]:
    """Kürzel für den Plan: so kurz wie möglich, aber eindeutig."""
    cleaned = [name.strip() or "?" for name in names]
    longest = max(len(name) for name in cleaned)
    for length in range(1, longest + 1):
        candidates = [name[:length].capitalize() for name in cleaned]
        if len({c.casefold() for c in candidates}) == len(candidates):
            return candidates
    # Namen sind identisch: durchnummerieren, sonst sieht man im Plan
    # nicht mehr, wer den Eintrag gemacht hat.
    return [f"{name[:1].capitalize()}{i + 1}" for i, name in enumerate(cleaned)]


def compute_carry(totals: dict[str, int], mode: str) -> dict[str, int]:
    """Übertrag in den Folgemonat, in halben Punkten.

    Funktioniert für beliebig viele Personen. Beide Varianten halten die
    Abstände zwischen allen Beteiligten exakt fest, sie verschieben nur
    den gemeinsamen Nullpunkt:

      loser_negative: Die führende Person startet bei 0, alle anderen mit
                      ihrem jeweiligen Rückstand im Minus.
      split:          Der Nullpunkt liegt beim Durchschnitt - wer über dem
                      Schnitt liegt, startet im Plus, wer darunter, im Minus.

    Bei "split" wird der Durchschnitt abgerundet, wenn er nicht glatt
    aufgeht. Die Abstände bleiben dadurch unberührt, nur die Summe ist
    dann um bis zu einen halben Punkt je Person zu hoch.
    """
    if not totals:
        return {}

    if mode not in (CARRY_LOSER_NEGATIVE, CARRY_SPLIT):
        _LOGGER.warning("Unbekannter Übertrag-Modus %s, nutze Standard", mode)
        mode = CARRY_LOSER_NEGATIVE

    if mode == CARRY_SPLIT:
        nullpunkt = sum(totals.values()) // len(totals)  # floor
    else:
        nullpunkt = max(totals.values())

    return {pid: wert - nullpunkt for pid, wert in totals.items()}


class HaushaltsplanData:
    """Hält den kompletten Zustand einer Haushaltsplan-Instanz."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self._store: Store = Store(
            hass, STORAGE_VERSION, f"{STORAGE_KEY}.{entry_id}"
        )
        self._data: dict[str, Any] = {}

    # ------------------------------------------------------------------
    # Laden und Speichern
    # ------------------------------------------------------------------

    async def async_load(
        self,
        names: list[str],
        carry_mode: str,
        tasks: list[dict[str, Any]] | None = None,
        personen_automatisch: bool = False,
    ) -> None:
        """Gespeicherte Daten laden oder frisch anlegen.

        Bei "personen_automatisch" kommen die Personen aus den Home-Assistant-
        Benutzern (siehe personen_aus_benutzern). Die Namenliste aus den
        Einstellungen wird dann nur noch fürs allererste Anlegen gebraucht
        und danach nicht mehr positionsweise angewendet - sonst würde sie
        jedes Mal Personen umbenennen oder streichen.
        """
        stored = await self._store.async_load()
        if stored is None:
            personen = [
                {"id": f"p{i + 1}", "name": name} for i, name in enumerate(names)
            ]
            stored = {
                "period": period_of(dt_util.now().date()),
                "persons": personen,
                "tasks": [dict(task) for task in DEFAULT_TASKS],
                "entries": [],
                "carry": {p["id"]: 0 for p in personen},
                "archive": [],
                "carry_mode": carry_mode,
            }
            self._data = stored
            await self.async_save()
        else:
            self._data = stored
        self.apply_options(
            None if personen_automatisch else names, carry_mode, tasks
        )

    def apply_options(
        self,
        names: list[str] | None,
        carry_mode: str,
        tasks: list[dict[str, Any]] | None = None,
    ) -> None:
        """Namen, Übertrag-Modus und Aufgabenliste aus den Einstellungen übernehmen.

        Bereits gemachte Einträge bleiben davon unberührt: sie tragen ihren
        Punktwert selbst, eine spätere Änderung rechnet also nicht rückwirkend.
        """
        changed = self._personen_angleichen(names) if names is not None else False
        if self._data.get("carry_mode") != carry_mode:
            self._data["carry_mode"] = carry_mode
            changed = True
        if tasks is not None and tasks != self._data.get("tasks"):
            self._data["tasks"] = [dict(task) for task in tasks]
            changed = True
        if changed:
            self.hass.async_create_task(self.async_save())

    def _personen_angleichen(self, names: list[str]) -> bool:
        """Personenliste an die Einstellungen angleichen.

        Umbenennen trifft die Person an derselben Stelle der Liste, die ID
        bleibt. Dadurch behalten alte Einträge ihre Zuordnung. Neue Namen
        hinten dran bekommen eine neue ID und starten bei null.

        Wird jemand entfernt, bleiben dessen Einträge gespeichert, zählen
        aber nicht mehr mit. Trägt man den Namen wieder ein, ist alles
        wieder da.
        """
        alt = self._data["persons"]
        geaendert = False

        neu: list[dict[str, Any]] = []
        for index, name in enumerate(names):
            if index < len(alt):
                if alt[index]["name"] != name:
                    geaendert = True
                neu.append({"id": alt[index]["id"], "name": name})
            else:
                # Freie ID suchen, damit eine früher entfernte Person nicht
                # versehentlich deren alte Einträge erbt.
                belegt = {p["id"] for p in alt} | {p["id"] for p in neu}
                belegt |= {e["person"] for e in self._data.get("entries", [])}
                nummer = 1
                while f"p{nummer}" in belegt:
                    nummer += 1
                neu.append({"id": f"p{nummer}", "name": name})
                geaendert = True

        if len(neu) != len(alt):
            geaendert = True

        if geaendert:
            self._data["persons"] = neu
            carry = self._data.get("carry", {})
            self._data["carry"] = {p["id"]: carry.get(p["id"], 0) for p in neu}
        return geaendert

    def personen_aus_benutzern(self, benutzer: list[tuple[str, str]]) -> bool:
        """Personenliste aus den Home-Assistant-Benutzern bilden.

        "benutzer" sind Paare (Benutzer-Kennung, Name) in stabiler Reihenfolge.

        Wiedererkannt wird an der Kennung, nicht am Namen: Wird ein Benutzer
        umbenannt, bleibt es dieselbe Person mit denselben Punkten. Personen,
        die früher von Hand angelegt wurden, werden einmalig über ihren Namen
        einem Benutzer zugeordnet; wer zu keinem passt, fällt aus der Liste
        (die Einträge bleiben gespeichert, zählen aber nicht mehr mit).

        Zu wenige oder zu viele Benutzer: bei weniger als MIN_PERSONEN bleibt
        alles unverändert, bei mehr als MAX_PERSONEN zählen die ersten.

        Gibt True zurück, wenn sich die Liste geändert hat.
        """
        if len(benutzer) < MIN_PERSONEN:
            return False
        benutzer = benutzer[:MAX_PERSONEN]

        alt = self._data["persons"]
        nach_kennung = {p["user_id"]: p for p in alt if p.get("user_id")}
        # Von Hand angelegte Personen, noch keinem Benutzer zugeordnet
        nach_name = {
            p["name"].casefold(): p for p in alt if not p.get("user_id")
        }
        belegt = {p["id"] for p in alt} | {
            e["person"] for e in self._data.get("entries", [])
        }

        neu: list[dict[str, Any]] = []
        for kennung, name in benutzer:
            bekannt = nach_kennung.get(kennung) or nach_name.pop(
                name.casefold(), None
            )
            if bekannt is not None:
                person_id = bekannt["id"]
            else:
                # Freie ID, damit niemand die Einträge einer früheren Person erbt
                nummer = 1
                while f"p{nummer}" in belegt:
                    nummer += 1
                person_id = f"p{nummer}"
                belegt.add(person_id)
            neu.append({"id": person_id, "name": name, "user_id": kennung})

        if neu == alt:
            return False

        self._data["persons"] = neu
        carry = self._data.get("carry", {})
        self._data["carry"] = {p["id"]: carry.get(p["id"], 0) for p in neu}
        return True

    async def async_save(self) -> None:
        await self._store.async_save(self._data)

    async def async_remove(self) -> None:
        """Daten löschen, wenn die Integration entfernt wird."""
        await self._store.async_remove()

    def _notify(self) -> None:
        async_dispatcher_send(self.hass, f"{SIGNAL_UPDATE}_{self.entry_id}")

    # ------------------------------------------------------------------
    # Lesezugriffe
    # ------------------------------------------------------------------

    def _person(self, person_id: str) -> dict[str, Any]:
        for person in self._data["persons"]:
            if person["id"] == person_id:
                return person
        raise HaushaltsplanError(f"Unbekannte Person: {person_id}")

    @property
    def person_ids(self) -> list[str]:
        """IDs der zurzeit eingetragenen Personen, in ihrer Reihenfolge."""
        return [p["id"] for p in self._data["persons"]]

    @property
    def persons(self) -> list[dict[str, Any]]:
        """Personen inklusive berechnetem Kürzel."""
        eintraege = self._data["persons"]
        initials = compute_initials([p["name"] for p in eintraege])
        return [
            {"id": p["id"], "name": p["name"], "initial": initials[i]}
            for i, p in enumerate(eintraege)
        ]

    @property
    def tasks(self) -> list[dict[str, Any]]:
        return self._data["tasks"]

    @property
    def period(self) -> str:
        return self._data["period"]

    @property
    def carry_mode(self) -> str:
        return self._data.get("carry_mode", DEFAULT_CARRY_MODE)

    @property
    def archive(self) -> list[dict[str, Any]]:
        return self._data["archive"]

    def person_name(self, person_id: str) -> str:
        return self._person(person_id)["name"]

    def task(self, task_key: str) -> dict[str, Any] | None:
        for task in self._data["tasks"]:
            if task["key"] == task_key:
                return task
        return None

    def entries_of_period(self, period: str) -> list[dict[str, Any]]:
        return [e for e in self._data["entries"] if e["date"].startswith(period)]

    def raw_halves(self, person_id: str, period: str | None = None) -> int:
        """Punkte des Monats ohne Übertrag, in halben Punkten."""
        period = period or self.period
        return sum(
            entry["count"] * entry["half_points"]
            for entry in self.entries_of_period(period)
            if entry["person"] == person_id
        )

    def carry_halves(self, person_id: str) -> int:
        return self._data["carry"].get(person_id, 0)

    def total_halves(self, person_id: str) -> int:
        """Punktestand inklusive Übertrag - das, was zählt."""
        return self.carry_halves(person_id) + self.raw_halves(person_id)

    def task_counts(self, person_id: str) -> dict[str, float]:
        """Wie oft die Person welche Aufgabe im laufenden Monat gemacht hat."""
        counts: dict[str, float] = {}
        for entry in self.entries_of_period(self.period):
            if entry["person"] != person_id:
                continue
            name = entry.get("task_name") or entry["task"]
            counts[name] = counts.get(name, 0) + entry["count"]
        return counts

    def day_matrix(self, period: str | None = None) -> dict[str, dict[str, list[str]]]:
        """Kürzel je Tag und Aufgabe - die Papiervorlage als Daten.

        Ergebnis: {"01": {"kochen": ["K", "K"], ...}, ...}
        """
        period = period or self.period
        initial_by_id = {p["id"]: p["initial"] for p in self.persons}
        matrix: dict[str, dict[str, list[str]]] = {}
        for entry in sorted(self.entries_of_period(period), key=lambda e: e["created"]):
            day = entry["date"][-2:]
            per_task = matrix.setdefault(day, {})
            marks = per_task.setdefault(entry["task"], [])
            marks.extend([initial_by_id.get(entry["person"], "?")] * entry["count"])
        return matrix

    # ------------------------------------------------------------------
    # Schreibzugriffe
    # ------------------------------------------------------------------

    def resolve_person(self, value: str) -> str:
        """Person aus ID, Name oder Kürzel bestimmen."""
        needle = str(value).strip().casefold()
        for person in self.persons:
            if needle in (
                person["id"].casefold(),
                person["name"].casefold(),
                person["initial"].casefold(),
            ):
                return person["id"]
        namen = ", ".join(p["name"] for p in self.persons)
        raise HaushaltsplanError(f"Person {value!r} unbekannt. Möglich: {namen}")

    def resolve_task(self, value: str) -> dict[str, Any]:
        """Aufgabe aus Schlüssel oder Name bestimmen."""
        needle = str(value).strip().casefold()
        for task in self._data["tasks"]:
            if needle in (task["key"].casefold(), task["name"].casefold()):
                return task
        if (by_slug := self.task(slugify_key(str(value)))) is not None:
            return by_slug
        namen = ", ".join(t["name"] for t in self._data["tasks"])
        raise HaushaltsplanError(f"Aufgabe {value!r} unbekannt. Möglich: {namen}")

    async def async_add_entry(
        self,
        person_id: str,
        task_key: str,
        count: int = 1,
        day: date | None = None,
    ) -> dict[str, Any]:
        """Einen Eintrag anlegen."""
        if count < 1:
            raise HaushaltsplanError("Anzahl muss mindestens 1 sein.")
        task = self.task(task_key)
        if task is None:
            raise HaushaltsplanError(f"Aufgabe {task_key!r} gibt es nicht mehr.")

        day = day or dt_util.now().date()
        entry_period = period_of(day)
        if entry_period < self.period:
            raise HaushaltsplanError(
                f"{day.isoformat()} liegt im bereits abgerechneten Monat "
                f"{entry_period}. Nachtragen geht nur ab {self.period}."
            )
        if day > dt_util.now().date():
            raise HaushaltsplanError("Datum liegt in der Zukunft.")

        entry = {
            "id": uuid.uuid4().hex,
            "date": day.isoformat(),
            "person": person_id,
            "task": task["key"],
            # Punktwert wird mitgespeichert. Wird der Wert später in den
            # Einstellungen geändert, bleiben alte Einträge so korrekt.
            "task_name": task["name"],
            "half_points": task["half_points"],
            "count": int(count),
            "created": dt_util.utcnow().isoformat(),
        }
        self._data["entries"].append(entry)
        await self.async_save()
        self._notify()
        return entry

    async def async_undo(self, person_id: str | None = None) -> dict[str, Any] | None:
        """Letzten Eintrag zurücknehmen, optional nur für eine Person."""
        candidates = [
            entry
            for entry in self._data["entries"]
            if person_id is None or entry["person"] == person_id
        ]
        if not candidates:
            raise HaushaltsplanError("Es gibt keinen Eintrag zum Zurücknehmen.")
        last = max(candidates, key=lambda e: e["created"])
        self._data["entries"].remove(last)
        await self.async_save()
        self._notify()
        return last

    async def async_remove_entry(
        self, person_id: str | None, task_key: str, day: date
    ) -> dict[str, Any]:
        """Jüngsten Eintrag zu Tag und Aufgabe löschen - das Radieren im Plan."""
        passend = [
            entry
            for entry in self._data["entries"]
            if entry["task"] == task_key
            and entry["date"] == day.isoformat()
            and (person_id is None or entry["person"] == person_id)
        ]
        if not passend:
            raise HaushaltsplanError("An dieser Stelle steht nichts.")
        letzter = max(passend, key=lambda e: e["created"])
        if letzter["count"] > 1:
            # Mehrfacheintrag: nur einen Strich wegnehmen, nicht alle.
            letzter["count"] -= 1
        else:
            self._data["entries"].remove(letzter)
        await self.async_save()
        self._notify()
        return letzter

    async def async_close_month(self) -> dict[str, Any]:
        """Laufenden Monat abrechnen und in den nächsten wechseln."""
        period = self.period
        carry_in = dict(self._data["carry"])
        ids = self.person_ids
        raw = {pid: self.raw_halves(pid, period) for pid in ids}
        totals = {pid: carry_in.get(pid, 0) + raw[pid] for pid in ids}
        carry_out = compute_carry(totals, self.carry_mode)

        record = {
            "period": period,
            "carry_in": carry_in,
            "raw": raw,
            "totals": totals,
            "carry_out": carry_out,
            "mode": self.carry_mode,
            "closed": dt_util.utcnow().isoformat(),
        }
        self._data["archive"].append(record)
        self._data["carry"] = carry_out
        self._data["period"] = next_period(period)
        await self.async_save()
        self._notify()
        _LOGGER.info(
            "Monat %s abgerechnet: %s -> Übertrag %s", period, totals, carry_out
        )
        return record

    async def async_check_rollover(self) -> int:
        """Fällige Monatsabschlüsse nachholen.

        Läuft beim Start und einmal täglich. Ohne diese Prüfung würde der
        Abschluss ausfallen, wenn Home Assistant über den Monatswechsel
        aus war.
        """
        today = period_of(dt_util.now().date())
        closed = 0
        # Sicherheitsgrenze, damit eine kaputte Uhr keine Endlosschleife baut.
        while self.period < today and closed < 120:
            await self.async_close_month()
            closed += 1
        return closed
