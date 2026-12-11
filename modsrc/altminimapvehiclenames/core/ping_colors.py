# AltMinimapVehiclenames - Ping-Farben (Minimap-Marker + Beacon in der Spielwelt)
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
#   Die Farbe selbst ist in den Flash-Grafiken eingebacken (oranger Glow mit
#   weissem Kern). Die Spieldateien bleiben unangetastet: Die .wotmod bringt
#   eigene Kopien von minimapEntriesLibrary.swf und battleStaticMarkers.swf
#   mit, die der Client beim Laden der Mod statt der Originale verwendet.
#   Sie ergaenzen beide Symbole nur um die Methode
#   setPingColorMatrix(Array), die einen ColorMatrixFilter setzt. Die Matrix
#   wird hier berechnet: Das Original-Orange wird exakt auf die Zielfarbe
#   abgebildet, Weiss bleibt Weiss (Kern, Spielername), Schwarz bleibt Schwarz.

import logging

from PlayerEvents import g_playerEvents

from altminimapvehiclenames.settings.config_param import g_configParams

_logger = logging.getLogger(__name__)

_TAG = '[AltMinimapVehiclenames] '

# Gemessene Grundfarbe des orangen Glows in beiden Flash-Symbolen (RGB 0..255).
BASE_PING_COLOR = (224, 118, 10)

_FLASH_METHOD = 'setPingColorMatrix'

# Vorerst abgeschaltet: Die mit FFDec neu kompilierten Flash-Dateien liessen
# den Client im Gefecht abstuerzen (Access Violation ca. 30 s nach Kampfstart).
# Erst wieder einschalten, wenn die SWFs sicher funktionieren.
FEATURE_AVAILABLE = False

_MinimapPlugin = None
_MarkersPlugin = None
_orig_minimapAdd = None
_orig_markersAdd = None
_PATCHED = False
_matrixCache = {}


# ---------------------------------------------------------------------------
# Farbmatrix
# ---------------------------------------------------------------------------
def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _columns(c0, c1, c2):
    return [[c0[0], c1[0], c2[0]],
            [c0[1], c1[1], c2[1]],
            [c0[2], c1[2], c2[2]]]


def _det3(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def _inv3(m):
    det = _det3(m)
    if abs(det) < 1e-9:
        raise ValueError('Matrix nicht invertierbar')
    inv = [[0.0] * 3 for _ in range(3)]
    inv[0][0] = (m[1][1] * m[2][2] - m[1][2] * m[2][1]) / det
    inv[0][1] = (m[0][2] * m[2][1] - m[0][1] * m[2][2]) / det
    inv[0][2] = (m[0][1] * m[1][2] - m[0][2] * m[1][1]) / det
    inv[1][0] = (m[1][2] * m[2][0] - m[1][0] * m[2][2]) / det
    inv[1][1] = (m[0][0] * m[2][2] - m[0][2] * m[2][0]) / det
    inv[1][2] = (m[0][2] * m[1][0] - m[0][0] * m[1][2]) / det
    inv[2][0] = (m[1][0] * m[2][1] - m[1][1] * m[2][0]) / det
    inv[2][1] = (m[0][1] * m[2][0] - m[0][0] * m[2][1]) / det
    inv[2][2] = (m[0][0] * m[1][1] - m[0][1] * m[1][0]) / det
    return inv


def _mul3(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


def _normalize(color):
    return tuple(max(0.0, min(255.0, float(channel))) / 255.0 for channel in color)


def buildPingColorMatrix(targetColor, sourceColor=BASE_PING_COLOR):
    """Liefert die 20 Werte fuer einen Flash-ColorMatrixFilter.

    Lineare Abbildung mit drei Bedingungen:
      Weiss          -> Weiss         (heller Kern und Texte bleiben hell)
      Quellfarbe     -> Zielfarbe     (oranger Glow wird zur Wunschfarbe)
      Weiss x Quelle -> Weiss x Ziel  (Farbebene dreht mit, Graustufen bleiben)
    """
    white = (1.0, 1.0, 1.0)
    source = _normalize(sourceColor)
    target = _normalize(targetColor)
    sourceBasis = _columns(white, source, _cross(white, source))
    targetBasis = _columns(white, target, _cross(white, target))
    m = _mul3(targetBasis, _inv3(sourceBasis))
    result = []
    for row in m:
        result.extend([round(value, 5) for value in row])
        result.extend([0.0, 0.0])
    result.extend([0.0, 0.0, 0.0, 1.0, 0.0])
    return result


def _matrixFor(color):
    key = tuple(int(channel) for channel in color)
    matrix = _matrixCache.get(key)
    if matrix is None:
        matrix = buildPingColorMatrix(key)
        _matrixCache[key] = matrix
    return matrix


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
    provider = getattr(plugin, 'sessionProvider', None)
    if provider is None:
        return None
    return provider.getArenaDP()


def _isOwnSquadMember(arenaDP, vehicleID):
    if arenaDP is None or not vehicleID:
        return False
    try:
        return bool(arenaDP.isSquadMan(vehicleID))
    except Exception:
        _logger.exception('%s Zugzugehoerigkeit nicht ermittelbar', _TAG)
        return False


def pingColorMatrixFor(arenaDP, creatorID, locationMarkerSubtype):
    """Farbmatrix fuer einen Ping oder None (Originalfarbe behalten).

    Eingefaerbt wird nur ein Attention-Ping (Linksklick auf die Minimap) eines
    Mitglieds des eigenen Zuges, einschliesslich der eigenen Pings. Ohne Zug
    liefert isSquadMan auch fuer das eigene Fahrzeug False.
    """
    if not g_configParams.enabled():
        return None
    if not g_configParams.squadPingColorEnabled():
        return None
    if not _isAttentionPing(locationMarkerSubtype):
        return None
    if not _isOwnSquadMember(arenaDP, creatorID):
        return None
    return _matrixFor(g_configParams.squadPingColor())


# ---------------------------------------------------------------------------
# Patches
# ---------------------------------------------------------------------------
def _patched_minimapAdd(self, areaID, creatorID, position, locationMarkerSubtype, markerText='', numberOfReplies=0, isTargetForPlayer=False):
    _orig_minimapAdd(self, areaID, creatorID, position, locationMarkerSubtype, markerText, numberOfReplies, isTargetForPlayer)
    try:
        matrix = pingColorMatrixFor(_arenaDP(self), creatorID, locationMarkerSubtype)
        entries = getattr(self, '_entries', None)
        if matrix is None or not entries or areaID not in entries:
            return
        self._invoke(entries[areaID].getID(), _FLASH_METHOD, matrix)
    except Exception:
        _logger.exception('%s Fehler beim Einfaerben des Minimap-Pings', _TAG)


def _patched_markersAdd(self, areaID, creatorID, position, locationMarkerSubtype, markerText='', numberOfReplies=0, isTargetForPlayer=False):
    _orig_markersAdd(self, areaID, creatorID, position, locationMarkerSubtype, markerText, numberOfReplies, isTargetForPlayer)
    try:
        matrix = pingColorMatrixFor(_arenaDP(self), creatorID, locationMarkerSubtype)
        markers = getattr(self, '_markers', None)
        if matrix is None or not markers or areaID not in markers:
            return
        self._invokeMarker(markers[areaID].getMarkerID(), _FLASH_METHOD, matrix)
    except Exception:
        _logger.exception('%s Fehler beim Einfaerben des Ping-Beacons', _TAG)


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
    _logger.info(_TAG + 'Ping-Farben aktiv.')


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
    _logger.info(_TAG + 'Ping-Farben entfernt.')


def _onBattleEnter():
    try:
        applyPatch()
    except Exception:
        _logger.exception('%s Ping-Farben konnten nicht aktiviert werden', _TAG)


def init():
    if not FEATURE_AVAILABLE:
        return
    # Der Patch bleibt bis fini() bestehen (nicht beim Kampfende entfernen):
    # Die Plugins melden in stop() genau den Handler ab, den sie in start()
    # registriert haben. Ein zwischendurch entfernter Patch wuerde dazu fuehren,
    # dass alte Handler am Feedback-Event haengen bleiben.
    g_playerEvents.onAvatarBecomePlayer += _onBattleEnter


def fini():
    removePatch()
    g_playerEvents.onAvatarBecomePlayer -= _onBattleEnter
