"""Haushaltsplan: Punkte für erledigte Hausarbeit, Abrechnung pro Monat."""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import voluptuous as vol
from homeassistant.components.frontend import add_extra_js_url, async_remove_panel
from homeassistant.components.panel_custom import async_register_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_change
from homeassistant.loader import async_get_integration

from .benutzer import EREIGNISSE, benutzer_liste
from .config_flow import personen_aus_entry
from .const import (
    ATTR_ANZAHL,
    ATTR_AUFGABE,
    ATTR_DATUM,
    ATTR_PERSON,
    CONF_CARRY_MODE,
    CONF_PERSONEN_AUTO,
    CONF_TASKS_TEXT,
    DEFAULT_CARRY_MODE,
    DOMAIN,
    KARTEN_DATEI,
    KARTEN_URL,
    MIN_PERSONEN,
    SEITE_DATEI,
    SEITE_ELEMENT,
    SEITE_PFAD,
    SEITE_SYMBOL,
    SEITE_TITEL,
    SEITE_URL,
    PLATFORMS,
    SERVICE_EINTRAGEN,
    SERVICE_ENTFERNEN,
    SERVICE_MONAT_ABSCHLIESSEN,
    SERVICE_RUECKGAENGIG,
)
from .store import HaushaltsplanData, HaushaltsplanError, parse_tasks_text
from .theme import theme_abmelden, theme_ueberwachen

_LOGGER = logging.getLogger(__name__)

# Schlüssel für den Merker "Karten sind angemeldet"
MERKER_KARTEN = f"{DOMAIN}_karten_bereit"

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_EINTRAGEN_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_PERSON): cv.string,
        vol.Required(ATTR_AUFGABE): cv.string,
        vol.Optional(ATTR_ANZAHL, default=1): vol.All(int, vol.Range(min=1, max=99)),
        vol.Optional(ATTR_DATUM): cv.date,
    }
)

SERVICE_ENTFERNEN_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_PERSON): cv.string,
        vol.Required(ATTR_AUFGABE): cv.string,
        vol.Required(ATTR_DATUM): cv.date,
    }
)

SERVICE_RUECKGAENGIG_SCHEMA = vol.Schema({vol.Optional(ATTR_PERSON): cv.string})

SERVICE_MONAT_SCHEMA = vol.Schema({})


def options_of(entry: ConfigEntry) -> tuple[list[str], str, list[dict] | None]:
    """Namen, Übertrag-Modus und Aufgabenliste aus dem Config-Entry lesen."""
    names = personen_aus_entry(entry)
    carry_mode = entry.options.get(CONF_CARRY_MODE, DEFAULT_CARRY_MODE)
    tasks = None
    if tasks_text := entry.options.get(CONF_TASKS_TEXT):
        try:
            tasks = parse_tasks_text(tasks_text)
        except HaushaltsplanError as err:
            # Sollte der Options-Flow schon abgefangen haben. Falls doch etwas
            # durchrutscht, lieber die alte Liste behalten als gar nicht starten.
            _LOGGER.error("Aufgabenliste unbrauchbar, behalte die bisherige: %s", err)
    return names, carry_mode, tasks


async def _karten_bereitstellen(hass: HomeAssistant) -> None:
    """Die Lovelace-Karten mit ausliefern und beim Frontend anmelden.

    Dadurch entfällt für die Nutzerin zweierlei: die Datei nach
    /config/www zu kopieren und sie unter Einstellungen -> Dashboards ->
    Ressourcen von Hand einzutragen. Die Versionsnummer aus der
    manifest.json hängt an der URL, damit der Browser nach einem Update
    nicht die alte Fassung aus dem Zwischenspeicher nimmt.
    """
    # Bewusst ein eigener Schlüssel, nicht hass.data[DOMAIN]: Dort liegen
    # die Instanzen, und beim Abbauen wird geprüft, ob dieser Speicher
    # leer ist. Ein Merker darin würde das verhindern.
    if hass.data.get(MERKER_KARTEN):
        return

    datei = Path(__file__).parent / "frontend" / KARTEN_DATEI
    if not datei.is_file():
        _LOGGER.error("Kartendatei fehlt: %s", datei)
        return

    await hass.http.async_register_static_paths(
        [StaticPathConfig(KARTEN_URL, str(datei), cache_headers=False)]
    )

    integration = await async_get_integration(hass, DOMAIN)
    add_extra_js_url(hass, f"{KARTEN_URL}?v={integration.version}")

    seite = Path(__file__).parent / "frontend" / SEITE_DATEI
    if seite.is_file():
        await hass.http.async_register_static_paths(
            [StaticPathConfig(SEITE_URL, str(seite), cache_headers=False)]
        )
        try:
            # Eigener Eintrag in der Seitenleiste, damit nach der Installation
            # sofort etwas da ist und niemand ein Dashboard bauen muss.
            await async_register_panel(
                hass,
                frontend_url_path=SEITE_PFAD,
                webcomponent_name=SEITE_ELEMENT,
                sidebar_title=SEITE_TITEL,
                sidebar_icon=SEITE_SYMBOL,
                module_url=f"{SEITE_URL}?v={integration.version}",
                require_admin=False,
            )
        except ValueError:
            # Seite war schon angemeldet (z. B. nach Neuladen der Integration)
            _LOGGER.debug("Seitenleisten-Eintrag existiert bereits")
    else:
        _LOGGER.error("Seitendatei fehlt: %s", seite)

    hass.data[MERKER_KARTEN] = True
    _LOGGER.debug("Karten angemeldet unter %s", KARTEN_URL)


async def _benutzer_abgleichen(hass: HomeAssistant, data: HaushaltsplanData) -> bool:
    """Personenliste mit den Home-Assistant-Benutzern abgleichen.

    Gibt True zurück, wenn sich die Liste geändert hat.
    """
    benutzer = await benutzer_liste(hass)
    if len(benutzer) < MIN_PERSONEN:
        _LOGGER.warning(
            "Nur %s Home-Assistant-Benutzer gefunden, mindestens %s nötig. Die "
            "Personenliste bleibt unverändert.",
            len(benutzer),
            MIN_PERSONEN,
        )
        return False
    return data.personen_aus_benutzern(benutzer)


def _benutzer_beobachten(
    hass: HomeAssistant, entry: ConfigEntry, data: HaushaltsplanData
):
    """Auf neue, umbenannte oder entfernte Benutzer reagieren.

    Ändert sich dadurch die Personenliste, wird die Integration neu geladen,
    denn Sensoren und Knöpfe gibt es je Person.
    """

    async def _geaendert() -> None:
        try:
            if await _benutzer_abgleichen(hass, data):
                await data.async_save()
                hass.config_entries.async_schedule_reload(entry.entry_id)
        except Exception:  # noqa: BLE001 - darf nie stören
            _LOGGER.exception("Abgleich mit den Benutzern fehlgeschlagen")

    # @callback ist Pflicht: Ohne läuft die Funktion in einem Hintergrund-Thread,
    # und von dort darf kein Task angelegt werden.
    @callback
    def _ereignis(_event) -> None:
        hass.async_create_task(_geaendert())

    abmelden = [hass.bus.async_listen(name, _ereignis) for name in EREIGNISSE]

    def _alle_abmelden() -> None:
        for ab in abmelden:
            ab()

    return _alle_abmelden


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Eine Haushaltsplan-Instanz einrichten."""
    await _karten_bereitstellen(hass)

    # Das Design bringt die Integration selbst mit, damit niemand eine
    # Theme-Datei kopieren und die configuration.yaml anfassen muss.
    entry.async_on_unload(theme_ueberwachen(hass))

    names, carry_mode, tasks = options_of(entry)

    data = HaushaltsplanData(hass, entry.entry_id)
    automatisch = bool(entry.options.get(CONF_PERSONEN_AUTO, False))
    await data.async_load(names, carry_mode, tasks, personen_automatisch=automatisch)
    if automatisch:
        # Beim Start abgleichen, ohne neu zu laden: Die Entitäten werden erst
        # danach angelegt und sehen die fertige Liste.
        if await _benutzer_abgleichen(hass, data):
            await data.async_save()
        entry.async_on_unload(_benutzer_beobachten(hass, entry, data))
    await data.async_check_rollover()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = data

    async def _daily_check(now) -> None:
        """Kurz nach Mitternacht prüfen, ob ein Monat fällig ist."""
        try:
            await data.async_check_rollover()
        except Exception:  # noqa: BLE001 - Timer darf nie sterben
            _LOGGER.exception("Monatsprüfung fehlgeschlagen")

    entry.async_on_unload(
        async_track_time_change(hass, _daily_check, hour=0, minute=0, second=30)
    )
    entry.async_on_unload(entry.add_update_listener(_update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _register_services(hass)
    return True


async def _update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Nach Änderungen in den Einstellungen neu laden.

    Nötig, weil sich mit der Aufgabenliste auch die Zahl der Buttons ändert.
    """
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Instanz abbauen."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if not hass.data[DOMAIN]:
            for service in (
                SERVICE_EINTRAGEN,
                SERVICE_ENTFERNEN,
                SERVICE_RUECKGAENGIG,
                SERVICE_MONAT_ABSCHLIESSEN,
            ):
                hass.services.async_remove(DOMAIN, service)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Gespeicherte Punkte löschen, wenn die Integration entfernt wird."""
    theme_abmelden(hass)
    # Nur beim endgültigen Entfernen, nicht bei einem Neuladen: Der Eintrag
    # in der Seitenleiste soll nach dem Löschen der Integration verschwinden.
    try:
        async_remove_panel(hass, SEITE_PFAD, warn_if_unknown=False)
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Seitenleisten-Eintrag liess sich nicht entfernen", exc_info=True)
    data = HaushaltsplanData(hass, entry.entry_id)
    await data.async_remove()


def _get_data(hass: HomeAssistant) -> HaushaltsplanData:
    """Die eine Instanz holen."""
    instances = list(hass.data.get(DOMAIN, {}).values())
    if not instances:
        raise HomeAssistantError("Haushaltsplan ist nicht eingerichtet.")
    if len(instances) > 1:
        raise HomeAssistantError(
            "Es gibt mehrere Haushaltsplan-Instanzen. Die Dienste unterstützen "
            "bisher nur eine."
        )
    return instances[0]


def _register_services(hass: HomeAssistant) -> None:
    """Dienste anmelden (einmal pro Home Assistant, nicht pro Instanz)."""
    if hass.services.has_service(DOMAIN, SERVICE_EINTRAGEN):
        return

    async def handle_eintragen(call: ServiceCall) -> None:
        data = _get_data(hass)
        try:
            person_id = data.resolve_person(call.data[ATTR_PERSON])
            task = data.resolve_task(call.data[ATTR_AUFGABE])
            tag: date | None = call.data.get(ATTR_DATUM)
            await data.async_add_entry(
                person_id, task["key"], call.data.get(ATTR_ANZAHL, 1), tag
            )
        except HaushaltsplanError as err:
            raise HomeAssistantError(str(err)) from err

    async def handle_entfernen(call: ServiceCall) -> None:
        data = _get_data(hass)
        try:
            person_id = None
            if (person := call.data.get(ATTR_PERSON)) is not None:
                person_id = data.resolve_person(person)
            task = data.resolve_task(call.data[ATTR_AUFGABE])
            await data.async_remove_entry(person_id, task["key"], call.data[ATTR_DATUM])
        except HaushaltsplanError as err:
            raise HomeAssistantError(str(err)) from err

    async def handle_rueckgaengig(call: ServiceCall) -> None:
        data = _get_data(hass)
        try:
            person_id = None
            if (person := call.data.get(ATTR_PERSON)) is not None:
                person_id = data.resolve_person(person)
            await data.async_undo(person_id)
        except HaushaltsplanError as err:
            raise HomeAssistantError(str(err)) from err

    async def handle_monat_abschliessen(call: ServiceCall) -> None:
        data = _get_data(hass)
        try:
            await data.async_close_month()
        except HaushaltsplanError as err:
            raise HomeAssistantError(str(err)) from err

    hass.services.async_register(
        DOMAIN, SERVICE_EINTRAGEN, handle_eintragen, SERVICE_EINTRAGEN_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_ENTFERNEN, handle_entfernen, SERVICE_ENTFERNEN_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_RUECKGAENGIG, handle_rueckgaengig, SERVICE_RUECKGAENGIG_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_MONAT_ABSCHLIESSEN,
        handle_monat_abschliessen,
        SERVICE_MONAT_SCHEMA,
    )
