"""Einrichtung und Einstellungen über die Home-Assistant-Oberfläche."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CARRY_MODES,
    CONF_CARRY_MODE,
    CONF_PERSON_1,
    CONF_PERSON_2,
    CONF_PERSONEN_AUTO,
    CONF_PERSONEN_TEXT,
    CONF_TASKS_TEXT,
    DEFAULT_CARRY_MODE,
    DEFAULT_TASKS,
    DOMAIN,
    MAX_PERSONEN,
    MIN_PERSONEN,
)
from .benutzer import benutzer_liste
from .store import (
    HaushaltsplanError,
    parse_personen_text,
    parse_tasks_text,
    personen_to_text,
    tasks_to_text,
)

MEHRZEILIG = selector.TextSelector(selector.TextSelectorConfig(multiline=True))

CARRY_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=CARRY_MODES,
        translation_key="carry_mode",
        mode=selector.SelectSelectorMode.LIST,
    )
)


def personen_aus_entry(entry: ConfigEntry) -> list[str]:
    """Namen aus dem Config-Entry lesen, auch aus alten Einrichtungen.

    Früher gab es zwei feste Felder person_1 und person_2. Wer die
    Integration damals eingerichtet hat, soll nach dem Update nicht neu
    anfangen müssen.
    """
    text = entry.options.get(CONF_PERSONEN_TEXT)
    if text:
        try:
            return parse_personen_text(text)
        except HaushaltsplanError:
            pass
    alt = [
        entry.options.get(CONF_PERSON_1) or entry.data.get(CONF_PERSON_1),
        entry.options.get(CONF_PERSON_2) or entry.data.get(CONF_PERSON_2),
    ]
    namen = [n for n in alt if n]
    return namen or ["Person 1", "Person 2"]


class HaushaltsplanConfigFlow(ConfigFlow, domain=DOMAIN):
    """Erste Einrichtung: wer macht mit?"""

    VERSION = 1

    def __init__(self) -> None:
        self._namen: list[str] = []
        self._automatisch = False

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 1: Personen aus den Home-Assistant-Benutzern übernehmen?

        Jede Person im Haushalt hat ohnehin einen Zugang. Deshalb ist das
        die Vorgabe, wenn es mindestens zwei Benutzer gibt - tippen muss
        dann niemand mehr.
        """
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        benutzer = (await benutzer_liste(self.hass))[:MAX_PERSONEN]
        kann = len(benutzer) >= MIN_PERSONEN
        errors: dict[str, str] = {}

        if user_input is not None:
            if user_input.get(CONF_PERSONEN_AUTO):
                if kann:
                    self._automatisch = True
                    self._namen = [name for _, name in benutzer]
                    return await self.async_step_aufgaben()
                errors[CONF_PERSONEN_AUTO] = "zu_wenige_benutzer"
            else:
                return await self.async_step_personen()

        schema = vol.Schema(
            {vol.Required(CONF_PERSONEN_AUTO, default=kann): bool}
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "benutzer": ", ".join(name for _, name in benutzer) or "-",
                "anzahl": str(len(benutzer)),
            },
        )

    async def async_step_personen(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 1b: Namen von Hand eintragen."""
        errors: dict[str, str] = {}
        beschreibung = {"fehler": ""}

        if user_input is not None:
            text = str(user_input.get(CONF_PERSONEN_TEXT, "")).strip()
            try:
                self._namen = parse_personen_text(text)
            except HaushaltsplanError as err:
                errors[CONF_PERSONEN_TEXT] = "personen_fehler"
                beschreibung["fehler"] = str(err)
            else:
                self._automatisch = False
                return await self.async_step_aufgaben()

        vorgabe = (
            user_input.get(CONF_PERSONEN_TEXT) if user_input else "Person 1" + chr(10) + "Person 2"
        )
        schema = vol.Schema(
            {vol.Required(CONF_PERSONEN_TEXT, default=vorgabe): MEHRZEILIG}
        )
        return self.async_show_form(
            step_id="personen",
            data_schema=schema,
            errors=errors,
            description_placeholders=beschreibung,
        )

    async def async_step_aufgaben(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 2: Passen diese Aufgaben und Punkte?

        Die Liste vom Papierplan steht schon drin und kann hier direkt
        geändert werden, statt sie hinterher suchen zu müssen.
        """
        errors: dict[str, str] = {}
        beschreibung = {"fehler": ""}

        if user_input is not None:
            text = str(user_input.get(CONF_TASKS_TEXT, "")).strip()
            try:
                aufgaben = parse_tasks_text(text)
            except HaushaltsplanError as err:
                errors[CONF_TASKS_TEXT] = "aufgaben_fehler"
                beschreibung["fehler"] = str(err)
            else:
                return self.async_create_entry(
                    title="Haushaltsplan",
                    data={},
                    options={
                        CONF_PERSONEN_TEXT: personen_to_text(self._namen),
                        CONF_PERSONEN_AUTO: self._automatisch,
                        CONF_CARRY_MODE: DEFAULT_CARRY_MODE,
                        CONF_TASKS_TEXT: tasks_to_text(aufgaben),
                    },
                )

        vorgabe = (
            user_input.get(CONF_TASKS_TEXT)
            if user_input
            else tasks_to_text(DEFAULT_TASKS)
        )
        schema = vol.Schema({vol.Required(CONF_TASKS_TEXT, default=vorgabe): MEHRZEILIG})
        return self.async_show_form(
            step_id="aufgaben",
            data_schema=schema,
            errors=errors,
            description_placeholders=beschreibung,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return HaushaltsplanOptionsFlow()


class HaushaltsplanOptionsFlow(OptionsFlow):
    """Personen, Aufgaben und Übertrag-Variante ändern."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}
        beschreibung = {"fehler": ""}

        if user_input is not None:
            automatisch = bool(user_input.get(CONF_PERSONEN_AUTO, False))
            personen_text = str(user_input.get(CONF_PERSONEN_TEXT, "")).strip()
            aufgaben_text = str(user_input.get(CONF_TASKS_TEXT, "")).strip()
            namen = personen_aus_entry(entry)
            if automatisch:
                # Die Namensliste wird dann nicht gebraucht. Sie bleibt, wie sie
                # war, falls man den Schalter später wieder ausmacht.
                if len(await benutzer_liste(self.hass)) < MIN_PERSONEN:
                    errors[CONF_PERSONEN_AUTO] = "zu_wenige_benutzer"
            else:
                try:
                    namen = parse_personen_text(personen_text)
                except HaushaltsplanError as err:
                    errors[CONF_PERSONEN_TEXT] = "personen_fehler"
                    beschreibung["fehler"] = str(err)
            try:
                parse_tasks_text(aufgaben_text)
            except HaushaltsplanError as err:
                errors[CONF_TASKS_TEXT] = "aufgaben_fehler"
                beschreibung["fehler"] = str(err)

            if not errors:
                return self.async_create_entry(
                    data={
                        CONF_PERSONEN_AUTO: automatisch,
                        CONF_PERSONEN_TEXT: personen_to_text(namen),
                        CONF_CARRY_MODE: user_input[CONF_CARRY_MODE],
                        CONF_TASKS_TEXT: aufgaben_text,
                    }
                )
            aktuell = user_input
        else:
            data = self.hass.data.get(DOMAIN, {}).get(entry.entry_id)
            tasks = data.tasks if data is not None else DEFAULT_TASKS
            aktuell = {
                CONF_PERSONEN_AUTO: entry.options.get(CONF_PERSONEN_AUTO, False),
                CONF_PERSONEN_TEXT: personen_to_text(personen_aus_entry(entry)),
                CONF_CARRY_MODE: entry.options.get(
                    CONF_CARRY_MODE, DEFAULT_CARRY_MODE
                ),
                CONF_TASKS_TEXT: entry.options.get(
                    CONF_TASKS_TEXT, tasks_to_text(tasks)
                ),
            }

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_PERSONEN_AUTO, default=bool(aktuell.get(CONF_PERSONEN_AUTO))
                ): bool,
                vol.Optional(
                    CONF_PERSONEN_TEXT, default=aktuell.get(CONF_PERSONEN_TEXT, "")
                ): MEHRZEILIG,
                vol.Required(
                    CONF_TASKS_TEXT, default=aktuell.get(CONF_TASKS_TEXT, "")
                ): MEHRZEILIG,
                vol.Required(
                    CONF_CARRY_MODE,
                    default=aktuell.get(CONF_CARRY_MODE, DEFAULT_CARRY_MODE),
                ): CARRY_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
            description_placeholders=beschreibung,
        )
