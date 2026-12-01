"""Sensoren: Punktestand je Person, Differenz und Monatsübersicht."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, HALF, SIGNAL_UPDATE
from .store import HaushaltsplanData, format_points


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    data: HaushaltsplanData = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        PunkteSensor(data, entry, person["id"]) for person in data.persons
    ]
    entities.append(DifferenzSensor(data, entry))
    entities.append(MonatSensor(data, entry))
    async_add_entities(entities)


class HaushaltsplanEntity(SensorEntity):
    """Gemeinsame Basis: kein Polling, Update per Signal."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, data: HaushaltsplanData, entry: ConfigEntry) -> None:
        self._data = data
        self._entry = entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Haushaltsplan",
            manufacturer="Haushaltsplan",
            entry_type=None,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{SIGNAL_UPDATE}_{self._entry.entry_id}",
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()


class PunkteSensor(HaushaltsplanEntity):
    """Punktestand einer Person im laufenden Monat, inklusive Übertrag."""

    _attr_native_unit_of_measurement = "Punkte"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:broom"

    def __init__(
        self, data: HaushaltsplanData, entry: ConfigEntry, person_id: str
    ) -> None:
        super().__init__(data, entry)
        self._person_id = person_id
        self._attr_unique_id = f"{entry.entry_id}_punkte_{person_id}"

    @property
    def _person(self) -> dict[str, Any]:
        for person in self._data.persons:
            if person["id"] == self._person_id:
                return person
        return {"id": self._person_id, "name": self._person_id, "initial": "?"}

    @property
    def name(self) -> str:
        return f"Punkte {self._person['name']}"

    @property
    def native_value(self) -> float:
        return self._data.total_halves(self._person_id) / HALF

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "person": self._person["name"],
            "kuerzel": self._person["initial"],
            "monat": self._data.period,
            "punkte_ohne_uebertrag": self._data.raw_halves(self._person_id) / HALF,
            "uebertrag": self._data.carry_halves(self._person_id) / HALF,
            "aufgaben": self._data.task_counts(self._person_id),
        }


class DifferenzSensor(HaushaltsplanEntity):
    """Abstand zwischen der besten und der schlechtesten Person."""

    _attr_native_unit_of_measurement = "Punkte"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:scale-balance"
    _attr_name = "Differenz"

    def __init__(self, data: HaushaltsplanData, entry: ConfigEntry) -> None:
        super().__init__(data, entry)
        self._attr_unique_id = f"{entry.entry_id}_differenz"

    def _staende(self) -> list[tuple[dict[str, Any], int]]:
        return [(p, self._data.total_halves(p["id"])) for p in self._data.persons]

    @property
    def native_value(self) -> float:
        staende = self._staende()
        if len(staende) < 2:
            return 0.0
        werte = [w for _, w in staende]
        return (max(werte) - min(werte)) / HALF

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        staende = self._staende()
        if not staende:
            return {"gleichstand": True, "fuehrend": None, "zurueck": None}

        sortiert = sorted(staende, key=lambda s: s[1], reverse=True)
        bestwert = sortiert[0][1]
        schlechtester = sortiert[-1][1]
        return {
            "gleichstand": bestwert == schlechtester,
            "fuehrend": sortiert[0][0]["name"] if bestwert != schlechtester else None,
            "zurueck": sortiert[-1][0]["name"] if bestwert != schlechtester else None,
            "vorsprung": (bestwert - schlechtester) / HALF,
            # Rangliste, damit es auch mit mehr als zwei Personen taugt
            "rangliste": [
                {"person": p["name"], "punkte": wert / HALF, "rueckstand": (bestwert - wert) / HALF}
                for p, wert in sortiert
            ],
        }


class MonatSensor(HaushaltsplanEntity):
    """Der laufende Monat als Ganzes - Basis für eine spätere Plan-Ansicht."""

    _attr_icon = "mdi:calendar-check"
    _attr_name = "Monat"

    def __init__(self, data: HaushaltsplanData, entry: ConfigEntry) -> None:
        super().__init__(data, entry)
        self._attr_unique_id = f"{entry.entry_id}_monat"

    @property
    def native_value(self) -> str:
        return self._data.period

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        letzter = self._data.archive[-1] if self._data.archive else None
        return {
            "personen": self._data.persons,
            "aufgaben": [
                {
                    "key": task["key"],
                    "name": task["name"],
                    "punkte": format_points(task["half_points"]),
                }
                for task in self._data.tasks
            ],
            "eintraege_pro_tag": self._data.day_matrix(),
            "uebertrag_modus": self._data.carry_mode,
            "letzter_abschluss": letzter["period"] if letzter else None,
        }
