"""Die Personen aus den Home-Assistant-Benutzern ableiten.

Jede Person im Haushalt hat ohnehin einen Home-Assistant-Zugang. Statt die
Namen ein zweites Mal einzutippen, werden sie von dort übernommen.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant

# Ereignisse, die Home Assistant bei Änderungen an Benutzern auslöst
EREIGNISSE = ("user_added", "user_updated", "user_removed")


async def benutzer_liste(hass: HomeAssistant) -> list[tuple[str, str]]:
    """Alle echten, aktiven Benutzer als Paare (Kennung, Name).

    Nicht dabei: Systembenutzer (z. B. der Supervisor), deaktivierte
    Zugänge und Benutzer ohne Namen. Die Reihenfolge ist die, in der Home
    Assistant die Benutzer führt, also die der Anlage - sie ändert sich
    nicht von selbst, damit die Farben der Personen stabil bleiben.
    """
    benutzer = await hass.auth.async_get_users()
    return [
        (b.id, b.name.strip())
        for b in benutzer
        if b.is_active and not b.system_generated and b.name and b.name.strip()
    ]
