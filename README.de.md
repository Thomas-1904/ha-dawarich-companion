<p align="center"><img src="assets/logo.png" alt="Companion for Dawarich" width="420"></p>

# Companion for Dawarich – Deutsch

Inoffizielle Community-Integration für Home Assistant, die deinen selbst gehosteten [Dawarich](https://dawarich.app)-Server einbindet:
Besuche mit echten Ortsnamen, Besuchs-Kalender, Strecke pro Jahr und Monat, Tage pro Land, Tracking-Wächter,
Familien-Standorte, neuestes Foto und eine fertige Timeline-Karte.

> **Keine offizielle Integration von Dawarich.** Dawarich® ist eine eingetragene EU-Marke der ZeitFlow UG (haftungsbeschränkt).
> Dieses unabhängige Projekt nutzt nur die öffentliche Dawarich-API und enthält weder Code noch Logos von Dawarich.

## Funktionen

- **Sensoren:** Gesamtwerte (Strecke, Punkte, Länder, Städte), Werte dieses Jahres und Monats, Reisetage, Serien, häufigstes Land mit Tagen pro Land, letzter Punkt, aktuelles Land, letzter Besuch, Besuche heute, Besuchsvorschläge, Orte.
- **Neu:** Sensoren *Aktueller Ort*, *Strecke heute*, *Letzte Fahrt*, *Tracking-Qualität* (Punkte und größte Lücke in 24 h).
- **Ereignisse:** *Ort* (angekommen/verlassen) und *Land & Stadt* (gewechselt) für Automationen.
- **Tracking-Wächter:** Binärsensor *Tracking aktiv* und ein **Reparatur-Hinweis**, wenn *n* Stunden kein Punkt ankam.
- **Kalender:** jeder Besuch als Termin.
- **Tracker:** eigene Position aus Dawarich (standardmäßig aus) und **Familienmitglieder**, die ihren Standort teilen.
- **Bild:** neuestes Foto aus Immich/Photoprism über Dawarich.
- **Aktionen:** Besuche und Strecken abrufen, Besuch bestätigen/ablehnen/umbenennen, Ort anlegen, Notiz anlegen, **Verlauf importieren** (Lücken aus dem Home-Assistant-Verlauf füllen, max. 31 Tage je Aufruf), **Zonen abgleichen** (HA-Zonen als Dawarich-Bereiche), aktualisieren.
- **Weiterleitung:** optional Positionen von Home-Assistant-Trackern oder Personen an Dawarich senden.
- **Timeline-Karte** `custom:dawarich-timeline-card` – wird automatisch geladen.
- **Blueprints:** Tracking ausgefallen · Neues Land · Tagesrückblick.

## Voraussetzungen

- Dawarich-Server mit API (getestet mit 1.2x), Adressauflösung für Ortsnamen.
- Home Assistant **2026.3** oder neuer.
- Eine Tracking-App, die oft genug Punkte sendet (z. B. Dawarich-App mit Distanzfilter 50 m und Zeitfilter 1 min).

## Installation

1. Marketplace (ältere Versionen: HACS) → ⋮ → *Über Link hinzufügen* / *Benutzerdefinierte Repositories* → `https://github.com/Thomas-1904/ha-dawarich-companion`, Typ *Integration*.
2. **Companion for Dawarich** herunterladen, Home Assistant neu starten.
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen → Companion for Dawarich*: Server-Adresse und API-Key (Dawarich → *Konto*) eintragen.

## Optionen

Abfrageintervall (10 min), Tracking-Alarm nach (6 h), Reparatur-Hinweis an/aus, Tage mit Besuchen (7), Umkreis für Orte (100 m),
Tracker zur Weiterleitung an Dawarich und Mindestabstand (30 m).
Nicht weiterleiten, wenn das Gerät schon per App oder anderer Integration an Dawarich sendet.
Server, Key und SSL lassen sich später über *⋮ → Neu konfigurieren* ändern.

## Timeline-Karte

```yaml
type: custom:dawarich-timeline-card
days: 7
show_tracks: true
```

Vorgeschlagene Besuche antippen, um sie zu bestätigen oder abzulehnen.

## Hinweise

- Genutzt wird nur die dokumentierte Dawarich-API `/api/v1` (Swagger-Spezifikation des Dawarich-Projekts); verbindlich ist diese Spezifikation.
- **Experimentell:** Familien-Standorte, Fotos und die Weiterleitung von Trackern – Formate dieser Endpunkte sind nur lose dokumentiert. Weiterleitung ist standardmäßig aus; Familie und Fotos schalten sich ab, wenn der Server sie nicht anbietet.
- Bei `429` hält sich die Integration an `Retry-After`. Standard-Intervall 10 Minuten, stündliche Werte einmal pro Stunde.
- Mindestversion des Servers: 1.0 (Reparatur-Hinweis bei älteren Servern).

## Fehlersuche und Grenzen

- *Tracking-Qualität* lückenhaft/aus: Tracking-App prüfen (Akku-Optimierung aus, Distanzfilter ≈ 50 m, Zeitfilter ≈ 1 min).
- Ereignisse entstehen durch Vergleich zweier Abfragen, kommen also im Abfragetakt; nach einem Neustart feuert beim ersten Abruf nichts.
- Nur Abfragen (Polling), Dawarich hat keinen Push-Kanal.
- Diagnose herunterladen und an ein Issue hängen – Adresse, Key und Koordinaten sind geschwärzt.

## Entfernen

*Einstellungen → Geräte & Dienste → Companion for Dawarich → ⋮ → Löschen*, danach im Marketplace/HACS entfernen. Daten in Dawarich bleiben unberührt.

## Datenschutz

Standortverläufe sind personenbezogene Daten. Nur Konten von Personen einbinden, die einverstanden sind.
Positionen in Attributen landen wie jeder Zustand im Recorder – Entitäten bei Bedarf ausschließen.

## Versionen

Wie Home Assistant: `JAHR.MONAT.PATCH`, z. B. `2026.12.0`. Alle Änderungen stehen im [Changelog](CHANGELOG.md).

## Pflege

Ein Hobbyprojekt, gepflegt in meiner Freizeit, soweit Zeit und Lust es zulassen.
Issues und Pull Requests sind willkommen, eine Reaktionszeit oder Support gibt es aber nicht garantiert.

Die Integration ist mit KI-Unterstützung entstanden (Claude von Anthropic). Konzept, Anforderungen, Tests und
Pflege liegen beim Autor Thomas-1904. Änderungen werden geprüft und durch automatisierte Tests abgedeckt;
ich nutze die Integration täglich mit meinem eigenen Dawarich-Server.

## Lizenz

MIT – siehe [LICENSE](LICENSE). Dawarich ist ein eigenständiges Projekt mit eigener Lizenz (AGPL-3.0).
Icon und Logo sind ein eigenes Design für diese Integration und nicht das Dawarich-Logo.
