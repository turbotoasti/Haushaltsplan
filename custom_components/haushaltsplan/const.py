"""Konstanten und Standardwerte für den Haushaltsplan."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "haushaltsplan"

PLATFORMS: Final = ["sensor", "button"]

# Die Karten liefert die Integration selbst aus. Dadurch muss niemand eine
# Datei nach /config/www kopieren und von Hand als Ressource eintragen.
KARTEN_DATEI: Final = "haushaltsplan-card.js"
KARTEN_URL: Final = f"/{DOMAIN}/{KARTEN_DATEI}"

# Eigene Seite in der Seitenleiste, mit den Karten in drei Reitern
SEITE_DATEI: Final = "haushaltsplan-panel.js"
SEITE_URL: Final = f"/{DOMAIN}/{SEITE_DATEI}"
SEITE_PFAD: Final = DOMAIN  # Adresse in Home Assistant: /haushaltsplan
SEITE_ELEMENT: Final = "haushaltsplan-panel"
SEITE_TITEL: Final = "Haushaltsplan"
SEITE_SYMBOL: Final = "mdi:broom"

STORAGE_KEY: Final = DOMAIN
STORAGE_VERSION: Final = 1

# Konfigurationsschlüssel
CONF_PERSON_1: Final = "person_1"  # alte Einrichtungen, nur noch zum Lesen
CONF_PERSON_2: Final = "person_2"  # dito
CONF_PERSONEN_TEXT: Final = "personen_text"
CONF_PERSONEN_AUTO: Final = "personen_auto"
CONF_CARRY_MODE: Final = "carry_mode"
CONF_TASKS_TEXT: Final = "tasks_text"

# Übertrag-Varianten beim Monatsabschluss
CARRY_LOSER_NEGATIVE: Final = "loser_negative"
CARRY_SPLIT: Final = "split"
CARRY_MODES: Final = [CARRY_LOSER_NEGATIVE, CARRY_SPLIT]
DEFAULT_CARRY_MODE: Final = CARRY_LOSER_NEGATIVE

# Personen-IDs werden fortlaufend vergeben (p1, p2, p3 ...). Namen sind
# änderbar, die ID einer Person nicht - sonst würden alte Einträge beim
# Umbenennen ihre Zuordnung verlieren.
MIN_PERSONEN: Final = 2
MAX_PERSONEN: Final = 6

# Signal, mit dem die Entitäten über Datenänderungen informiert werden
SIGNAL_UPDATE: Final = f"{DOMAIN}_update"

# Intern wird in halben Punkten gerechnet (alles mal zwei, als Ganzzahl).
# Grund: Kaffee, Müll und Oberflächen wischen zählen 0,5 Punkte. Mit
# Kommazahlen würden sich über Monate Rundungsfehler ansammeln.
HALF: Final = 2

# Reihenfolge wie auf dem Papierplan.
DEFAULT_TASKS: Final = [
    {"key": "kochen", "name": "Kochen", "half_points": 8},
    {"key": "spuelmaschine", "name": "Spülmaschine", "half_points": 2},
    {"key": "kaffee", "name": "Kaffee", "half_points": 1},
    {"key": "waschmaschine", "name": "Waschmaschine", "half_points": 4},
    {"key": "muell", "name": "Müll", "half_points": 1},
    {"key": "badezimmer", "name": "Badezimmer", "half_points": 8},
    {"key": "staubsaugen", "name": "Staubsaugen", "half_points": 4},
    {"key": "oberflaechen_wischen", "name": "Oberflächen wischen", "half_points": 1},
    {"key": "fenster_putzen", "name": "Fenster putzen", "half_points": 4},
    {"key": "boden_wischen", "name": "Boden wischen", "half_points": 6},
    {"key": "einkaufen", "name": "Einkaufen", "half_points": 4},
]

# Dienste
SERVICE_EINTRAGEN: Final = "eintragen"
SERVICE_ENTFERNEN: Final = "entfernen"
SERVICE_RUECKGAENGIG: Final = "rueckgaengig"
SERVICE_MONAT_ABSCHLIESSEN: Final = "monat_abschliessen"

ATTR_PERSON: Final = "person"
ATTR_AUFGABE: Final = "aufgabe"
ATTR_ANZAHL: Final = "anzahl"
ATTR_DATUM: Final = "datum"
