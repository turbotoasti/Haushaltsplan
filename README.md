# Haushaltsplan für Home Assistant

Punkte für erledigte Hausarbeit, zwei bis sechs Personen. Am Monatsende wird
abgerechnet, der Vorsprung wandert als Übertrag in den nächsten Monat.
Nachbau eines Papierplans, der bei uns an der Wand hing.

## Installation

Den Ordner `custom_components/haushaltsplan` nach
`/config/custom_components/haushaltsplan` kopieren, Home Assistant neu
starten, dann unter Einstellungen → Geräte & Dienste die Integration
hinzufügen.

Mehr ist nicht nötig. Karten und Design stecken in der Integration und melden
sich beim Start selbst an — kein `/config/www`, keine Ressource, keine
Änderung an der `configuration.yaml`.

Beim Einrichten wird nach den Namen gefragt und danach die Aufgabenliste
gezeigt, die man gleich anpassen kann.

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
Konfigurieren. Dort stehen Personen und Aufgaben als Textfelder, eine Zeile
je Eintrag, Aufgaben im Format `Name = Punkte`.

Umbenennen trifft die Person an derselben Stelle der Liste, ihre Punkte
bleiben. Ein neuer Name am Ende startet bei null. Wer entfernt wird, dessen
Einträge bleiben gespeichert, zählen aber nicht mehr mit.

Schon eingetragene Punkte ändern sich nie rückwirkend. Jeder Eintrag merkt
sich seinen Punktwert selbst.

## Abrechnung

Am Monatsersten wird nachts abgerechnet. War Home Assistant aus, holt er es
beim nächsten Start nach, auch über mehrere Monate.

Beispiel, Mia 60 Punkte und Tim 40:

- Standard: Mia startet bei 0, Tim bei −20 und muss die aufholen.
- Alternative: Nullpunkt beim Durchschnitt, also Mia +10 und Tim −10.

Beides hält die Abstände exakt und verschiebt nur den Nullpunkt. Mit mehr
Personen gilt dasselbe. Umstellbar in den Einstellungen.

Die vollen Punktestände wandern nicht mit. Jeder Monat fängt neu an, übrig
bleibt nur der Abstand.

## Karten

Vier Stück, alle in der Integration enthalten:

- `custom:haushaltsplan-fazit-card` — Zwischenstand des Monats
- `custom:haushaltsplan-heute-card` — Eintragen, große Tasten, fürs Handy
- `custom:haushaltsplan-woche-card` — Woche, Aufgaben als Zeilen
- `custom:haushaltsplan-card` — Monatsplan im Papierlook, eher für Tablet
  oder Rechner

Einfügen über Karte hinzufügen → Manuell. Jede sucht sich den Sensor selbst,
bei mehreren Plänen `entity:` angeben. Ein fertiges Dashboard steht in
`dashboard-beispiel.yaml`.

Mehrfacheinträge an einem Tag werden zusammengefasst: Fünfmal Kaffee von
Karin steht als `K5` im Feld. Zum Wegnehmen ein Tipp aufs Feld und
"Feld leeren", das nimmt immer nur einen Strich weg.

Einstellbar je Karte:

```yaml
type: custom:haushaltsplan-woche-card
zeilenhoehe: 44        # Höhe einer Aufgabenzeile
namensbreite: 38%      # Breite der Namensspalte
```

```yaml
type: custom:haushaltsplan-card
zeilenhoehe: 22        # angestrebte Höhe einer Tageszeile
vollbild: true         # Höhe von der Ansicht nehmen (Panel-Modus)
hoehe: 600             # oder feste Höhe in Pixeln
```

Die Monatskarte rechnet Spaltenbreite, Zeilenhöhe und Schriftgrößen aus der
vorhandenen Fläche aus. Weniger Aufgaben heißt breitere Spalten und größere
Schrift.

## Farben

Sechs Tintenfarben, eine je Person: Ziegelrot, Stahlblau, Bronze, Pflaume,
Petrol, Oliv. Alle haben dieselbe Helligkeit und Sättigung und unterscheiden
sich nur im Farbton, damit keine hervorsticht. Jede erreicht auf allen
Untergründen der Karten mindestens 4,5:1 Kontrast. Kein Grün dabei, das ginge
auf den grünen Spalten unter.

## Design

Cremefarbene Blätter auf dunkelgrüner Unterlage. Hell- und Dunkelmodus sind
absichtlich gleich, sonst stünde das helle Blatt nachts in einem schwarzen
Rahmen.

Auswählen unter Ansicht bearbeiten → Design → Haushaltsplan, oder für sich
selbst unter Profil → Design.

Eine Einschränkung: Home Assistant sieht nicht vor, dass eine Integration ein
Design mitbringt. Üblich wäre eine Datei unter `/config/themes` plus Eintrag
in der `configuration.yaml`, was Dateizugriff voraussetzt. Stattdessen trägt
die Integration das Design direkt in die interne Ablage ein. Das kann bei
einem größeren Update von Home Assistant brechen; dann läuft der Plan weiter
und nur die Farben rundherum sind die gewohnten. Wer es lieber klassisch
hält, findet die Datei unter `themes/haushaltsplan.yaml`.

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
