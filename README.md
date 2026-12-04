# Haushaltsplan für Home Assistant

Punkte für erledigte Hausarbeit, zwei bis sechs Personen. Am Monatsende wird
abgerechnet, der Vorsprung wandert als Übertrag in den nächsten Monat.
Nachbau eines Papierplans, der bei uns an der Wand hing.

## Installation

Den Ordner `custom_components/haushaltsplan` nach
`/config/custom_components/haushaltsplan` kopieren, Home Assistant neu
starten, dann unter Einstellungen → Geräte & Dienste die Integration
hinzufügen. Danach steht in der Seitenleiste ein Eintrag
**Haushaltsplan** mit den Reitern Heute, Woche und Monat. Ein Dashboard muss
man nicht bauen.

Beim Einrichten wird nach den Namen gefragt und danach die Aufgabenliste
gezeigt, die man anpassen kann.

## Punkte

| Aufgabe | Punkte |
|---|---|
| Kochen | 4 |
| Badezimmer | 4 |
| Boden wischen | 3 |
| Waschmaschine | 2 |
| Staubsaugen | 2 |
| Fenster putzen | 2 |
| Einkaufen | 2 |
| Spülmaschine | 1 |
| Kaffee | 0,5 |
| Oberflächen wischen | 0,5 |
| Müll | 0,5 |

Änderbar unter Einstellungen → Geräte & Dienste → Haushaltsplan →
Konfigurieren. Aufgaben stehen dort als Textfeld, eine Zeile je Aufgabe im
Format `Name = Punkte`.

Die Personen werden aus den Home-Assistant-Benutzern übernommen, das ist die
Vorgabe beim Einrichten. Neue, umbenannte oder entfernte Benutzer erscheinen
von selbst, ohne dass etwas getippt werden muss. Wiedererkannt wird an der
Benutzer-Kennung, ein umbenannter Benutzer behält also seine Punkte. Gezählt
werden aktive Benutzer mit Namen, höchstens die ersten sechs; bei weniger als
zwei Benutzern bleibt die Liste unverändert.

Wer das nicht möchte, schaltet es in den Einstellungen aus und pflegt die
Personen von Hand, eine Zeile je Person. Umbenennen trifft dann die Person an
derselben Stelle der Liste, ihre Punkte bleiben. Ein neuer Name am Ende startet
bei null. Wer entfernt wird, dessen Einträge bleiben gespeichert, zählen aber
nicht mehr mit.

Einen Eintrag nimmt man weg, indem man das Feld (oder in "Heute" das farbige
Kürzel) antippt und bei der Person "einen entfernen" wählt. Wer das eigene
Kürzel antippt, entfernt das eigene, nicht den jüngsten Eintrag im Feld.

Schon eingetragene Punkte ändern sich nie rückwirkend. Jeder Eintrag merkt
sich seinen Punktwert selbst.

## Abrechnung

Am Monatsersten wird nachts abgerechnet. War Home Assistant aus, holt er es
beim nächsten Start nach.

Beispiel, Mia 60 Punkte und Tim 40:

- Standard: Mia startet bei 0, Tim bei −20 und muss die aufholen.
- Alternative: Nullpunkt beim Durchschnitt, also Mia +10 und Tim −10.

Beides hält die Abstände exakt und verschiebt nur den Nullpunkt. Mit mehr
Personen gilt dasselbe. Umstellbar in den Einstellungen.

Die vollen Punktestände wandern nicht mit. Jeder Monat fängt neu an, übrig
bleibt nur der Abstand.


## Dienste

- `haushaltsplan.eintragen` — Person, Aufgabe, optional Anzahl und Datum
- `haushaltsplan.entfernen` — einen Eintrag an einem Tag löschen
- `haushaltsplan.rueckgaengig` — letzten Eintrag löschen
- `haushaltsplan.monat_abschliessen` — sofort abrechnen

## Entitäten

Ein Gerät "Haushaltsplan" mit Punkte-Sensoren je Person, einem Differenz-
Sensor, einem Monats-Sensor und je Person und Aufgabe einem Knopf. Die
genauen Namen hängen von den eingetragenen Personen ab, nachsehen unter
Entwicklerwerkzeuge → Zustände.

## Tests

```bash
python tests/test_logik.py
```

102 Prüfungen der Rechenlogik, ohne laufendes Home Assistant. Geprüft werden
halbe Punkte, Übertrag in beiden Varianten, nachgeholte Monatswechsel,
Personen hinzufügen und entfernen, und dass Umbenennen oder geänderte
Punktwerte alte Einträge nicht verfälschen.

## Grenzen

- Zwei bis sechs Personen.
- Eine Instanz je Home Assistant.
- Der Plan merkt sich nicht, wer das Handy hält. Eingetragen wird der Name,
  auf den getippt wurde.
