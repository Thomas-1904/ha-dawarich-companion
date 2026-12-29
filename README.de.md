<p align="center">
  <img src="assets/logo.png" alt="Companion for Dawarich" width="420">
</p>

<h1 align="center">Companion for Dawarich</h1>

<p align="center">
  <em>Inoffizielle Community-Integration – nicht verbunden mit dem Dawarich-Projekt.<br>
  <a href="README.md">English</a></em>
</p>

<p align="center">
  <a href="https://github.com/Thomas-1904/ha-dawarich-companion/releases"><img alt="Release" src="https://img.shields.io/github/v/release/Thomas-1904/ha-dawarich-companion?color=0f766e"></a>
  <a href="https://hacs.xyz"><img alt="HACS / Marketplace" src="https://img.shields.io/badge/HACS%20%2F%20Marketplace-Custom-0f766e"></a>
  <a href="LICENSE"><img alt="Lizenz" src="https://img.shields.io/github/license/Thomas-1904/ha-dawarich-companion?color=0f766e"></a>
  <a href="https://github.com/Thomas-1904/ha-dawarich-companion/actions/workflows/validate.yml"><img alt="Validate" src="https://github.com/Thomas-1904/ha-dawarich-companion/actions/workflows/validate.yml/badge.svg"></a>
</p>

Holt deinen selbst gehosteten Standortverlauf aus [Dawarich](https://dawarich.app) in Home Assistant: wo du gerade bist, besuchte Orte mit echten Namen, die Strecke von heute, Jahresstatistiken, Tage pro Land, einen Wächter für deine Tracking-App – dazu Ereignisse für Automationen und eine fertige Timeline-Karte.

Die Integration spricht mit Dawarich **ausschließlich über die öffentliche REST-API (`/api/v1`)** mit deinem persönlichen API-Key. Sie liest deine Daten und schreibt – nur wenn du es auslöst – Besuche, Orte, Notizen und Punkte zurück. Dawarich bleibt die maßgebliche Quelle. Fragen zu dieser Integration bitte hier im Repository stellen, nicht beim Dawarich-Projekt.

> Dawarich® ist eine eingetragene EU-Marke der ZeitFlow UG (haftungsbeschränkt). Dieses unabhängige Projekt enthält weder Code noch Logos von Dawarich.

<p align="center">
  <a href="assets/screenshots/readme-showcase-de.png"><img src="assets/screenshots/readme-showcase-de.png" alt="Timeline- und Jahresrückblick-Karte" width="100%"></a>
</p>
<p align="center"><sub>Timeline · Jahresrückblick hell · dunkel — Beispieldaten</sub></p>

**Inhalt:** [Highlights](#highlights) · [Voraussetzungen](#voraussetzungen) · [Installation](#installation) · [Entitäten](#entitäten) · [Optionen](#optionen) · [Wie die Daten aktualisiert werden](#wie-die-daten-aktualisiert-werden) · [Timeline-Karte](#timeline-karte) · [Jahresrückblick-Karte](#jahresrückblick-karte) · [Kartenansicht](#kartenansicht) · [Reisen](#reisen) · [Langzeitstatistik](#langzeitstatistik) · [Aktionen](#aktionen) · [Ereignisse](#ereignisse) · [Blueprints](#blueprints) · [Sprachassistent (Assist)](#sprachassistent-assist) · [Fehlersuche](#fehlersuche) · [Diagnose](#diagnose) · [Entfernen](#entfernen) · [Bekannte Grenzen](#bekannte-grenzen) · [Versionen](#versionen) · [Pflege](#pflege) · [Lizenz](#lizenz)

## Highlights

- 📍 **Aktueller Ort** – aus einem offenen Besuch in Dawarich, sonst der nächste bekannte Ort
- 🗓️ **Besuche** mit echten Ortsnamen als Sensoren und Kalender; in Home Assistant bestätigen, ablehnen oder umbenennen
- 🚗 **Heute** – Strecke heute und letzte Fahrt mit Dauer und Verkehrsmittel
- 🌍 **Statistik** – gesamt, dieses Jahr, diesen Monat; Länder, Städte, Tage pro Land, Serien
- 🩺 **Tracking-Wächter** – Qualitätsbewertung, größte Lücke, Upload-Verzögerung und ein Reparatur-Hinweis, wenn die Tracking-App nichts mehr sendet – aber nicht, wenn du nur stillstehst
- 🧳 **Reisen** – automatisch erkannt, wenn du weit von zu Hause bist: Ziel, Länder, Tage, Ereignisse und ein Reise-Kalender
- 🔔 **Ereignisse** – Ort erreicht/verlassen, Land oder Stadt gewechselt – für eigene Automationen
- 🧩 **Drei Karten** inklusive, werden automatisch geladen: *Timeline* eines Tages, *Jahresrückblick* (Zahlen, Monate, Heatmap, Länderpass, Verkehrsmittel, CO₂, Flüge, Rekorde, Heute vor …) und eine *Karte* mit den Wegen des Tages
- 📈 **Langzeitstatistik** – die Strecke aller Jahre in den Statistik- und Verlaufskarten von Home Assistant
- 🗣️ **Assist** – frag, wo du bist, wie weit du gekommen bist, wo du warst und nach deiner Reise
- 🗓️ **Jedes Jahr seit dem ersten Punkt** – Jahresrückblick, Rekorde über alle Jahre und *Heute vor …* in früheren Jahren
- ✅ **Weniger Klicks** – vorgeschlagene Besuche in deinen Home-Assistant-Zonen werden automatisch bestätigt und benannt (optional)
- ↩️ **Lücken füllen** – Positionen aus dem Home-Assistant-Verlauf an Dawarich senden

## Voraussetzungen

- Dawarich mit API-Zugang, **ab 1.0** (getestet mit 1.22). Für Ortsnamen muss die Adressauflösung (Reverse Geocoding) in Dawarich aktiv sein.
- Home Assistant **2026.3** oder neuer.
- Eine Tracking-App, die oft genug Punkte sendet – z. B. die Dawarich-App mit Distanzfilter ≈ 50 m und Zeitfilter ≈ 1 min. Die Besuchserkennung braucht mehrere Punkte pro Aufenthalt.

## Installation

**Marketplace (Home Assistant 2026.11 und neuer):** Einstellungen → Marketplace → ⋮ → *Über Link hinzufügen* → `https://github.com/Thomas-1904/ha-dawarich-companion` → *Companion for Dawarich* installieren → Home Assistant neu starten.

**HACS (Home Assistant 2026.10 und älter):** HACS → ⋮ → *Benutzerdefinierte Repositories* → obige Adresse, Typ *Integration* → installieren → neu starten.

**Manuell:** `dawarich_companion.zip` aus dem neuesten [Release](https://github.com/Thomas-1904/ha-dawarich-companion/releases) nach `/config/custom_components/dawarich_companion` entpacken, neu starten.

Danach: Einstellungen → Geräte & Dienste → Integration hinzufügen → **Companion for Dawarich**, Server-Adresse (z. B. `http://192.168.1.10:3000`) und API-Key (Dawarich → *Konto*) eintragen. *SSL-Zertifikat prüfen* nur bei selbst signierten Zertifikaten abschalten. Ändert sich der Key, fragt Home Assistant danach (erneute Anmeldung); Adresse, Key und SSL lassen sich jederzeit über ⋮ → *Neu konfigurieren* ändern.

Jedes Dawarich-Konto (z. B. jedes Familienmitglied mit eigenem Key) wird als eigener Eintrag hinzugefügt.

## Entitäten

| Gruppe | Entitäten |
|---|---|
| Jetzt | *Aktueller Ort* (mit Quelle Besuch/Ort, seit, Abstand), *Aktuelles Land* (mit Stadt), *Letzter Punkt* (Zeit; Akku, Genauigkeit, Tempo als Attribute), Tracker *Standort* (standardmäßig aus) |
| Besuche | *Letzter Besuch*, *Besuche heute* (Liste als Attribut), *Vorgeschlagene Besuche*, *Orte*, Kalender *Besuche* |
| Heute | *Strecke heute*, *Letzte Fahrt* (Start, Ende, Dauer, Verkehrsmittel als Attribute) – Flüge, die Dawarich aus AirTrail übernimmt, zählen mit (Attribut `flight` mit Strecke und Flugnummer) |
| Tracking | *Tracking aktiv* (binär, Attribute `stationary`, `stationary_source`), *Tracking-Qualität* (gut / lückenhaft / Stillstand / aus), *Punkte (24 h)*, *Größte Lücke (24 h)*, *Upload-Verzögerung* (wie spät der neueste Punkt bei Dawarich ankam) |
| Reisen | *Auf Reisen* (binär; Ziel, Land, Flagge, Beginn, Tage, Entfernung von zu Hause, weitester Punkt, Länder und Städte als Attribute – zu Hause die letzte Reise), Kalender *Reisen* |
| Fußabdruck | *CO₂ dieses Jahr* (kg, Schätzung pro Verkehrsmittel als Attribut; Flüge aus AirTrail mit ihrer echten Strecke) |
| Statistik | *Strecke gesamt* (km, Länder und Städte pro Jahr und Rekorde über alle Jahre als Attribute), *Punkte gesamt*, *Punkte mit Adresse*, *Länder gesamt*, *Städte gesamt*, *Strecke dieses Jahr* (Monatswerte und Jahresrückblick als Attribute), *Strecke diesen Monat*, *Länder dieses Jahr*, *Städte dieses Jahr*, *Tage mit Bewegung dieses Jahr*, *Aktuelle Serie*, *Längste Serie*, *Häufigstes Land dieses Jahr* (Tage pro Land als Attribut) |
| Heute vor … | *Heute vor einem Jahr* – wo du an diesem Datum in früheren Jahren warst (alle Jahre als Attribut, einmal täglich) |
| Ereignisse | *Ort* (arrived, left), *Land, Stadt & Reise* (country_changed, city_changed, trip_started, trip_ended) |
| Experimentell | Tracker für *Familienmitglieder*, die ihren Standort teilen, *Neuestes Foto* (Immich / Photoprism über Dawarich) |
| Diagnose | *Server* (Verbindung), *Server-Version*, Update-Entität *Dawarich-Server* (neueres Dawarich-Release verfügbar; nur Anzeige) |

Funktionen, die dein Server nicht anbietet (z. B. Familie oder Fotos), werden erkannt und automatisch abgeschaltet.

Ländernamen erscheinen in der Sprache von Home Assistant, egal in welcher Sprache Dawarich sie gespeichert hat („Germany“ und „Deutschland“ sind dasselbe Land); `country_code` und `flag` stehen als Attribute bereit.

## Optionen

Einstellungen → Geräte & Dienste → Companion for Dawarich → *Konfigurieren*:

- **Abfrageintervall** in Minuten (Standard 10, 2–120).
- **Tracking-Alarm nach** Stunden ohne neuen Punkt (Standard 6) und **Reparatur-Hinweis** an/aus.
- **Prüfung „noch vor Ort“** *(optional)*: eine Person oder ein Gerätetracker aus Home Assistant. Solange er eine Position nahe dem letzten Dawarich-Punkt meldet, gilt eine lange Lücke als *Stillstand* – *Tracking aktiv* bleibt an, *Tracking-Qualität* zeigt *Stillstand*, und es erscheint kein Reparatur-Hinweis. Ohne diese Option wirkt ein Dawarich-Besuch, der noch offen ist oder mit dem letzten Punkt endet, bis zu 24 Stunden lang genauso. Nimm einen Tracker mit GPS-Koordinaten – am besten den Tracker der Companion-App auf dem Handy, mit dem du trackst; ein „Mein Gerät finden“-Tracker verliert oft seine Position. Liefert die Entität über eine Stunde keine Position, weist ein Reparatur-Hinweis darauf hin.
- **Tage mit Besuchen**, die die Besuchs-Sensoren zurückschauen (Standard 7).
- **Umkreis für Orte** für *Aktueller Ort* (Standard 100 m).
- **Besuche in Zonen bestätigen** *(standardmäßig aus)*: vorgeschlagene Besuche in einer Home-Assistant-Zone werden bestätigt und nach der Zone benannt.
- **Entfernung für Reisen** (Standard 100 km): weiter als diese Entfernung vom Standort von Home Assistant gilt als Reise.
- **Strecke in die Langzeitstatistik** *(standardmäßig an)*: siehe [Langzeitstatistik](#langzeitstatistik).
- **Diese Tracker an Dawarich senden** *(experimentell, standardmäßig aus)* und der **Mindestabstand** zwischen gesendeten Punkten (Standard 30 m). Kein Gerät weiterleiten, das schon per App an Dawarich sendet. Verwendet wird der Zeitpunkt, zu dem der Tracker die Position gemessen hat, wenn er ihn meldet (`last_seen`, `last_timestamp`, `timestamp`); Akku, Geschwindigkeit, Höhe und Genauigkeit werden mitgesendet (`velocity`, wie OwnTracks es meldet, wird von km/h in m/s umgerechnet). Der Diagnose-Sensor *Weiterleitung* zeigt den Status pro Tracker, und solange ein weitergeleiteter Tracker nicht verfügbar ist, erscheint ein Reparatur-Hinweis.

## Wie die Daten aktualisiert werden

- **Im Abfrageintervall:** Statistik, neuester Punkt, Besuche, Fahrten von heute und gestern, Familien-Standorte.
- **Alle 30 Minuten:** die Punkte der letzten 24 Stunden (schlank) für die Tracking-Qualität.
- **Stündlich:** Aufenthalte pro Land, Insights, Jahresrückblick, Orte, Fotos; auf Reisen die Punkte seit Reisebeginn.
- **Zweimal täglich:** das neueste Dawarich-Release auf GitHub (`api.github.com`) für die Update-Entität *Dawarich-Server* – Entität deaktivieren, um das abzuschalten. Dawarich selbst aktualisierst du weiter selbst (Docker, Add-on).
- **Einmal täglich:** *Heute vor …* und die Langzeitstatistik (Insights aller Jahre).
- Bei `429` wartet die Integration so lange, wie Dawarich verlangt (`Retry-After`). Endpunkte mit `404` werden bis zum nächsten Neustart nicht mehr abgefragt.
- Dawarich hat keinen Push-Kanal – alles läuft über Abfragen.

## Timeline-Karte

```yaml
type: custom:dawarich-timeline-card
title: Mein Tag          # optional
days: 7                  # 1–14
show_tracks: true        # Fahrten und km zwischen den Besuchen
config_entry_id: …       # nur bei mehreren Konten
```

Vorgeschlagene Besuche antippen, um sie zu bestätigen oder abzulehnen.

## Jahresrückblick-Karte

<p align="center"><sub>Komplette Karte: <a href="assets/screenshots/readme-year-card-de.png">hell</a> · <a href="assets/screenshots/readme-year-card-dark-de.png">dunkel</a></sub></p>

```yaml
type: custom:dawarich-year-card
title: Mein Jahr          # optional
year: 2025                # optional, Standard: dieses Jahr
show_year_picker: true    # zwischen allen Jahren mit Daten wechseln
header: false            # Kopfzeile (Titel und Jahr) ausblenden
sections: [summary, months, heatmap, passport, travel, flights, records, on_this_day]   # travel enthält die CO₂-Schätzung, flights braucht AirTrail
config_entry_id: …        # nur bei mehreren Konten
```

Passt sich dem Theme an (hell und dunkel). Mit `sections` lassen sich kleinere Karten bauen, z. B. nur `[passport]`.

<p align="center">
  <a href="assets/screenshots/readme-co2-de.png"><img src="assets/screenshots/readme-co2-de.png" alt="Verkehrsmittel und CO₂-Schätzung" width="100%"></a>
</p>
<p align="center"><sub>Abschnitt <i>travel</i>: Verkehrsmittel, Tageszeit, CO₂-Schätzung und Lieblingsorte — Beispieldaten</sub></p>

## Kartenansicht

```yaml
type: custom:dawarich-map-card
title: Wege              # optional
height: 320              # px
days: 7                  # wie weit zurückgeblättert werden kann (1–14)
show_visits: true
config_entry_id: …       # nur bei mehreren Konten
```

Die Wege eines Tages, gefärbt nach Verkehrsmittel, und die Besuche auf der Karte von Home Assistant (Theme, Dunkelmodus und Kartenebenen wie bei der eingebauten Karte). Mit ‹ › tageweise zurückblättern.

## Reisen

Solange dein neuester Punkt weiter als die *Entfernung für Reisen* (Standard 100 km) vom Standort von Home Assistant entfernt ist, bist du auf Reisen. Die Integration geht deine Punkte zurück bis zur Abreise und hält Ziel (der weiteste Ort), Länder, Städte, Tage und Entfernung von zu Hause stündlich aktuell. *Auf Reisen* geht aus, wenn du zurück bist; die Reise wird (ab 3 Stunden Dauer) gespeichert und erscheint im Kalender *Reisen*. Die Ereignisse `trip_started` / `trip_ended` (Entität *Land, Stadt & Reise* und `dawarich_companion_event`) eignen sich für Automationen, z. B. einen Urlaubsmodus.

## Langzeitstatistik

Einmal täglich wird die Strecke pro Tag aller Jahre mit Daten als externe Statistik **Dawarich distance** (`dawarich_companion:distance_…`, km, aufsummiert) eingespielt. Damit funktionieren die Karten *Statistik-Diagramm* und *Statistik* – z. B. Strecke pro Monat oder Jahr über alle Jahre – ganz ohne Template. In den Optionen abschaltbar.

## Aktionen

| Aktion | Was sie tut |
|---|---|
| `get_visits` | Besuche in einem Zeitraum (Antwort: id, name, short_name, status, start, end, duration_min, Position, Stadt, Land) |
| `get_tracks` | Fahrten in einem Zeitraum (Antwort mit `distance_km`, Dauer, Verkehrsmittel, Koordinaten) |
| `set_visit_status` · `rename_visit` | Besuch bestätigen / ablehnen, Namen geben |
| `create_place` · `create_note` | Neuer Ort; Notiz an einer Position (Entität, Koordinaten oder neuester Punkt) |
| `import_history` | Positionen von Trackern/Personen aus dem Home-Assistant-Verlauf an Dawarich senden – füllt Lücken, max. 31 Tage je Aufruf |
| `sync_zones` | Für jede Home-Assistant-Zone einen Bereich in Dawarich anlegen, falls es dort noch keinen mit dem Namen gibt (passive Zonen ausgenommen) |
| `get_year` | Alles zu einem Jahr: Strecke, Länder mit Tagen, Monate, Strecke pro Tag, Erstbesuche, Verkehrsmittel, Lieblingsorte, Rekorde, Heute vor … und die Liste aller Jahre |
| `install_sentences` | Assist-Sätze nach `custom_sentences` kopieren und Assist neu laden (Administratoren) |
| `get_daily_distance` | Strecke pro Tag und pro Monat eines Jahres – für Heatmaps und Diagramme (aus den Dawarich-Insights) |
| `refresh` | Sofort aktualisieren, inklusive der stündlichen Daten |

```yaml
action: dawarich_companion.import_history
data:
  entity_id: [person.ich]
  start: "2026-10-26 00:00:00"
  end: "2026-11-20 00:00:00"
response_variable: result   # positions_found, points_sent
```

## Ereignisse

- Ereignis-Entität *Ort*: `arrived` / `left` mit `place`, `full_name`, `source` (Besuch oder Ort).
- Ereignis-Entität *Land & Stadt*: `country_changed` mit `country`, `country_code`, `previous`, `first_this_year`; `city_changed` mit `city`, `previous`, `country`.
- Ereignis-Entität *Land, Stadt & Reise*: `trip_started` / `trip_ended` mit `destination`, `country`, `country_code`, `flag`, `start` (und `end`), `days`, `farthest_km`, `km_from_home`.
- Dieselben Ereignisse gibt es auf dem Event-Bus als `dawarich_companion_event` (`kind`, `type` plus obige Felder).
- Ereignisse entstehen durch den Vergleich zweier Abfragen, kommen also im Abfragetakt und mit Dawarichs eigener Besuchserkennung. Nach einem Neustart feuert beim ersten Abruf nichts. Länder werden über den ISO-Code verglichen, wenn Dawarich ihn liefert.

## Blueprints

| Blueprint | Import |
|---|---|
| Tracking ausgefallen – Meldung, wenn so lange wie eingestellt kein Punkt kam, und wenn es wieder läuft | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FThomas-1904%2Fha-dawarich-companion%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fdawarich_companion%2Ftracking_stopped.yaml) |
| Neues Land – Meldung beim Landwechsel, wahlweise nur für Länder, die dieses Jahr neu sind | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FThomas-1904%2Fha-dawarich-companion%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fdawarich_companion%2Fnew_country.yaml) |
| Besuche bestätigen – jeder Vorschlag kommt mit den Knöpfen *Bestätigen* / *Ablehnen*, die Antwort geht an Dawarich zurück | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FThomas-1904%2Fha-dawarich-companion%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fdawarich_companion%2Fconfirm_visits.yaml) |
| Tagesrückblick – die Orte des Tages als Benachrichtigung | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FThomas-1904%2Fha-dawarich-companion%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fdawarich_companion%2Fdaily_summary.yaml) |

## Sprachassistent (Assist)

**Fertige Sätze (Deutsch und Englisch)** – auch mit dem lokalen Home-Assistant-Agenten, ganz ohne KI. Einmal die Aktion **Assist-Sätze installieren** (`dawarich_companion.install_sentences`, nur Administratoren) ausführen: Sie kopiert [die Sätze](custom_components/dawarich_companion/sentences) nach `<config>/custom_sentences/<Sprache>/` und lädt Assist neu. Nach einem Update werden installierte Satzdateien automatisch aktualisiert; eine selbst geänderte Datei bleibt, wie sie ist. Ein erneutes Ausführen der Aktion ersetzt sie durch die aktuelle Version. Dann zum Beispiel fragen:

- „Wo bin ich gerade?“
- „Wie viele Kilometer bin ich diese Woche gefahren?“ (heute, gestern, diese Woche, diesen Monat, dieses Jahr)
- „Wo war ich gestern?“ / „Wo war ich am Samstag?“
- „Wie lange bin ich schon unterwegs?“

Mit einem KI-Gesprächsagenten die gewünschten Sensoren freigeben (Einstellungen → Sprachassistenten → Freigeben) und frei fragen.

## Fehlersuche

- **Tracking-Qualität lückenhaft oder aus:** Tracking-App prüfen – Akku-Optimierung aus, Distanzfilter ≈ 50 m, Zeitfilter ≈ 1 min. Aufenthalte an einem erkannten Besuch und Flüge aus AirTrail zählen nicht als Lücke.
- **Keine Ortsnamen / Aktueller Ort leer:** Adressauflösung in Dawarich aktivieren; allgemeine Orte (*Unknown*, *Searched Address*) werden ignoriert.
- **Einrichtung scheitert mit „Verbindung fehlgeschlagen“:** Adresse samt Port prüfen, bei selbst signierten Zertifikaten *SSL-Zertifikat prüfen* abschalten.
- **Reparatur-Hinweis „Server zu alt“:** Dawarich aktualisieren.
- **Entitäten nicht verfügbar:** Log und Diagnose (unten) ansehen.

## Diagnose

Einstellungen → Geräte & Dienste → Companion for Dawarich → ⋮ → *Diagnose herunterladen*. Die Datei enthält die Einrichtung, die Dawarich-Version, welche Endpunkte antworten, und kurze Proben jeder Antwort. API-Key, Adresse, Titel, Benutzer-IDs, Koordinaten, Anschriften, Ortsnamen, die Antwort der Adressauflösung sowie Geräte- und Netzwerknamen sind geschwärzt. Bitte an Fehlermeldungen anhängen.

## Entfernen

Integration unter Einstellungen → Geräte & Dienste löschen, danach im Marketplace / in HACS entfernen (oder `custom_components/dawarich_companion` löschen). Deine Daten in Dawarich bleiben unberührt; über die Integration angelegte Bereiche, Orte oder Notizen bleiben dort erhalten.

## Bekannte Grenzen

- Getestet mit einer Dawarich-Instanz (1.22, Docker) und einem Konto. Mehrere Konten sollten funktionieren, sind aber ungetestet.
- **Experimentell:** Familien-Standorte, Fotos und die Weiterleitung von Trackern – diese Endpunkte sind nur lose dokumentiert.
- Strecke heute und letzte Fahrt brauchen Dawarich-*Tracks*; auf Servern ohne Tracks bleiben sie nicht verfügbar.
- `import_history` reicht nur so weit zurück, wie der Recorder von Home Assistant Daten aufbewahrt.
- *CO₂ dieses Jahr* ist eine Schätzung: Dawarich liefert die Zeit pro Verkehrsmittel; daraus wird mit Durchschnittsgeschwindigkeiten eine Strecke und mit typischen Emissionsfaktoren (Umweltbundesamt, gerundet) der CO₂-Wert. Flüge, die Dawarich aus AirTrail übernimmt, zählen mit ihrer echten Strecke statt geschätzt.
- Der Kalender *Reisen* enthält die laufende Reise und alle seit der Installation beendeten Reisen; ältere Reisen werden nicht rekonstruiert.
- *Upload-Verzögerung* braucht nach einem Neustart einen neuen Punkt, bevor sie einen Wert zeigt; gemessen wird im Abfrageintervall.

## Versionen

Wie Home Assistant: `JAHR.MONAT.PATCH` (z. B. `2026.12.1`). Alle Änderungen stehen im [Changelog](CHANGELOG.md). Releases baut der Workflow *Publish release*.

## Pflege

Ein Hobbyprojekt, gepflegt in meiner Freizeit, soweit Zeit und Lust es zulassen. Issues und Pull Requests sind willkommen, eine Reaktionszeit oder Support gibt es aber nicht garantiert.

Die Integration ist mit KI-Unterstützung entstanden (Claude von Anthropic). Konzept, Anforderungen, Tests und Pflege liegen bei Thomas-1904. Änderungen werden geprüft und durch automatisierte Tests abgedeckt; die Integration läuft täglich mit meinem eigenen Dawarich-Server. Ein wöchentlicher automatischer Check vergleicht die genutzten Endpunkte mit der API-Beschreibung der neuesten Dawarich-Version und meldet Abweichungen als Issue.

## Lizenz

MIT – siehe [LICENSE](LICENSE). Dawarich ist ein eigenständiges Projekt mit eigener Lizenz (AGPL-3.0). Icon und Logo sind ein eigenes Design für diese Integration.
