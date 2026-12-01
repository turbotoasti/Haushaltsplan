# Haushaltsplan für Home Assistant

Punkte für erledigte Hausarbeit, für zwei bis sechs Personen. Am Monatsende wird
abgerechnet, der Vorsprung wandert als Übertrag in den nächsten Monat.
Nachbau des Papierplans an der Wand.

## Personen und Aufgaben einstellen

Beim ersten Einrichten fragt die Integration in zwei Schritten:

1. **Wer macht mit?**
2. **Passen diese Aufgaben?** - die Liste vom Haushaltsplan steht schon drin und
   kann direkt geändert werden.

Das zu ändern geht über:

**Einstellungen → Geräte & Dienste → Haushaltsplan → Konfigurieren**

Dort stehen drei Felder:

**Personen** — eine je Zeile, mindestens zwei, höchstens sechs:

Umbenennen trifft die Person an derselben Stelle der Liste, ihre bisherigen
Punkte bleiben also erhalten. Ein neuer Name am Ende kommt als neue Person
dazu und startet bei null. Wird jemand entfernt, bleiben dessen Einträge
gespeichert, zählen aber nicht mehr mit - trägt man den Namen wieder ein,
entsteht allerdings eine neue Person, die alten Einträge gehören weiter zur
alten.

**Aufgaben und Punkte** — eine je Zeile als `Name = Punkte`:

```
Kochen = 4
Kaffee = 0,5
```

Zeile ändern ändert die Punkte, Zeile dazu ergibt eine neue Aufgabe, Zeile
weg entfernt sie. Schon eingetragene Punkte bleiben, wie sie waren: jeder
Eintrag trägt seinen Punktwert selbst, es wird nichts rückwirkend umgerechnet.

**Übertrag in den nächsten Monat** — siehe unten.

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

Aufgaben und Punkte lassen sich später in den Einstellungen ändern. Bereits
gemachte Einträge behalten ihren ursprünglichen Punktwert, es wird also nichts
rückwirkend umgerechnet.

## Abrechnung am Monatsende

Beispiel: Mia 60 Punkte, Tim 40 Punkte.

**Standard ("Führende Person startet bei 0"):**
Mia startet den neuen Monat mit 0, Tim mit −20. Tim muss die 20 erst
abarbeiten.

**Alternative ("Nullpunkt beim Durchschnitt"):**
Mia startet mit +10, Tim mit −10.

Beide Varianten halten die Abstände zwischen allen Beteiligten exakt fest, sie
legen den Nullpunkt nur anders. Umstellbar in den Einstellungen.

Mit mehr als zwei Personen gilt dasselbe: beim Standard startet die beste
Person bei 0 und alle anderen mit ihrem jeweiligen Rückstand; beim Durchschnitt
liegt der Nullpunkt beim Mittelwert. Geht der Durchschnitt nicht glatt auf,
wird abgerundet - die Abstände bleiben davon unberührt.

Der Abschluss läuft automatisch kurz nach Mitternacht am Monatsersten. War
Home Assistant zu dem Zeitpunkt aus, wird er beim nächsten Start nachgeholt –
auch über mehrere Monate hinweg.

## Installation

Alles, was kopiert werden muss, landet im Konfigurationsverzeichnis von Home
Assistant. Das ist der Ordner, in dem auch die `configuration.yaml` liegt.

### Schritt 1: An die Dateien kommen

Die Home-Assistant-App auf dem Handy reicht dafür **nicht**. Du brauchst
einen der folgenden Wege (Einstellungen → Add-ons → Add-on Store):

| Add-on | Wie es sich anfühlt |
|---|---|
| **Samba share** | Der HA-Ordner erscheint als Netzlaufwerk im Windows-Explorer. Am bequemsten zum Kopieren ganzer Ordner. |
| **Studio Code Server** | Dateiverwaltung und Editor direkt im Browser. Gut, wenn kein Netzlaufwerk möglich ist. |
| **Advanced SSH & Web Terminal** | Kommandozeile. Nur sinnvoll, wenn du damit vertraut bist. |

### Schritt 2: Einen Ordner kopieren

```
Aus diesem Projekt                  →  Nach Home Assistant
custom_components/haushaltsplan/    →  /config/custom_components/haushaltsplan/
```

Das ist alles. **Karten und Design stecken in der Integration.** Sie meldet
beides beim Start selbst an. Es muss also nichts nach `/config/www` kopiert,
keine Ressource eingetragen, keine Theme-Datei abgelegt und die
`configuration.yaml` nicht angefasst werden. Auch das Hochzählen einer
Versionsnummer entfällt - die Integration hängt ihre eigene Version aus der
`manifest.json` an die Adresse der Karten.

### Schritt 3: Neu starten

**Einstellungen → System → oben rechts das Dreipunkt-Menü → Neu starten.**

### Schritt 4: Integration hinzufügen

**Einstellungen → Geräte & Dienste → Integration hinzufügen** → "Haushaltsplan"
eintippen. Dann fragt sie in zwei Schritten nach den Personen und den Aufgaben.

### Schritt 5: Dashboard bauen

**Einstellungen → Dashboards → Dashboard hinzufügen → Neues Dashboard von
Grund auf.** Name z.B. "Punkteplan", dann öffnen und oben rechts auf den Stift.

Zwei Ansichten anlegen (Plus-Zeichen neben dem Reiter):

| Ansicht | Karten darin |
|---|---|
| **Heute** | `custom:haushaltsplan-fazit-card`, darunter `custom:haushaltsplan-heute-card` |
| **Woche** | `custom:haushaltsplan-woche-card` |

Karte einfügen: **Karte hinzufügen → ganz unten "Manuell"**, dann den Text
eintragen, z.B.:

```yaml
type: custom:haushaltsplan-heute-card
```

Je Ansicht unter **Ansicht bearbeiten → Design** das Theme *Haushaltsplan*
auswählen, sonst steht das helle Blatt im dunklen Rahmen.

### Schritt 6: Aufs Handy

In der Home-Assistant-App erscheint das neue Dashboard automatisch in der
Seitenleiste. Soll es beim Öffnen der App gleich da sein:
**Profil → ganz unten "Standard-Dashboard"** auf den Punkteplan stellen.

## Was danach in Home Assistant existiert

Ein Gerät „Haushaltsplan" mit:

| Entität | Bedeutung |
|---|---|
| `sensor.haushaltsplan_punkte_<name>` | Punktestand des laufenden Monats inklusive Übertrag |
| `sensor.haushaltsplan_differenz` | Abstand zwischen beiden, mit Attribut wer führt |
| `sensor.haushaltsplan_monat` | laufender Monat, Attribute enthalten den ganzen Plan |
| `button.haushaltsplan_<aufgabe>_<name>` | ein Tipp = ein Eintrag |
| `button.haushaltsplan_ruckgangig_<name>` | letzten Eintrag dieser Person löschen |

Die genauen Entitäts-IDs hängen von den eingetragenen Namen ab. Nachsehen unter
**Entwicklerwerkzeuge → Zustände**.

Attribute am Punkte-Sensor: `punkte_ohne_uebertrag`, `uebertrag`, `monat` und
`aufgaben` (wie oft welche Aufgabe gemacht wurde).

## Dienste

`haushaltsplan.eintragen` – Person, Aufgabe, optional Anzahl und Datum.
Zum Nachtragen, wenn jemand vergessen hat zu tippen.

`haushaltsplan.entfernen` – einen einzelnen Eintrag an einem bestimmten Tag
löschen. Steht dort ein Mehrfacheintrag, wird nur ein Strich weggenommen.

`haushaltsplan.rueckgaengig` – letzten Eintrag löschen, optional nur für eine
Person.

`haushaltsplan.monat_abschliessen` – sofort abrechnen, statt auf den Ersten zu
warten.

## Farben

Die sechs Tintenfarben sind nach nachgerechnetem Kontrast ausgewählt, nicht
nach Gefühl: Tintenrot, Marineblau, Pflaume, Sepia, Petrol, Bordeaux. Jede
erreicht auf allen Untergründen der Karten mindestens 4,5:1 (WCAG AA) - auf
dem grünen Zellton, auf dem hellen, auf der Markierung des heutigen Tages und
als Hintergrund hinter weißer Schrift.

Deshalb ist kein Grün dabei: Es würde auf den grünen Spalten untergehen. Und
deshalb sind die Zellen heller (`#c5d5c6`) als die Kopfzeilen (`#7d9d80`) - mit
dem kräftigen Grün als Zellhintergrund erreichte keine einzige Tintenfarbe
einen ausreichenden Kontrast.

## Design (Theme)

Der Plan bringt sein eigenes Aussehen mit: cremefarbene Blätter auf
dunkelgrüner Unterlage, grüne Kopfleiste, dunkelgrüne Schrift.

Ohne eigenes Design stehen die hellen Karten in einem schwarzen Rahmen,
sobald das Handy im Dunkelmodus läuft - das sieht aus wie ein Fehler.
Deshalb sind Hell- und Dunkelmodus bewusst **identisch**: Papier bleibt
Papier.

**Kopieren oder eintragen muss man nichts.** Die Integration meldet das
Design beim Start selbst an. Es taucht danach unter dem Namen
*Haushaltsplan* in der Auswahl auf:

- je Ansicht: **Stift → Ansicht bearbeiten → Design → Haushaltsplan**
- oder für dich persönlich: **Profil → Design**

### Wie das funktioniert, und was daran wackelig ist

Home Assistant bietet keine offizielle Schnittstelle, mit der eine
Integration ein Design mitliefern kann. Üblich wäre eine Datei unter
`/config/themes` plus ein Eintrag in der `configuration.yaml` - beides
setzt Dateizugriff auf den Rechner voraus, auf dem Home Assistant läuft.

Die Integration trägt ihr Design deshalb direkt in die Ablage ein, aus der
Home Assistant auch die Themes aus der `configuration.yaml` nimmt. Das
funktioniert, nutzt aber eine interne Struktur. Bei einem größeren Update
von Home Assistant kann es brechen.

Abgesichert ist es: Schlägt das Anmelden fehl, läuft der Haushaltsplan
weiter, nur die Farben rundherum bleiben die gewohnten. Im Protokoll steht
dann eine Warnung.

Ruft jemand den Dienst `frontend.reload_themes` auf, wirft Home Assistant
alle Designs weg, die nicht aus einer Datei stammen. Die Integration merkt
das und trägt ihres erneut ein.

### Lieber klassisch als Datei?

Wer das Design lieber selbst pflegen möchte, findet es als
`themes/haushaltsplan.yaml` im Projekt. Dann wie gewohnt nach
`/config/themes/` kopieren und in die `configuration.yaml` eintragen:

```yaml
frontend:
  themes: !include_dir_merge_named themes
```

Die Datei aus dem Projekt hat denselben Namen wie das eingebaute Design und
ersetzt es damit.

## Die vier Karten

Die Karten stecken in der Integration selbst, in
`custom_components/haushaltsplan/frontend/haushaltsplan-card.js`. Alle teilen
sich diese eine Datei.

| Karte | Wofür |
|---|---|
| `custom:haushaltsplan-fazit-card` | Zwischenstand des laufenden Monats: Punkte je Person als Balken, wer führt, wie viele Tage noch. |
| `custom:haushaltsplan-heute-card` | Eintragen. Je Aufgabe eine breite Zeile mit einer Taste je Person (mindestens 46x44 Pixel). Fürs Handy. |
| `custom:haushaltsplan-woche-card` | Überblick über die Woche. Aufgaben als Zeilen, Tage als Spalten, mit Pfeilen blättern. |
| `custom:haushaltsplan-card` | Monatsplan im Papierlook wie der Zettel an der Wand. Für großen Bildschirm. |

Warum drei: Eintragen passiert immer für heute und braucht große Tasten.
Nachschauen passiert seltener und braucht ein Raster. Beides in eine Ansicht zu
pressen macht die Felder so klein, dass man sie am Handy nicht mehr trifft.

Mehrfacheinträge an einem Tag werden zusammengefasst: Fünfmal Kaffee von
Karin steht als **K5** im Feld, nicht als "KKKKK". Die Schrift richtet sich
danach, wie viele verschiedene Personen in dem Feld stehen - bei einer Person
groß, bei vieren klein. Zum Wegnehmen reicht weiterhin ein Tipp auf das Feld
und "Feld leeren", das nimmt immer nur einen Strich weg.

Die Wochenkarte wächst mit der Zahl der Aufgaben nach **unten** statt nach
rechts - mit zwanzig Aufgaben wird die Liste länger, die Tagesspalten bleiben
gleich breit. Beim Monatsplan ist es umgekehrt, dort kostet jede Aufgabe
Spaltenbreite.

### Wie die Karten ins Dashboard kommen

Nichts kopieren, nichts eintragen: Die Integration liefert die Karten selbst
aus und meldet sie beim Frontend an. Im Kartenwähler stehen sie unter ihren
Namen bereit, oder man fügt sie manuell ein:

```yaml
type: custom:haushaltsplan-fazit-card
```

```yaml
type: custom:haushaltsplan-heute-card
```

```yaml
type: custom:haushaltsplan-woche-card
```

```yaml
type: custom:haushaltsplan-card
```

Jede Karte sucht sich den passenden Sensor selbst. Wer mehrere Haushaltspläne
hat, gibt ihn an: `entity: sensor.haushaltsplan_monat`.

**Technisch**: Beim Einrichten meldet die Integration den Ordner
`custom_components/haushaltsplan/frontend/` unter der Adresse
`/haushaltsplan/` an und ruft `add_extra_js_url` auf. Home Assistant schreibt
daraufhin ein `import("/haushaltsplan/haushaltsplan-card.js?v=0.1.0")` in
seine Startseite. Die Versionsnummer stammt aus der `manifest.json`, der
Browser holt sich nach einem Update also von selbst die neue Fassung.

### Einstellungen der Karten

Wochenkarte:

```yaml
type: custom:haushaltsplan-woche-card
zeilenhoehe: 44        # Höhe einer Aufgabenzeile in Pixeln
namensbreite: 38%      # Anteil der Breite für die Aufgabennamen
```

Monatskarte:

```yaml
type: custom:haushaltsplan-card
zeilenhoehe: 22        # angestrebte Höhe einer Tageszeile
vollbild: true         # nur im Panel-Modus: Höhe von der Ansicht nehmen
hoehe: 600             # oder feste Höhe in Pixeln
zeilenhoehe_min: 0     # im Vollbild: lieber scrollen als kleiner werden
```

Schriftgrößen stellt die Monatskarte selbst ein: Sie misst die vorhandene
Fläche und rechnet daraus Spaltenbreite, Zeilenhöhe und Schriftgrößen. Wenige
Aufgaben heißt breitere Spalten und größere Schrift. Beim Drehen des Handys
wird neu gerechnet.

Das Blatt ist bewusst immer hell gehalten, auch bei dunklem Design - es soll
nach Papier aussehen.

### Dashboard mit Tabs

Empfohlene Aufteilung, so ist es in der Testumgebung eingerichtet:

| Tab | Inhalt |
|---|---|
| **Heute** | Zwischenstand-Karte oben, darunter die Heute-Karte zum Eintragen |
| **Woche** | Wochenkarte |

Anlegen über **Dashboard bearbeiten → Ansicht hinzufügen** (je eine Ansicht je
Tab), dann in jede Ansicht die passenden Karten einfügen.

Die Monatskarte ist weiterhin vorhanden, steht aber in keinem Tab. Wer den
Papierplan sehen will, legt dafür eine dritte Ansicht an.

## Beispiel-Dashboard

Siehe [dashboard-beispiel.yaml](dashboard-beispiel.yaml). Inhalt in eine neue
Dashboard-Ansicht einfügen (Dashboard bearbeiten → drei Punkte → Rohkonfiguration)
und die Entitäts-IDs an die eigenen Namen anpassen.

## Tests

Die Rechenlogik lässt sich ohne Home Assistant prüfen:

```bash
python tests/test_logik.py
```

Geprüft werden Punktwerte, halbe Punkte, Kürzelbildung, Übertrag in beiden
Varianten, Monatswechsel inklusive Nachholen, sowie dass Umbenennen und
Punkteänderungen alte Einträge nicht verfälschen.

## Grenzen

- Zwei bis sechs Personen. Mehr würde den Plan am Handy unbrauchbar machen.
- Genau eine Instanz pro Home Assistant.
- Die Plan-Ansicht wie auf Papier (Tage × Aufgaben) gibt es noch nicht als
  Karte. Die Daten dafür liegen aber bereits im Attribut `eintraege_pro_tag`
  von `sensor.haushaltsplan_monat`.
