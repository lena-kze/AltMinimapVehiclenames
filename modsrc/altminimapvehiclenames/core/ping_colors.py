# AltMinimapVehiclenames - Zug-Pings in Blau (Minimap-Marker + Beacon in der Spielwelt)
#
# Ablauf:
#   Ein Klick auf die Minimap erzeugt den Chat-Befehl ATTENTION_TO_POSITION.
#   Der Client meldet den neuen Ping ueber feedback.onStaticMarkerAdded an
#   zwei Plugins:
#     - minimap.plugins.AreaStaticMarkerPlugin   -> Flash-Symbol MarkAttentionEntryUI
#     - markers2d.plugins.AreaStaticMarkerPlugin -> Flash-Symbol AttentionMarkerUI
#   Beide Handler bekommen die creatorID (Fahrzeug-ID des Absenders).
#   ArenaDataProvider.isSquadMan(creatorID) ist nur wahr, wenn der Absender
#   im EIGENEN Zug ist (gleiches Team, gleiche prebattleID, Zug-Flag). Das gilt
#   auch fuer die eigenen Pings - aber nur, solange man selbst im Zug spielt.
#   Solo ist der Spieler kein Zugmitglied, dann wird nichts eingefaerbt.
#   Pings aller anderen Spieler bleiben unveraendert (Original-Gelb).
#
#   Die blaue Variante steckt fertig in den mitgelieferten SWFs
#   (tools/build_ping_swfs.py): Beide Symbole haben ein zweites Bild mit
#   denselben Grafik-Objekten plus festem Farbfilter. ActionScript ist
#   unveraendert. Hier wird nur mit der eingebauten Flash-Methode gotoAndStop
#   das Bild gewaehlt. WICHTIG: Jeder Attention-Ping muss gestoppt werden
#   (auch die gelben), sonst wuerde die Zeitleiste zwischen beiden Bildern
#   wechseln. Der Patch ist deshalb immer aktiv, auch bei ausgeschaltetem
#   Feature oder ausgeschalteter Mod.

import logging

from PlayerEvents import g_playerEvents

from altminimapvehiclenames.settings.config_param import g_configParams

_logger = logging.getLogger(__name__)

_TAG = '[AltMinimapVehiclenames] '

_FLASH_METHOD = 'gotoAndStop'
NORMAL_FRAME = 1
SQUAD_FRAME = 2

# Nur fuer Test-Builds auf True setzen: eigene Pings werden dann auch solo blau.
TEST_OWN_PINGS_BLUE = False

_MinimapPlugin = None
_MarkersPlugin = None
_orig_minimapAdd = None
_orig_markersAdd = None
_PATCHED = False


# ---------------------------------------------------------------------------
# Auswahl der Farbe je Ping
# ---------------------------------------------------------------------------
def _isAttentionPing(locationMarkerSubtype):
    try:
        from chat_commands_consts import LocationMarkerSubType
        return locationMarkerSubtype == LocationMarkerSubType.ATTENTION_TO_MARKER_SUBTYPE
    except Exception:
        _logger.exception('%s LocationMarkerSubType nicht verfuegbar', _TAG)
        return False


def _arenaDP(plugin):
    try:
        provider = getattr(plugin, 'sessionProvider', None)
        if provider is None:
            return None
        return provider.getArenaDP()
    except Exception:
        _logger.exception('%s ArenaDataProvider nicht verfuegbar', _TAG)
        return None


def _isOwnSquadMember(arenaDP, vehicleID):
    if arenaDP is None or not vehicleID:
        return False
    try:
        if TEST_OWN_PINGS_BLUE and vehicleID == arenaDP.getPlayerVehicleID():
            return True
        return bool(arenaDP.isSquadMan(vehicleID))
    except Exception:
        _logger.exception('%s Zugzugehoerigkeit nicht ermittelbar', _TAG)
        return False


def pingFrameFor(arenaDP, creatorID, locationMarkerSubtype):
    """Bild fuer einen Ping: SQUAD_FRAME, NORMAL_FRAME oder None (kein Attention-Ping).

    Blau wird nur ein Attention-Ping (Linksklick auf die Minimap) eines
    Mitglieds des eigenen Zuges, einschliesslich der eigenen Pings. Ohne Zug
    liefert isSquadMan auch fuer das eigene Fahrzeug False.
    """
    if not _isAttentionPing(locationMarkerSubtype):
        return None
    if not g_configParams.enabled() or not g_configParams.squadPingColorEnabled():
        return NORMAL_FRAME
    if not _isOwnSquadMember(arenaDP, creatorID):
        return NORMAL_FRAME
    return SQUAD_FRAME


# ---------------------------------------------------------------------------
# Patches
# ---------------------------------------------------------------------------
def _patched_minimapAdd(self, areaID, creatorID, position, locationMarkerSubtype, markerText='', numberOfReplies=0, isTargetForPlayer=False):
    _orig_minimapAdd(self, areaID, creatorID, position, locationMarkerSubtype, markerText, numberOfReplies, isTargetForPlayer)
    try:
        frame = pingFrameFor(_arenaDP(self), creatorID, locationMarkerSubtype)
        entries = getattr(self, '_entries', None)
        if frame is None or not entries or areaID not in entries:
            return
        self._invoke(entries[areaID].getID(), _FLASH_METHOD, frame)
    except Exception:
        _logger.exception('%s Fehler beim Umschalten des Minimap-Pings', _TAG)


def _patched_markersAdd(self, areaID, creatorID, position, locationMarkerSubtype, markerText='', numberOfReplies=0, isTargetForPlayer=False):
    _orig_markersAdd(self, areaID, creatorID, position, locationMarkerSubtype, markerText, numberOfReplies, isTargetForPlayer)
    try:
        frame = pingFrameFor(_arenaDP(self), creatorID, locationMarkerSubtype)
        markers = getattr(self, '_markers', None)
        if frame is None or not markers or areaID not in markers:
            return
        self._invokeMarker(markers[areaID].getMarkerID(), _FLASH_METHOD, frame)
    except Exception:
        _logger.exception('%s Fehler beim Umschalten des Ping-Beacons', _TAG)


def _importPlugins():
    global _MinimapPlugin, _MarkersPlugin
    if _MinimapPlugin is None:
        from gui.Scaleform.daapi.view.battle.shared.minimap.plugins import AreaStaticMarkerPlugin as minimapPlugin
        _MinimapPlugin = minimapPlugin
    if _MarkersPlugin is None:
        from gui.Scaleform.daapi.view.battle.shared.markers2d.plugins import AreaStaticMarkerPlugin as markersPlugin
        _MarkersPlugin = markersPlugin
    return _MinimapPlugin, _MarkersPlugin


def applyPatch():
    global _orig_minimapAdd, _orig_markersAdd, _PATCHED
    if _PATCHED:
        return
    minimapCls, markersCls = _importPlugins()
    _orig_minimapAdd = minimapCls._AreaStaticMarkerPlugin__addStaticMarker
    _orig_markersAdd = markersCls._AreaStaticMarkerPlugin__onStaticMarkerAdded
    minimapCls._AreaStaticMarkerPlugin__addStaticMarker = _patched_minimapAdd
    markersCls._AreaStaticMarkerPlugin__onStaticMarkerAdded = _patched_markersAdd
    _PATCHED = True
    _logger.info(_TAG + 'Zug-Pings aktiv.')


def removePatch():
    global _orig_minimapAdd, _orig_markersAdd, _PATCHED
    if not _PATCHED:
        return
    minimapCls, markersCls = _importPlugins()
    if _orig_minimapAdd is not None:
        minimapCls._AreaStaticMarkerPlugin__addStaticMarker = _orig_minimapAdd
        _orig_minimapAdd = None
    if _orig_markersAdd is not None:
        markersCls._AreaStaticMarkerPlugin__onStaticMarkerAdded = _orig_markersAdd
        _orig_markersAdd = None
    _PATCHED = False
    _logger.info(_TAG + 'Zug-Pings entfernt.')


def _onBattleEnter():
    try:
        applyPatch()
    except Exception:
        _logger.exception('%s Ping-Farben konnten nicht aktiviert werden', _TAG)


def init():
    # Der Patch bleibt bis fini() bestehen (nicht beim Kampfende entfernen):
    # Die Plugins melden in stop() genau den Handler ab, den sie in start()
    # registriert haben. Ein zwischendurch entfernter Patch wuerde dazu fuehren,
    # dass alte Handler am Feedback-Event haengen bleiben.
    g_playerEvents.onAvatarBecomePlayer += _onBattleEnter


def fini():
    removePatch()
    g_playerEvents.onAvatarBecomePlayer -= _onBattleEnter
