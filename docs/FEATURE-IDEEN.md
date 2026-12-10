# Feature-Ideen

Gesammelte Ideen für den Minimap-Mod, die noch umgesetzt werden sollen.

## Minimap-Pings anders färben (notiert am 10.12.2026)

**Status:** umgesetzt in 1.3.0 (10.12.2026), im Spiel noch nicht getestet. Details siehe Abschnitt
"Umsetzung" unten. Vorschau: `docs/ping-farben-vorschau.png`.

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

### Umsetzung (1.3.0)

**Wo die Pings entstehen (Client 2.4.2.1):**
- Linksklick auf die Minimap sendet `ATTENTION_TO_POSITION`. Der Client meldet jeden Ping über
  `feedback.onStaticMarkerAdded(areaID, creatorID, ...)` an zwei Plugins:
  - Minimap: `minimap/plugins.py` → `AreaStaticMarkerPlugin.__addStaticMarker` → Flash-Symbol
    `MarkAttentionEntryUI` (in `gui/flash/minimapEntriesLibrary.swf`)
  - Spielwelt: `markers2d/plugins.py` → `AreaStaticMarkerPlugin.__onStaticMarkerAdded` → Flash-Symbol
    `AttentionMarkerUI` (in `gui/flash/battleStaticMarkers.swf`, mit Lichtstreifen `locationLineElement`)
- `creatorID` ist die Fahrzeug-ID des Absenders. `arenaDP.isSquadMan(creatorID)` ist nur wahr, wenn der
  Absender im **eigenen** Zug ist (auch für die eigenen Pings, aber nur, solange man selbst im Zug spielt).

**Regel (Wunsch vom 10.12.2026):** Nur Pings des eigenen Zuges werden eingefärbt, deine eigenen
eingeschlossen. Alle anderen Spieler, auch fremde Züge, bleiben im normalen Gelb. Solo wird nichts eingefärbt.

**Farbe:** Beide Grafiken haben einen orangen Glow (gemessen ca. `#E0760A`) mit weißem Kern. Statt neue
Texturen zu malen, bekommen beide Flash-Klassen die Methode `setPingColorMatrix(Array)`, die einen
`ColorMatrixFilter` setzt. Python berechnet die Matrix (`core/ping_colors.py`) so, dass das Original-Orange
exakt die Wunschfarbe wird und Weiß weiß bleibt (Kern, Spielername). Dadurch funktioniert jede Farbe aus
dem Farbwähler.

**Einstellungen (Garage, ModsSettingsAPI, Abschnitt "Ping-Farbe im Zug"):**
- "Zug-Pings einfärben" (an/aus, Standard an)
- "Farbe der Zug-Pings" (Farbwähler, Standard `#2EC4FF`)
- Gilt für Minimap und Spielwelt. Änderungen gelten ab dem nächsten Ping, also auch mitten im Gefecht.

**Alles steckt in der Mod:** Die Spieldateien (`res/packages/*.pkg`) werden nicht verändert. Die .wotmod
bringt eigene Kopien der zwei SWFs mit, die der Client beim Laden der Mod statt der Originale nutzt.
Mod entfernen = Originalzustand.

**Dateien:**
- `modsrc/altminimapvehiclenames/core/ping_colors.py`: Patch + Farbmatrix
- `src/flash_patches/*.as`: die beiden geänderten AS3-Klassen
- `modsrc/res/gui/flash/*.swf`: gepatchte SWFs (werden mit in die .wotmod gepackt)
- `tools/patch_ping_swfs.ps1`: erzeugt die SWFs nach einem WoT-Update neu (FFDec nötig)
- `tools/test_ping_colors.py`: Tests

**Wichtig nach WoT-Updates:** Die mitgelieferten SWFs ersetzen die Originale des Clients. Nach einem
Client-Update `tools\patch_ping_swfs.ps1` ausführen und neu bauen, sonst können veraltete SWFs mitkommen.

**Noch im Spiel zu prüfen:**
- Werden beide Marker eingefärbt (Minimap-Dreieck und Beacon mit Lichtstreifen)?
- Im Zug: Sind deine Pings und die deiner Zugmitglieder blau, alle anderen gelb? Solo: alles gelb?
- Bleibt der Ping beim Antworten (Reply) und am Bildschirmrand (Off-Screen) korrekt?
- `python.log`: `[AltMinimapVehiclenames] Ping-Farben aktiv.` beim Kampfstart.
