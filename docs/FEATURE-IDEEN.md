# Feature-Ideen

Gesammelte Ideen für den Minimap-Mod, die noch umgesetzt werden sollen.

## Minimap-Pings anders färben (notiert am 10.12.2026)

**Status:** 1.3.0 (10.12.2026) stürzte im Gefecht ab und wurde nie veröffentlicht, 1.3.1 ohne Ping-Farben.
Neu umgesetzt in 1.3.2 (11.12.2026) mit fest eingebauter blauer Variante, Details siehe "Umsetzung" unten.
Vorschau: `docs/ping-farben-vorschau.png`.

**Worum es geht:**
Wenn man auf die Minimap klickt, wird ein Ping gesetzt (das Dreieck). Diese Pings sollen
sich farblich anpassen lassen.

**Kernidee:** Die eigenen Markierungen sollen eine **andere Farbe** haben als die vom Team, damit man
auf einen Blick sieht, welcher Ping von einem selbst kommt und welcher von den Verbündeten.

**Konkret gewünscht:**
- **Minimap-Marker:** Die Markierungen auf der Minimap sollen z. B. **blau** sein statt der Standardfarbe.
  - Vermutung: Die Marker-Texturen sind fest in den Flash-Dateien (SWF/Scaleform) eingebacken.
    Dann müssen **eigene Texturen** erstellt werden (blaue Varianten) und ersetzt oder zusätzlich geladen werden.
  - Ansatzpunkt: `orig/battle.swf` bzw. `patch_work/battle.swf` mit FFDec öffnen, Package
    `net.wg.gui.battle.views.minimap` (wie in `docs/GUI-ANLEITUNG.md` beschrieben), dort die Ping-/Klick-Marker suchen.
- **Beacon in der Spielwelt:** Der Lichtstreifen bzw. die Säule, die in der 3D-Welt an der Stelle erscheint,
  wo man den Punkt gesetzt hat, soll ebenfalls blau (bzw. in der gewählten Farbe) sein.
  - Klären: Ist das ein Effekt, ein Modell oder eine Textur (z. B. in `res/` oder in den `.pkg`-Paketen)? Lässt sich die Farbe per Python ändern?
- **Standardfarbe:** Ein helles Aqua bzw. ein Ton **zwischen Cyan und Blau**, also "das Gelb, nur in Blau".
  Gleiche Helligkeit und Optik wie der bisherige gelbe Marker, nur der Farbton verschoben.
  - Vorschlag als Startwert: `#2EC4FF` (Alternativen zum Vergleichen: `#33D6FF` etwas cyaniger, `#1EA8FF` etwas blauer).
    Im Spiel gegen den Minimap-Hintergrund testen und ggf. nachjustieren.
- **Einstellbar:** Die Farbe soll wählbar sein, nicht nur fest blau.
- **Einstellung im Garagenmenü:** Die Option soll mit ins Einstellungsmenü des Mods in der Garage
  (Farbauswahl für eigene Pings, ggf. getrennt für Minimap-Marker und Beacon in der Spielwelt).

**Weitere Wünsche:**
- Ping-Farbe einstellbar machen, am besten auch **während des Gefechts** (nicht nur über die Config vor dem Spiel).
- Die Pings der **Verbündeten** auf der Minimap gut erkennbar machen, z. B. mit eigener Farbe
  pro Spieler oder als Unterscheidung "eigener Ping" und "Ping eines Verbündeten".
- Optional: Einstellung, ob und wie Verbündeten-Pings angezeigt werden (an/aus, Farbe).

**Offene Fragen für die Umsetzung:**
- Wo im WoT-Client werden die Minimap-Klick-Marker erzeugt? (in `ref/wot-src-2.3.1.5412` nach der
  Minimap-Ping-/Marker-Logik suchen)
- Lässt sich die Farbe des Markers per Python setzen, oder steckt sie fest im Flash/Scaleform-Asset?
- Wie wird die Einstellung im Gefecht geändert: Hotkey, Klick mit Modifier-Taste oder ein kleines Menü?
- Passt das zur bestehenden Anzeige der Zahlen auf der Minimap (gleiches Config-System nutzen)?

### Was mit 1.3.0 schiefging (11.12.2026)

1.3.0 brachte zwei SWFs mit, in denen die Klassen `MarkAttentionEntryUI` und `AttentionMarkerUI` mit dem
experimentellen AS3-Compiler von FFDec neu übersetzt waren (neue Methode `setPingColorMatrix`). Der Client
stürzte damit zweimal ca. 30 s nach Kampfstart hart ab (Access Violation `0xC0000005`, kein Python-Fehler).
Seit September gab es vorher keinen einzigen Absturz im Log. Konsequenz: **Kein neu kompiliertes
ActionScript mehr.** Die Lösung unten verändert nur die Zeitleiste der Grafik.

### Umsetzung (1.3.2)

**Wo die Pings entstehen (Client 2.4.2.1):**
- Linksklick auf die Minimap sendet `ATTENTION_TO_POSITION`. Der Client meldet jeden Ping über
  `feedback.onStaticMarkerAdded(areaID, creatorID, ...)` an zwei Plugins:
  - Minimap: `minimap/plugins.py` → `AreaStaticMarkerPlugin.__addStaticMarker` → Flash-Symbol
    `MarkAttentionEntryUI` (in `gui/flash/minimapEntriesLibrary.swf`, Kinder `animation` und `reply`)
  - Spielwelt: `markers2d/plugins.py` → `AreaStaticMarkerPlugin.__onStaticMarkerAdded` → Flash-Symbol
    `AttentionMarkerUI` (in `gui/flash/battleStaticMarkers.swf`, Kinder `marker` und `greenPoint`)
- Nur diese beiden Stellen erzeugen die Symbole.
- `creatorID` ist die Fahrzeug-ID des Absenders. `arenaDP.isSquadMan(creatorID)` ist nur wahr, wenn der
  Absender im **eigenen** Zug ist (auch für die eigenen Pings, aber nur, solange man selbst im Zug spielt).

**Regel:** Nur Pings des eigenen Zuges werden blau, deine eigenen eingeschlossen. Alle anderen Spieler,
auch fremde Züge, bleiben im normalen Gelb. Solo wird nichts eingefärbt.

**Fest eingebaute blaue Variante:** `tools/build_ping_swfs.py` liest die Original-SWFs aus den
`gui-part*.pkg` und hängt beiden Symbolen ein **zweites Bild** an: dieselben Grafik-Objekte, nur mit einem
`ColorMatrixFilter` im Zeitleisten-Tag (PlaceObject3). Die Matrix bildet das Original-Orange (`#E0760A`)
exakt auf Aqua-Blau `#2EC4FF` ab, Weiß bleibt Weiß, Schwarz bleibt Schwarz. Das Skript prüft, dass außer
diesen zwei Symbolen nichts geändert ist (alle DoABC-Tags byte-gleich, Bild 1 unverändert).

**Umschalten zur Laufzeit:** `core/ping_colors.py` ruft nach dem Original-Handler die eingebaute
Flash-Methode `gotoAndStop(1)` (gelb) oder `gotoAndStop(2)` (blau) auf. **Jeder** Attention-Ping wird
gestoppt, auch die gelben und auch bei ausgeschaltetem Feature, sonst würde die Zeitleiste zwischen beiden
Bildern wechseln. Fehler beim Ermitteln des Zuges führen deshalb immer zu Bild 1.

**Einstellungen (Garage, ModsSettingsAPI, Abschnitt "Zug-Pings in Blau"):**
- "Zug-Pings blau anzeigen" (an/aus, Standard an). Kein Farbwähler, die Farbe ist fest eingebaut.
- Änderungen gelten ab dem nächsten Ping, also auch mitten im Gefecht.

**Alles steckt in der Mod:** Die Spieldateien (`res/packages/*.pkg`) werden nicht verändert. Die .wotmod
bringt eigene Kopien der zwei SWFs mit, die der Client beim Laden der Mod statt der Originale nutzt.
Mod entfernen = Originalzustand.

**Dateien:**
- `modsrc/altminimapvehiclenames/core/ping_colors.py`: Patch + Bildwahl
- `modsrc/res/gui/flash/*.swf`: SWFs mit blauem zweiten Bild (werden mit in die .wotmod gepackt)
- `tools/build_ping_swfs.py` + `tools/swf_tags.py`: erzeugen die SWFs (kein FFDec nötig)
- `tools/test_ping_colors.py`: Tests

**Testversion:** In `ping_colors.py` `TEST_OWN_PINGS_BLUE = True` setzen und bauen: Dann werden auch eigene
Solo-Pings blau (zum Prüfen im Trainingsraum). Für Releases immer `False` (ein Test prüft das).

**Wichtig nach WoT-Updates:** Die mitgelieferten SWFs ersetzen die Originale des Clients. Nach einem
Client-Update `py -3 tools\build_ping_swfs.py` ausführen und neu bauen, sonst können veraltete SWFs
mitkommen. Das Skript bricht ab, wenn sich der Aufbau der Symbole geändert hat.

## Zug: automatisch bereit + ins Gefecht (notiert am 13.12.2026)

**Status:** umgesetzt in 1.5.0 (Option `squad-ready-one-click`, Standard aus).

**Wunsch:** Als Zugführerin nur **einmal** auf den Gefechts-Button klicken statt
erst „Bereit“ und dann „Gefecht“.

- Eigene Option in den Garagen-Einstellungen, zusätzlich zum Bereit-Button
  zuschaltbar (Standard noch offen).
- Greift **nur**, wenn beide Zugmitglieder schon bereit sind.
  Dann soll ein Klick: mich bereit melden und direkt danach das Gefecht starten.
- Ist noch jemand nicht bereit, bleibt es beim normalen Verhalten aus 1.4.0
  (Klick = nur bereit melden).

**Technische Notizen (Stand 1.4.0):**
- Bereit melden: `IPlatoonController.togglePlayerReadyAction()`
  (Server-Anfrage `setReady`, danach 5 s Sperre für erneutes Umschalten;
  die Sperre soll bleiben).
- Gefecht erst starten, wenn der Server das Bereitsein bestätigt hat
  (Callback/Unit-Event abwarten), sonst lehnt die Validierung ab.
- Prüfen: alle anderen belegten Slots `isReady`, nicht in der Warteschlange.
- Offen: Was passiert, wenn ein Mitglied genau in dem Moment auf
  „Nicht bereit“ geht? (Dann nur bereit melden, kein Start.)
- Offen: Soll das auch mit nur einem Zugmitglied (2er-Zug) gelten?

### Variante: Auto-Start, sobald alle bereit sind (notiert am 13.12.2026)

**Status:** umgesetzt in 1.5.0 (Option `squad-auto-start`, Standard aus, nur im Einstellungsmenü).
Entschieden: startet erst, wenn ich selbst bereit bin; sofort ohne Countdown; gilt auch im 2er-Zug.
Nach Abbruch der Suche startet es erst wieder, wenn zwischendurch jemand nicht bereit war.

**Wunsch:** Ein Haken, mit dem das Gefecht automatisch startet, sobald alle im
Zug bereit sind, ohne dass ich überhaupt noch klicken muss.

- Einstellbar über die Garagen-Einstellungen (Mod-Menü).
- Zusätzlich vielleicht ein kleiner Haken direkt in der Garage (z. B. neben dem
  Gefechts-Button), um es pro Sitzung schnell an/aus zu machen.
  Hinweis: Ein Haken direkt in der Garage braucht ein eigenes UI-Element in der
  Gameface-Oberfläche. Das ist deutlich aufwendiger als ein Eintrag im
  Einstellungsmenü, eventuell nur über ein kleines eigenes Fenster/Overlay lösbar.
- Ablauf: Zugführerin meldet sich bereit (oder ist es schon) -> Mod beobachtet
  den Zug -> sobald alle belegten Slots bereit sind -> Gefecht starten.

**Offen:**
- Soll ich selbst auch automatisch bereit gehen, oder startet es erst, wenn ich
  manuell bereit bin? (Vorschlag: erst, wenn ich bereit bin, damit nichts
  ungewollt losgeht.)
- Kurze Verzögerung/Abbruchmöglichkeit vor dem Start (z. B. 1–2 s mit Hinweis)?
- Was, wenn jemand im Zug das Fahrzeug wechselt oder kurz „Nicht bereit“ geht?
- Haken in der Garage pro Sitzung oder dauerhaft gespeichert?
