#!/bin/bash
# Installiert den Haushaltsplan in ein Home Assistant, das als
# Docker-Container laeuft.
#
# Kopiert wird nur die Integration. Karten und Design bringt sie selbst
# mit - es muss also weder eine Theme-Datei abgelegt noch die
# configuration.yaml angefasst werden. Wird vom Windows-PC aus aufgerufen und
# laeuft auf dem Raspberry Pi.
#
# Macht nichts heimlich: jeder Schritt wird angesagt, vorhandene
# Dateien werden vorher gesichert.

set -u

ROT=$'\033[31m'; GRUEN=$'\033[32m'; GELB=$'\033[33m'; AUS=$'\033[0m'
meldung() { echo "${GRUEN}==>${AUS} $*"; }
warnung() { echo "${GELB}Achtung:${AUS} $*"; }
fehler()  { echo "${ROT}Fehler:${AUS} $*" >&2; exit 1; }

PAKET="$HOME/haushaltsplan-paket.tgz"
[ -f "$PAKET" ] || fehler "Paket nicht gefunden: $PAKET"

# ---------------------------------------------------------------- Container
meldung "Suche den Home-Assistant-Container..."
command -v docker >/dev/null 2>&1 || fehler "Docker ist auf diesem Gerät nicht aufrufbar."

CONTAINER=$(docker ps --format '{{.Names}}\t{{.Image}}' \
  | grep -i 'home-assistant\|homeassistant\|/ha:' | head -1 | cut -f1)

if [ -z "$CONTAINER" ]; then
  echo "Laufende Container:"
  docker ps --format '  {{.Names}}  ({{.Image}})'
  fehler "Kein Home-Assistant-Container erkannt. Bitte den Namen oben heraussuchen und das Skript mit dem Namen als Argument erneut aufrufen."
fi
[ $# -ge 1 ] && CONTAINER="$1"
meldung "Container: $CONTAINER"

# ---------------------------------------------------------------- Config-Ordner
CONFIG=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/config"}}{{.Source}}{{end}}{{end}}' "$CONTAINER")
[ -n "$CONFIG" ] || fehler "Konnte den Konfigurationsordner nicht ermitteln (kein Mount auf /config)."
[ -d "$CONFIG" ] || fehler "Ordner existiert nicht: $CONFIG"
meldung "Konfigurationsordner: $CONFIG"

[ -f "$CONFIG/configuration.yaml" ] || warnung "Keine configuration.yaml in $CONFIG gefunden."

# Schreibrechte pruefen, sudo nur wenn noetig
SUDO=""
if [ ! -w "$CONFIG" ]; then
  SUDO="sudo"
  meldung "Ordner gehört einem anderen Benutzer - benutze sudo."
fi

# ---------------------------------------------------------------- Auspacken
ARBEIT=$(mktemp -d)
trap 'rm -rf "$ARBEIT"' EXIT
tar -xzf "$PAKET" -C "$ARBEIT" || fehler "Paket liess sich nicht entpacken."

# ---------------------------------------------------------------- Sichern
STEMPEL=$(date +%Y%m%d-%H%M%S)
if [ -d "$CONFIG/custom_components/haushaltsplan" ]; then
  meldung "Vorherige Fassung sichern..."
  $SUDO mv "$CONFIG/custom_components/haushaltsplan" \
           "$CONFIG/custom_components/haushaltsplan.alt-$STEMPEL" \
    || fehler "Sicherung der alten Fassung fehlgeschlagen."
fi

# ---------------------------------------------------------------- Kopieren
meldung "Integration kopieren..."
$SUDO mkdir -p "$CONFIG/custom_components" || fehler "Ordner liess sich nicht anlegen."
$SUDO cp -r "$ARBEIT/custom_components/haushaltsplan" "$CONFIG/custom_components/" \
  || fehler "Kopieren der Integration fehlgeschlagen."

# ---------------------------------------------------------------- Kontrolle
echo
meldung "Kontrolle:"
for f in custom_components/haushaltsplan/manifest.json \
         custom_components/haushaltsplan/__init__.py \
         custom_components/haushaltsplan/theme.py \
         custom_components/haushaltsplan/frontend/haushaltsplan-card.js; do
  if [ -f "$CONFIG/$f" ]; then echo "   vorhanden: $f"; else echo "   ${ROT}FEHLT${AUS}: $f"; fi
done

# ---------------------------------------------------------------- Neustart
echo
meldung "Home Assistant neu starten..."
docker restart "$CONTAINER" >/dev/null || fehler "Neustart fehlgeschlagen - bitte von Hand neu starten."

meldung "Fertig. Home Assistant startet gerade neu (dauert ein bis zwei Minuten)."
echo
echo "Weiter geht es im Browser:"
echo "  Einstellungen → Geräte & Dienste → Integration hinzufügen → Haushaltsplan"
