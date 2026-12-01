"""Knöpfe: ein Tipp = ein Eintrag. Je Person und Aufgabe einer."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .store import HaushaltsplanData, HaushaltsplanError


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    data: HaushaltsplanData = hass.data[DOMAIN][entry.entry_id]
    entities: list[ButtonEntity] = []
    for person in data.persons:
        for task in data.tasks:
            entities.append(EintragButton(data, entry, person["id"], task["key"]))
        entities.append(RueckgaengigButton(data, entry, person["id"]))
    async_add_entities(entities)


class BasisButton(ButtonEntity):
    """Gemeinsames Gerät und Namensauflösung."""

    _attr_has_entity_name = True

    def __init__(
        self, data: HaushaltsplanData, entry: ConfigEntry, person_id: str
    ) -> None:
        self._data = data
        self._entry = entry
        self._person_id = person_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Haushaltsplan",
            manufacturer="Haushaltsplan",
        )

    @property
    def _person_name(self) -> str:
        for person in self._data.persons:
            if person["id"] == self._person_id:
                return person["name"]
        return self._person_id


class EintragButton(BasisButton):
    """Aufgabe für eine Person eintragen."""

    _attr_icon = "mdi:plus-circle-outline"

    def __init__(
        self,
        data: HaushaltsplanData,
        entry: ConfigEntry,
        person_id: str,
        task_key: str,
    ) -> None:
        super().__init__(data, entry, person_id)
        self._task_key = task_key
        self._attr_unique_id = f"{entry.entry_id}_btn_{person_id}_{task_key}"

    @property
    def _task_name(self) -> str:
        task = self._data.task(self._task_key)
        return task["name"] if task else self._task_key

    @property
    def name(self) -> str:
        return f"{self._task_name} {self._person_name}"

    async def async_press(self) -> None:
        try:
            await self._data.async_add_entry(self._person_id, self._task_key)
        except HaushaltsplanError as err:
            raise HomeAssistantError(str(err)) from err


class RueckgaengigButton(BasisButton):
    """Letzten Eintrag dieser Person löschen - für Vertipper."""

    _attr_icon = "mdi:undo-variant"

    def __init__(
        self, data: HaushaltsplanData, entry: ConfigEntry, person_id: str
    ) -> None:
        super().__init__(data, entry, person_id)
        self._attr_unique_id = f"{entry.entry_id}_btn_undo_{person_id}"

    @property
    def name(self) -> str:
        return f"Rückgängig {self._person_name}"

    async def async_press(self) -> None:
        try:
            await self._data.async_undo(self._person_id)
        except HaushaltsplanError as err:
            raise HomeAssistantError(str(err)) from err
