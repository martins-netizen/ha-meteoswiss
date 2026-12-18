# MeteoSwiss im Dashboard

[English guide and YAML](../README.md) · [Deutsche Vorschau](../preview-de.png)

**Beide vollständigen Dashboards benötigen die Frontend-Erweiterung
[Button Card](https://github.com/custom-cards/button-card) (`custom:button-card`),
auch die Variante ohne PV.** Die interaktiven Stundenkurven und die Karte
«Strahlung und Böen» verwenden JavaScript-Vorlagen dieser Erweiterung.
Installiere Button Card und lade die zugehörige Frontend-Ressource, bevor
du diese Karten einfügst. Prüfe die Vorlagen vor der Verwendung. Die
Beispiele orientieren sich an MeteoSwiss 8.5.0 und Button Card 7.0.1.

**Du möchtest ohne weitere Erweiterung beginnen?** Für die
[Fünf-Tage-Prognose](cards/weather-5d.yaml) brauchst du nur eine
MeteoSwiss-Wetterentität. Auch beide Sonnentabellen funktionieren mit den
eingebauten Karten von Home Assistant. Die separate MeteoSwiss Card ist
für keines der Beispiele erforderlich.

Die Vorschau zeigt fiktive Daten. In den Kurven ist 15:00 Uhr ausgewählt.
Das Wetter oben und die Luftfeuchtigkeit beziehen sich weiterhin auf die
aktuelle Modellstunde um 09:00 Uhr.

![Stundenprognose, Strahlung und Böen, Wetter für fünf Tage und die Tabelle Sonne und PV](../preview-de.png)

## 1. Ganzes Dashboard oder einzelne Karte wählen

Das [Dashboard mit PV](dashboard.yaml) und das [Dashboard ohne PV](dashboard-sunshine.yaml)
enthalten alle vier Abschnitte. In einem bestehenden Dashboard kannst du
auch nur die gewünschten Karten ergänzen.

| Einzelkarte | Was sie zeigt | Voraussetzung neben MeteoSwiss |
|---|---|---|
| [Prognose · 24 Stunden](cards/weather-24h.yaml) | Aktuelle Modellwerte und interaktive Kurven für Temperatur, Niederschlag und Wind | Button Card |
| [Strahlung und Böen](cards/radiation-gusts.yaml) | Globalstrahlung, diffuse Strahlung, stärkste Böe und erste Böe ab einem Schwellenwert | Button Card |
| [Prognose · 5 Tage](cards/weather-5d.yaml) | Wettersymbole, Höchst- und Tiefsttemperaturen für bis zu fünf Tage | Keine |
| [Sonne und PV](cards/sunshine-pv.yaml) oder [nur Sonne](cards/sunshine.yaml) | Sonnenstunden pro Tag, wahlweise mit PV-Gesamtertrag und Prognose für die nächste volle Stunde | Keine |

## 2. Entitäten für die Prognose finden

Öffne **Einstellungen → Geräte & Dienste → MeteoSwiss**. Suche das Gerät
**MeteoSwiss Prognose (Basisstandort)** oder das Gerät mit dem Zusatz
**(Prognose)**. Wähle die Wetterentität und die Sensoren desselben Eintrags.
Das Attribut `value_type: forecast` unter **Entwicklerwerkzeuge → Zustände**
hilft dir, die richtige Wetterentität zu erkennen. Die Stundenkurven
erwarten °C, mm und km/h.

**Für PV** wählst du den Standort der Module als Prognoseort. Aktivierst du
in der MeteoSwiss-Konfiguration die **Einstrahlungsprognose für PV-Module**,
kannst du Neigung, Ausrichtung und installierte Modulleistung je Fläche
eintragen. Gib für mindestens eine Fläche eine Leistung über 0 kWp an.
Die Gesamtsensoren berücksichtigen bereits beide konfigurierten Flächen.
Ein Wechsel des Prognoseorts verschiebt auch die PV-Prognose.

| Platzhalter in der YAML-Datei | Entität auf dem Prognosegerät |
|---|---|
| `weather.example_forecast` | Wetterentität mit `value_type: forecast` für Stunden- und Tagesprognosen |
| `sensor.example_global` | Globalstrahlung diese Stunde (Prognose) |
| `sensor.example_diffuse` | Diffuse Strahlung diese Stunde (Prognose) |
| `sensor.example_gust` | Stärkste Windböe in 24 Stunden (Prognose) |
| `sensor.example_sunshine_today` | Erwartete Sonnenscheindauer heute |
| `sensor.example_sunshine_tomorrow` | Erwartete Sonnenscheindauer morgen |
| `sensor.example_pv_today` | PV-Ertrag gesamt (heute), nur mit PV |
| `sensor.example_pv_next_hour` | PV-Ertrag gesamt (nächste Stunde), nur mit PV |

## 3. YAML einsetzen

1. Öffne die gewünschte YAML-Datei und kopiere den Inhalt in einen Texteditor.
2. Ersetze **alle Vorkommen** der Platzhalter durch die Entitäts-IDs aus
   deiner Installation. Im vollständigen Dashboard kommt die Wetterentität
   dreimal vor. Bei den Tabellen stehen die IDs in der Vorlage und unter
   `entity_id`. Die Suche nach `example_` sollte am Ende keinen Treffer liefern.
3. Wähle den passenden Weg für deine Datei.

   - **Einzelkarte** – Öffne das Dashboard im Bearbeitungsmodus und wähle
     **Karte hinzufügen → Manuell**. Füge den Inhalt einer Kartendatei ein.
   - **Ganzes Dashboard** – Erstelle dafür ein neues, leeres Dashboard und
     füge die vollständige Datei mit `views:` im Rohkonfigurationseditor ein.
     So bleibt dein bisheriges Dashboard erhalten.

4. Speichere die gewählte Variante. Prüfe, ob die Werte zur gewählten
   Wetterentität und zum Prognoseort passen.

## Die Anzeige lesen

- **Stundenkurven** – Tippe auf eine Kurve, ziehe den Finger darüber oder nutze
  die Pfeile. Die erste Schaltfläche springt zur aktuellen Stunde zurück.
  Der Niederschlag um 15:00 Uhr gilt für 14:00–15:00 Uhr. Bleiben alle
  24 Stunden trocken, entfällt das Regendiagramm. Beim Wind nennt der Text
  die Herkunft. Die Pfeile zeigen, wohin der Wind weht.
- **Strahlung und Böen** – Die Balken zeigen die Strahlung auf eine horizontale
  Fläche in W/m². Punkte stehen für null, Kreuze für fehlende Werte.
  Die stärkste Böe erscheint nur bei vollständigen 24 Stunden. Den
  Beispielwert in km/h kannst du bei `const threshold = 40` ändern.
  Amtliche Warnungen sind davon unabhängig.
- **Sonne und PV** – Die Tabelle ordnet die Werte nach Datum zu. Striche
  stehen für fehlende Werte. Auch bei null Sonnenstunden kann diffuse
  Strahlung einen PV-Ertrag ermöglichen. Um 09:15 Uhr umfasst die nächste
  volle Stunde den Zeitraum von 10:00 bis 11:00 Uhr.

Für die PV-Tabelle brauchst du keinen Produktionszähler. Wenn du im
**Energie-Dashboard** Prognose und Messung vergleichen möchtest, behalte
den Zähler oder Wechselrichter für die gemessene Produktion. Wähle unter
**Prognose der PV-Erzeugung** den vorhandenen MeteoSwiss-Eintrag einmal aus,
auch bei zwei Modulflächen. **Prognose hinzufügen** öffnet in Home Assistant
2026.12 die separate Einrichtung von Forecast.Solar.

## Falls etwas fehlt

- Bei `Custom element doesn't exist: button-card` prüfe, ob dein Browser die
  Frontend-Ressource von Button Card geladen hat.
- Bei fehlenden Werten prüfe die Entitäts-IDs und Einheiten. Die Sensoren
  liefern ihre Reihen über `hourly_forecast` oder `daily_forecast`.
  Bei Wetterentitäten ruft Home Assistant die Prognosen über seine
  Prognoseschnittstelle ab.
- Verwende beim Weitergeben der Beispiele die neutralen Platzhalter und
  Vorschauen mit fiktiven Daten.
