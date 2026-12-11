"""
Tests fuer die Ping-Farben (Python 3, simulierte Engine-API).

Prueft:
  - Farbmatrix: Original-Orange -> Zielfarbe, Weiss bleibt Weiss
  - Nur Pings des eigenen Zuges (inkl. eigener) werden eingefaerbt
  - Solo und fremde Spieler/Zuege bleiben unveraendert
  - Feature-Schalter und globales "enabled"
  - Nur Attention-Pings werden eingefaerbt
  - Patch setzen/entfernen inkl. name mangling
"""
import sys
import types as _t

SRC = "modsrc/altminimapvehiclenames/core/ping_colors.py"

fails = []


def check(name, cond):
    print("[%s] %s" % ("OK " if cond else "FEHLER", name))
    if not cond:
        fails.append(name)


class _Handlers(object):
    def __init__(self):
        self._handlers = []

    def __iadd__(self, handler):
        self._handlers.append(handler)
        return self

    def __isub__(self, handler):
        self._handlers.remove(handler)
        return self


g_playerEvents = _t.SimpleNamespace(onAvatarBecomePlayer=_Handlers(), onAvatarBecomeNonPlayer=_Handlers())
_pe = _t.ModuleType("PlayerEvents")
_pe.g_playerEvents = g_playerEvents
sys.modules["PlayerEvents"] = _pe


class _FakeParam(object):
    def __init__(self, value, disabledValue=None):
        self.value = value
        self.disabledValue = disabledValue if disabledValue is not None else value

    def __call__(self):
        if not g_configParams.enabled.value:
            return self.disabledValue
        return self.value


def _params():
    return _t.SimpleNamespace(
        enabled=_FakeParam(True, disabledValue=False),
        squadPingColorEnabled=_FakeParam(True, disabledValue=False),
    )


g_configParams = _params()

for name in ("altminimapvehiclenames", "altminimapvehiclenames.settings", "gui", "gui.battle_control",
             "gui.Scaleform", "gui.Scaleform.daapi", "gui.Scaleform.daapi.view", "gui.Scaleform.daapi.view.battle",
             "gui.Scaleform.daapi.view.battle.shared", "gui.Scaleform.daapi.view.battle.shared.minimap",
             "gui.Scaleform.daapi.view.battle.shared.markers2d"):
    mod = _t.ModuleType(name)
    mod.__path__ = []
    sys.modules[name] = mod

_cp = _t.ModuleType("altminimapvehiclenames.settings.config_param")
_cp.g_configParams = g_configParams
sys.modules["altminimapvehiclenames.settings.config_param"] = _cp

OWN_VEHICLE_ID = 7
ATTENTION = "attentionToSubtype"
GOING_TO = "goingToSubtype"

_cc = _t.ModuleType("chat_commands_consts")
_cc.LocationMarkerSubType = _t.SimpleNamespace(ATTENTION_TO_MARKER_SUBTYPE=ATTENTION,
                                               GOING_TO_MARKER_SUBTYPE=GOING_TO)
sys.modules["chat_commands_consts"] = _cc

SQUAD_MATE_ID = 8
OTHER_ALLY_ID = 99
FOREIGN_SQUAD_ID = 50


class FakeArenaDP(object):
    """isSquadMan wie im Client: nur der EIGENE Zug, und nur wenn man im Zug ist."""

    def __init__(self, ownSquad):
        self.ownSquad = set(ownSquad)

    def isSquadMan(self, vehicleID):
        return vehicleID in self.ownSquad

    def getPlayerVehicleID(self):
        return OWN_VEHICLE_ID


ARENA = {"dp": FakeArenaDP([OWN_VEHICLE_ID, SQUAD_MATE_ID])}


class FakeSessionProvider(object):
    def getArenaDP(self):
        return ARENA["dp"]


class _Entry(object):
    def __init__(self, entryID):
        self._id = entryID

    def getID(self):
        return self._id


class _Marker(object):
    def __init__(self, markerID):
        self._id = markerID

    def getMarkerID(self):
        return self._id


class MinimapPlugin(object):
    sessionProvider = FakeSessionProvider()

    def __init__(self):
        self._entries = {}
        self.invoked = []

    def _invoke(self, entryID, name, *args):
        self.invoked.append((entryID, name, args))

    def __addStaticMarker(self, areaID, creatorID, position, locationMarkerSubtype, markerText='', numberOfReplies=0, isTargetForPlayer=False):
        self._entries[areaID] = _Entry(1000 + areaID)

    def onStaticMarkerAdded(self, *args):
        # wie der echte Client: Aufruf ueber den gemangelten Namen
        self.__addStaticMarker(*args)


class MarkersPlugin(object):
    sessionProvider = FakeSessionProvider()

    def __init__(self):
        self._markers = {}
        self.invoked = []

    def _invokeMarker(self, markerID, name, *args):
        self.invoked.append((markerID, name, args))

    def __onStaticMarkerAdded(self, areaID, creatorID, position, locationMarkerSubtype, markerText='', numberOfReplies=0, isTargetForPlayer=False):
        self._markers[areaID] = _Marker(2000 + areaID)

    def onStaticMarkerAdded(self, *args):
        self.__onStaticMarkerAdded(*args)


MinimapPlugin.__name__ = "AreaStaticMarkerPlugin"
MarkersPlugin.__name__ = "AreaStaticMarkerPlugin"
# Gemangelte Namen auf "AreaStaticMarkerPlugin" umbiegen, wie im echten Client.
MinimapPlugin._AreaStaticMarkerPlugin__addStaticMarker = MinimapPlugin._MinimapPlugin__addStaticMarker
MarkersPlugin._AreaStaticMarkerPlugin__onStaticMarkerAdded = MarkersPlugin._MarkersPlugin__onStaticMarkerAdded
MinimapPlugin.onStaticMarkerAdded = lambda self, *a: self._AreaStaticMarkerPlugin__addStaticMarker(*a)
MarkersPlugin.onStaticMarkerAdded = lambda self, *a: self._AreaStaticMarkerPlugin__onStaticMarkerAdded(*a)

sys.modules["gui.Scaleform.daapi.view.battle.shared.minimap.plugins"] = _t.SimpleNamespace(AreaStaticMarkerPlugin=MinimapPlugin)
sys.modules["gui.Scaleform.daapi.view.battle.shared.markers2d.plugins"] = _t.SimpleNamespace(AreaStaticMarkerPlugin=MarkersPlugin)

ns = {"__name__": "ping_colors_under_test"}
exec(compile(open(SRC, encoding="utf-8").read(), SRC, "exec"), ns)
check("Bild-Umschaltung: gelb = 1, Zug = 2", ns["NORMAL_FRAME"] == 1 and ns["SQUAD_FRAME"] == 2)
check("Nur eingebaute Flash-Methode", ns["_FLASH_METHOD"] == "gotoAndStop")

# --- Patch + Auswahl je Ping ------------------------------------------------------
orig_mm = MinimapPlugin._AreaStaticMarkerPlugin__addStaticMarker
orig_mk = MarkersPlugin._AreaStaticMarkerPlugin__onStaticMarkerAdded
ns["applyPatch"]()
check("Minimap-Handler gepatcht", MinimapPlugin._AreaStaticMarkerPlugin__addStaticMarker is not orig_mm)
check("3D-Handler gepatcht", MarkersPlugin._AreaStaticMarkerPlugin__onStaticMarkerAdded is not orig_mk)



def ping(areaID, creatorID, subtype=ATTENTION):
    mm, mk = MinimapPlugin(), MarkersPlugin()
    mm.onStaticMarkerAdded(areaID, creatorID, (0, 0, 0), subtype, '', 0, False)
    mk.onStaticMarkerAdded(areaID, creatorID, (0, 0, 0), subtype, '', 0, False)
    return mm, mk


def frames(mm, mk, areaID, frame):
    return (mm.invoked == [(1000 + areaID, "gotoAndStop", (frame,))]
            and mk.invoked == [(2000 + areaID, "gotoAndStop", (frame,))])


mm, mk = ping(1, OWN_VEHICLE_ID)
check("Im Zug: eigener Ping blau (Minimap + Spielwelt)", frames(mm, mk, 1, 2))

mm, mk = ping(2, SQUAD_MATE_ID)
check("Ping eines Zugmitglieds blau", frames(mm, mk, 2, 2))

mm, mk = ping(3, OTHER_ALLY_ID)
check("Normaler Verbuendeter: gelb und gestoppt", frames(mm, mk, 3, 1))
check("Original-Handler laeuft trotzdem", 3 in mm._entries and 3 in mk._markers)

mm, mk = ping(4, FOREIGN_SQUAD_ID)
check("Fremder Zug: gelb", frames(mm, mk, 4, 1))

ARENA["dp"] = FakeArenaDP([])
mm, mk = ping(5, OWN_VEHICLE_ID)
check("Solo: eigener Ping gelb", frames(mm, mk, 5, 1))
ARENA["dp"] = None
mm, mk = ping(6, OWN_VEHICLE_ID)
check("Ohne ArenaDP: gelb, kein Absturz", frames(mm, mk, 6, 1) and 6 in mm._entries)
ARENA["dp"] = FakeArenaDP([OWN_VEHICLE_ID, SQUAD_MATE_ID])

mm, mk = ping(7, OWN_VEHICLE_ID, GOING_TO)
check("Andere Ping-Arten (Rechtsklick) werden nicht angefasst", mm.invoked == [] and mk.invoked == [])

g_configParams.squadPingColorEnabled.value = False
mm, mk = ping(8, SQUAD_MATE_ID)
check("Feature aus: Zug-Pings gelb, aber gestoppt", frames(mm, mk, 8, 1))
g_configParams.squadPingColorEnabled.value = True

g_configParams.enabled.value = False
mm, mk = ping(9, OWN_VEHICLE_ID)
check("Mod global aus: gelb, aber gestoppt", frames(mm, mk, 9, 1))
g_configParams.enabled.value = True

_savedDP = FakeSessionProvider.getArenaDP
def _boom(self):
    raise RuntimeError("kaputt")
FakeSessionProvider.getArenaDP = _boom
mm, mk = ping(10, OWN_VEHICLE_ID)
check("Fehler im ArenaDP: Ping trotzdem gestoppt (kein Flackern)", frames(mm, mk, 10, 1))
FakeSessionProvider.getArenaDP = _savedDP

check("Test-Schalter ist im Release aus", ns["TEST_OWN_PINGS_BLUE"] is False)
ns["TEST_OWN_PINGS_BLUE"] = True
ARENA["dp"] = FakeArenaDP([])
mm, mk = ping(11, OWN_VEHICLE_ID)
check("Test-Build: eigener Solo-Ping blau", frames(mm, mk, 11, 2))
mm, mk = ping(12, OTHER_ALLY_ID)
check("Test-Build: andere bleiben gelb", frames(mm, mk, 12, 1))
ns["TEST_OWN_PINGS_BLUE"] = False
ARENA["dp"] = FakeArenaDP([OWN_VEHICLE_ID, SQUAD_MATE_ID])

ns["removePatch"]()
check("Minimap-Handler wiederhergestellt", MinimapPlugin._AreaStaticMarkerPlugin__addStaticMarker is orig_mm)
check("3D-Handler wiederhergestellt", MarkersPlugin._AreaStaticMarkerPlugin__onStaticMarkerAdded is orig_mk)

ns["init"]()
check("init registriert nur den Kampfstart (Patch bleibt ueber Gefechte bestehen)",
      len(g_playerEvents.onAvatarBecomePlayer._handlers) == 1 and not g_playerEvents.onAvatarBecomeNonPlayer._handlers)
ns["fini"]()
check("fini meldet sich ab", not g_playerEvents.onAvatarBecomePlayer._handlers)

print("")
if fails:
    print("FEHLGESCHLAGEN: %d" % len(fails))
    sys.exit(1)
print("Alle Tests bestanden.")
