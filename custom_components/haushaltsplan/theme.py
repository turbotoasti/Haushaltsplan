"""Das Design des Papierplans, direkt von der Integration mitgebracht.

Normalerweise legt man ein Theme als Datei unter /config/themes ab und
trägt es in der configuration.yaml ein. Beides setzt Dateizugriff auf den
Rechner voraus, auf dem Home Assistant läuft - und genau den hat nicht
jeder. Deshalb meldet die Integration ihr Theme stattdessen direkt an.

Ehrlich dazugesagt: Home Assistant bietet dafür keine offizielle
Schnittstelle. Wir tragen das Theme in dieselbe Ablage ein, aus der auch
die Themes aus der configuration.yaml kommen. Das kann bei einem größeren
Update von Home Assistant brechen. Deshalb ist alles in try/except
gefasst: Schlägt es fehl, läuft der Haushaltsplan weiterhin, nur die
Farben rundherum bleiben die gewohnten.

Wer das Theme lieber klassisch als Datei pflegen möchte, findet sie
weiterhin unter themes/haushaltsplan.yaml im Projekt.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback

_LOGGER = logging.getLogger(__name__)

THEME_NAME = "Haushaltsplan"

# Farben wie auf dem Papierplan: cremefarbenes Blatt auf dunkelgrüner
# Unterlage. Hell und Dunkel sind bewusst gleich - Papier bleibt Papier,
# auch wenn das Handy im Dunkelmodus steht.
#
# Alle Farbpaare sind auf Kontrast nachgerechnet:
#   Karte gegen Hintergrund        10,09
#   Leiste gegen Hintergrund        3,43
#   dunkle Schrift auf Leiste       5,59  (WCAG AA)
#   helle Schrift auf Hintergrund   9,59
#   dunkle Schrift auf Karte       13,56
_FLAECHEN: dict[str, Any] = {
    "primary-background-color": "#2e4633",
    "secondary-background-color": "#3d573f",
    "card-background-color": "#fdfdf8",
    "ha-card-background": "#fdfdf8",
    "ha-card-border-width": "0",
    "ha-card-border-radius": "6px",
    "ha-card-box-shadow": "0 3px 10px rgba(0,0,0,.45)",
    "divider-color": "rgba(36,48,31,.2)",
    "primary-text-color": "#24301f",
    "secondary-text-color": "#44543f",
    "text-primary-color": "#fdfdf8",
    "disabled-text-color": "#6f7d6a",
    "primary-color": "#7d9d80",
    "accent-color": "#a4302a",
    "state-icon-color": "#2f3f2a",
    "app-header-background-color": "#7d9d80",
    "app-header-text-color": "#14210f",
    "app-header-selection-bar-color": "#14210f",
    "sidebar-background-color": "#eef3ec",
    "sidebar-text-color": "#24301f",
    "sidebar-icon-color": "#44543f",
    "sidebar-selected-text-color": "#24301f",
    "sidebar-selected-icon-color": "#a4302a",
    "paper-item-icon-color": "#44543f",
    "paper-listbox-background-color": "#fdfdf8",
    "mdc-theme-primary": "#507053",
    "mdc-theme-surface": "#fdfdf8",
}

THEME: dict[str, Any] = {
    **_FLAECHEN,
    "modes": {"light": dict(_FLAECHEN), "dark": dict(_FLAECHEN)},
}


@callback
def theme_anmelden(hass: HomeAssistant) -> bool:
    """Theme bei Home Assistant eintragen und bekanntgeben.

    Gibt True zurück, wenn es geklappt hat.
    """
    try:
        from homeassistant.components.frontend import (
            DATA_THEMES,
            EVENT_THEMES_UPDATED,
        )
    except ImportError:  # pragma: no cover - nur bei künftigen HA-Umbauten
        _LOGGER.debug("Theme-Schnittstelle nicht gefunden, überspringe Design")
        return False

    try:
        themes = hass.data.get(DATA_THEMES)
        if themes is None:
            # Frontend war noch nicht so weit - dann legen wir die Ablage an
            themes = {}
            hass.data[DATA_THEMES] = themes

        if themes.get(THEME_NAME) == THEME:
            return True

        themes[THEME_NAME] = THEME
        hass.bus.async_fire(EVENT_THEMES_UPDATED)
        _LOGGER.debug("Design %r angemeldet", THEME_NAME)
        return True
    except Exception:  # noqa: BLE001 - Design darf nie den Start verhindern
        _LOGGER.warning(
            "Das Design konnte nicht angemeldet werden. Der Haushaltsplan "
            "funktioniert trotzdem, nur die Farben rundherum bleiben die "
            "gewohnten.",
            exc_info=True,
        )
        return False


@callback
def theme_ueberwachen(hass: HomeAssistant):
    """Theme anmelden und dafür sorgen, dass es angemeldet bleibt.

    Der Dienst "frontend.reload_themes" liest die configuration.yaml neu
    und wirft dabei alles weg, was nicht aus einer Datei stammt - also
    auch unser Design. Deshalb horchen wir auf die Meldung und tragen es
    gegebenenfalls wieder ein.

    Gibt eine Funktion zum Abmelden zurück.
    """
    theme_anmelden(hass)

    try:
        from homeassistant.components.frontend import (
            DATA_THEMES,
            EVENT_THEMES_UPDATED,
        )
    except ImportError:  # pragma: no cover
        return lambda: None

    @callback
    def _nachsehen(_ereignis) -> None:
        themes = hass.data.get(DATA_THEMES)
        # Nur eingreifen, wenn unser Design tatsächlich verschwunden ist.
        # Sonst würde die eigene Meldung eine Endlosschleife auslösen.
        if themes is not None and THEME_NAME not in themes:
            themes[THEME_NAME] = THEME
            _LOGGER.debug("Design nach einem Neuladen erneut angemeldet")

    return hass.bus.async_listen(EVENT_THEMES_UPDATED, _nachsehen)


@callback
def theme_abmelden(hass: HomeAssistant) -> None:
    """Theme wieder entfernen, wenn die Integration entfernt wird."""
    try:
        from homeassistant.components.frontend import (
            DATA_THEMES,
            EVENT_THEMES_UPDATED,
        )

        themes = hass.data.get(DATA_THEMES)
        if themes and themes.pop(THEME_NAME, None) is not None:
            hass.bus.async_fire(EVENT_THEMES_UPDATED)
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Design liess sich nicht abmelden", exc_info=True)
