"""
Tests fuer den "Bereit"-Button in der Garage (Python 3, simulierte Engine-API).

Prueft:
  - Zugfuehrer, nicht bereit, Sperre COMMANDER_VEHICLE_NOT_SELECTED -> "Bereit"
    (playerCreator False, actionEnabled True)
  - Klick ruft nur togglePlayerReadyAction, startet kein Gefecht
  - Nach "bereit": Original ("Gefecht!") bleibt unveraendert
  - Zugmitglied, ohne Zug, andere Sperren, Warteschlange: unveraendert
  - Fahrzeug nicht bereit / Abklingzeit / Header gesperrt -> Button grau
  - Einstellung aus und Mod global aus -> Original
  - Patch setzen/entfernen inkl. name mangling
  - Ein Klick (bereit + Gefecht) und Auto-Start, wenn alle bereit sind
"""
import sys
import types as _t

SRC = "modsrc/altminimapvehiclenames/core/ready_button.py"

fails = []


def check(name, cond):
    print("[%s] %s" % ("OK " if cond else "FEHLER", name))
    if not cond:
        fails.append(name)


class _FakeParam(object):
    def __init__(self, value, disabledValue=None):
        self.value = value
        self.disabledValue = disabledValue if disabledValue is not None else value

    def __call__(self):
        if not g_configParams.enabled.value:
            return self.disabledValue
        return self.value


g_configParams = _t.SimpleNamespace(enabled=_FakeParam(True, disabledValue=False),
                                    squadReadyButton=_FakeParam(True, disabledValue=False),
                                    squadReadyOneClick=_FakeParam(False, disabledValue=False),
                                    squadAutoStart=_FakeParam(False, disabledValue=False))


def _module(name, **attrs):
    mod = _t.ModuleType(name)
    mod.__path__ = []
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod


for name in ("altminimapvehiclenames", "altminimapvehiclenames.settings", "gui", "gui.prb_control",
             "gui.impl", "gui.impl.lobby", "gui.impl.lobby.page", "skeletons", "skeletons.gui"):
    _module(name)
_module("altminimapvehiclenames.settings.config_param", g_configParams=g_configParams)

NOT_SELECTED = "commanderVehicleNotSelected"
OTHER_RESTRICTION = "vehicleBroken"
SET_PLAYER_STATE = "setPlayerState"
_module("gui.prb_control.settings",
        UNIT_RESTRICTION=_t.SimpleNamespace(COMMANDER_VEHICLE_NOT_SELECTED=NOT_SELECTED),
        REQUEST_TYPE=_t.SimpleNamespace(SET_PLAYER_STATE=SET_PLAYER_STATE))


class IPlatoonController(object):
    pass


class FakePlatoonCtrl(object):
    def __init__(self):
        self.toggles = 0
        self.coolDown = False

    def isInCoolDown(self, rq):
        return self.coolDown and rq == SET_PLAYER_STATE

    def togglePlayerReadyAction(self):
        self.toggles += 1
        return "async-op"


PLATOON = FakePlatoonCtrl()
_module("skeletons.gui.game_control", IPlatoonController=IPlatoonController)
_module("helpers", dependency=_t.SimpleNamespace(instance=lambda iface: PLATOON))


def adisp_process(gen_func):
    def runner(*a, **kw):
        gen = gen_func(*a, **kw)
        for _ in gen:
            pass
    return runner


_module("adisp", adisp_process=adisp_process)

PENDING = []
_module("BigWorld", callback=lambda delay, fn: PENDING.append(fn))


def runPending():
    while PENDING:
        PENDING.pop(0)()


class Validation(object):
    def __init__(self, isValid, restriction=""):
        self.isValid = isValid
        self.restriction = restriction


class FakeEntity(object):
    def __init__(self):
        self.validation = Validation(False, NOT_SELECTED)
        self.inQueue = False
        self.vehiclesReady = True
        self.others = [(2, False), (3, False)]   # (dbID, bereit)
        self.dispatcher = None

    def getID(self):
        return 77

    def getUnitFullData(self, unitMgrID=None):
        me = _t.SimpleNamespace(dbID=1, isReady=self.dispatcher.isReady if self.dispatcher else False)
        slots = [_t.SimpleNamespace(player=me)]
        slots += [_t.SimpleNamespace(player=_t.SimpleNamespace(dbID=d, isReady=r)) for d, r in self.others]
        slots.append(_t.SimpleNamespace(player=None))
        return _t.SimpleNamespace(playerInfo=me, slotsIterator=iter(slots))

    def canPlayerDoAction(self):
        return self.validation

    def isInQueue(self):
        return self.inQueue

    def isVehiclesReadyToBattle(self):
        return self.vehiclesReady


class FakeDispatcher(object):
    def __init__(self):
        self.readySupported = True
        self.isCreator = True
        self.isReady = False

    def getFunctionalState(self):
        return _t.SimpleNamespace(isReadyActionSupported=lambda: self.readySupported)

    def getPlayerInfo(self):
        return _t.SimpleNamespace(isCreator=self.isCreator, isReady=self.isReady)


class FakeModel(object):
    ACTION_ENABLED = "actionEnabled"
    PLAYER_CREATOR = "playerCreator"
    PLAYER_READY = "playerReady"
    READINESS_AVAILABLE = "readinessAvailable"
    BATTLE_START_ACTION_TYPE = "battleStartAction"
    BATTLE_READY_ACTION_TYPE = "readyAction"
    BATTLE_EXIT_ACTION_TYPE = "battleExitAction"

    def __init__(self):
        self.states = {}

    def getStates(self):
        return self.states


class PrebattlePresenter(object):
    """Nachbau des Original-Verhaltens (__setStates/_onAction)."""

    def __init__(self):
        self.viewModel = FakeModel()
        self.prbEntity = FakeEntity()
        self.prbDispatcher = FakeDispatcher()
        self._PrebattlePresenter__enabled = True
        self.prbEntity.dispatcher = self.prbDispatcher
        self.battleStarts = 0
        self.autoStarts = 0

    def __startBattleHandler(self):
        self.autoStarts += 1

    def __setStates(self):
        p = self.prbDispatcher.getPlayerInfo()
        self.viewModel.getStates().update({
            FakeModel.ACTION_ENABLED: self.prbEntity.canPlayerDoAction().isValid,
            FakeModel.PLAYER_CREATOR: p.isCreator,
            FakeModel.PLAYER_READY: p.isReady,
            FakeModel.READINESS_AVAILABLE: self.prbDispatcher.getFunctionalState().isReadyActionSupported()})

    def _onAction(self, event):
        if event.get("action") in (FakeModel.BATTLE_START_ACTION_TYPE, FakeModel.BATTLE_READY_ACTION_TYPE):
            self.battleStarts += 1

    def refresh(self):
        self.__setStates()


_module("gui.impl.lobby.page.prebattle_presenter", PrebattlePresenter=PrebattlePresenter)

ns = {"__name__": "ready_button_under_test"}
exec(compile(open(SRC, encoding="utf-8").read(), SRC, "exec"), ns)

orig_set = PrebattlePresenter._PrebattlePresenter__setStates
orig_action = PrebattlePresenter._onAction
ns["init"]()
check("Patch: __setStates ersetzt", PrebattlePresenter._PrebattlePresenter__setStates is not orig_set)
check("Patch: _onAction ersetzt", PrebattlePresenter._onAction is not orig_action)


def states(p):
    p.refresh()
    return p.viewModel.states


# --- Zugfuehrer, nicht bereit -> "Bereit" ------------------------------------
p = PrebattlePresenter()
s = states(p)
check("Zugfuehrer nicht bereit: Button als Bereit (playerCreator False)", s["playerCreator"] is False)
check("Zugfuehrer nicht bereit: klickbar", s["actionEnabled"] is True)
check("Zugfuehrer nicht bereit: Text Bereit (playerReady False)", s["playerReady"] is False)
check("Zugfuehrer nicht bereit: readinessAvailable", s["readinessAvailable"] is True)

p._onAction({"action": "readyAction"})
check("Klick auf Bereit: nur bereit melden", PLATOON.toggles == 1)
check("Klick auf Bereit: kein Gefechtsstart", p.battleStarts == 0)

# --- danach bereit -> Original "Gefecht!" --------------------------------------
p.prbDispatcher.isReady = True
p.prbEntity.validation = Validation(True)
s = states(p)
check("Bereit: wieder Gefecht (playerCreator True)", s["playerCreator"] is True and s["actionEnabled"] is True)
p._onAction({"action": "battleStartAction"})
check("Bereit: Klick startet Gefecht wie im Original", p.battleStarts == 1 and PLATOON.toggles == 1)

# --- unveraendert ---------------------------------------------------------------
p = PrebattlePresenter()
p.prbDispatcher.isCreator = False
p.prbEntity.validation = Validation(True)
s = states(p)
check("Zugmitglied: Original", s["playerCreator"] is False and s["actionEnabled"] is True)
p._onAction({"action": "readyAction"})
check("Zugmitglied: Klick geht ans Original", p.battleStarts == 1 and PLATOON.toggles == 1)

p = PrebattlePresenter()
p.prbDispatcher.readySupported = False
p.prbEntity.validation = Validation(True)
s = states(p)
check("Ohne Zug: Original (Gefecht)", s["playerCreator"] is True and s["actionEnabled"] is True)

p = PrebattlePresenter()
p.prbEntity.validation = Validation(False, OTHER_RESTRICTION)
s = states(p)
check("Andere Sperre (z. B. Fahrzeug kaputt): grau wie im Original",
      s["playerCreator"] is True and s["actionEnabled"] is False)
p._onAction({"action": "battleStartAction"})
check("Andere Sperre: Klick geht ans Original", p.battleStarts == 1 and PLATOON.toggles == 1)

p = PrebattlePresenter()
p.prbEntity.inQueue = True
s = states(p)
check("In der Warteschlange: Original", s["playerCreator"] is True)

# --- Bereit-Button grau ---------------------------------------------------------
p = PrebattlePresenter()
p.prbEntity.vehiclesReady = False
s = states(p)
check("Fahrzeug nicht bereit: Bereit-Button grau", s["playerCreator"] is False and s["actionEnabled"] is False)

p = PrebattlePresenter()
PLATOON.coolDown = True
s = states(p)
check("Abklingzeit: Bereit-Button grau", s["actionEnabled"] is False)
PLATOON.coolDown = False

p = PrebattlePresenter()
p._PrebattlePresenter__enabled = False
s = states(p)
check("Header gesperrt: Bereit-Button grau", s["actionEnabled"] is False)

# --- Einstellungen --------------------------------------------------------------
g_configParams.squadReadyButton.value = False
p = PrebattlePresenter()
s = states(p)
check("Einstellung aus: Original (grau)", s["playerCreator"] is True and s["actionEnabled"] is False)
p._onAction({"action": "battleStartAction"})
check("Einstellung aus: Klick geht ans Original", p.battleStarts == 1 and PLATOON.toggles == 1)
g_configParams.squadReadyButton.value = True

g_configParams.enabled.value = False
p = PrebattlePresenter()
s = states(p)
check("Mod global aus: Original", s["playerCreator"] is True)
g_configParams.enabled.value = True

# --- Fehler im Original-Zustand werden abgefangen --------------------------------
p = PrebattlePresenter()
p.prbDispatcher = None
p.viewModel.states.clear()
try:
    ns["needsReadyButton"](p)
    ok = True
except Exception:
    ok = False
check("Ohne Dispatcher: kein Absturz", ok and ns["needsReadyButton"](p) is False)

# --- Ein Klick / Auto-Start ------------------------------------------------------
def squad(othersReady=(False, False), meReady=False):
    p = PrebattlePresenter()
    p.prbEntity.others = [(i + 2, r) for i, r in enumerate(othersReady)]
    p.prbDispatcher.isReady = meReady
    p.prbEntity.validation = Validation(True) if meReady else Validation(False, NOT_SELECTED)
    p.refresh()   # erster Blick
    runPending()
    return p


def setReady(p, meReady=None, others=None):
    if meReady is not None:
        p.prbDispatcher.isReady = meReady
        p.prbEntity.validation = Validation(True) if meReady else Validation(False, NOT_SELECTED)
    if others is not None:
        p.prbEntity.others = [(i + 2, r) for i, r in enumerate(others)]
    p.refresh()
    runPending()


# Ein Klick aus: alle anderen bereit, Klick -> nur bereit, kein Start
toggles = PLATOON.toggles
p = squad(othersReady=(True, True))
p._onAction({"action": "readyAction"})
setReady(p, meReady=True)
check("Ein Klick aus: nur bereit, kein Start", p.autoStarts == 0 and PLATOON.toggles == toggles + 1)

g_configParams.squadReadyOneClick.value = True
p = squad(othersReady=(True, True))
p._onAction({"action": "readyAction"})
check("Ein Klick: noch kein Start vor Server-Bestaetigung", p.autoStarts == 0)
setReady(p, meReady=True)
check("Ein Klick: nach Bestaetigung startet Gefecht", p.autoStarts == 1)
setReady(p)
check("Ein Klick: nur einmal gestartet", p.autoStarts == 1)

p = squad(othersReady=(True, False))
p._onAction({"action": "readyAction"})
setReady(p, meReady=True)
check("Ein Klick: ein Mitglied nicht bereit -> nur bereit", p.autoStarts == 0)
setReady(p, others=(True, True))
check("Ein Klick: spaeter alle bereit, ohne Auto-Start kein Start", p.autoStarts == 0)

p = squad(othersReady=(True, True))
p._onAction({"action": "readyAction"})
setReady(p, others=(True, False))
setReady(p, meReady=True)
check("Ein Klick: Mitglied geht vorher auf nicht bereit -> kein Start", p.autoStarts == 0)

p = squad(othersReady=(True,))
p._onAction({"action": "readyAction"})
setReady(p, meReady=True)
check("Ein Klick: 2er-Zug", p.autoStarts == 1)
g_configParams.squadReadyOneClick.value = False

# Auto-Start
g_configParams.squadAutoStart.value = True
p = squad(othersReady=(False, False), meReady=True)
setReady(p, others=(True, False))
check("Auto-Start: erst einer bereit -> kein Start", p.autoStarts == 0)
setReady(p, others=(True, True))
check("Auto-Start: alle bereit -> Start", p.autoStarts == 1)
p.prbEntity.inQueue = True
setReady(p)
p.prbEntity.inQueue = False
setReady(p)
check("Auto-Start: nach Abbruch der Suche kein neuer Start", p.autoStarts == 1)
setReady(p, others=(True, False))
setReady(p, others=(True, True))
check("Auto-Start: nach erneutem Bereit wieder Start", p.autoStarts == 2)

p = squad(othersReady=(True, True), meReady=True)
setReady(p)
check("Auto-Start: beim Oeffnen schon alle bereit -> nicht sofort", p.autoStarts == 0)

p = squad(othersReady=(True, True), meReady=False)
setReady(p, meReady=True)
check("Auto-Start: ich gehe zuletzt bereit -> Start", p.autoStarts == 1)

p = squad(othersReady=(False,), meReady=True)
p.prbEntity.inQueue = True
setReady(p, others=(True,))
check("Auto-Start: manuell gestartete Suche, keine Doppelung", p.autoStarts == 0)
p.prbEntity.inQueue = False
setReady(p)
check("Auto-Start: nach manueller Suche + Abbruch kein Start", p.autoStarts == 0)

p = squad(othersReady=(), meReady=True)
setReady(p)
check("Auto-Start: allein im Zug -> kein Start", p.autoStarts == 0)

p = squad(othersReady=(False, False), meReady=True)
p.prbDispatcher.isCreator = False
setReady(p, others=(True, True))
check("Auto-Start: als Zugmitglied -> kein Start", p.autoStarts == 0)

p = squad(othersReady=(False, False), meReady=True)
p._PrebattlePresenter__enabled = False
setReady(p, others=(True, True))
check("Auto-Start: Header gesperrt -> kein Start", p.autoStarts == 0)

g_configParams.enabled.value = False
p = squad(othersReady=(False, False), meReady=True)
setReady(p, others=(True, True))
check("Auto-Start: Mod global aus -> kein Start", p.autoStarts == 0)
g_configParams.enabled.value = True
g_configParams.squadAutoStart.value = False

p = squad(othersReady=(False, False), meReady=True)
setReady(p, others=(True, True))
check("Auto-Start aus: kein Start", p.autoStarts == 0)

# --- Patch entfernen -------------------------------------------------------------
ns["fini"]()
check("Patch entfernt: __setStates zurueck", PrebattlePresenter._PrebattlePresenter__setStates is orig_set)
check("Patch entfernt: _onAction zurueck", PrebattlePresenter._onAction is orig_action)

print("")
if fails:
    print("FEHLGESCHLAGEN: %d" % len(fails))
    sys.exit(1)
print("Alle Tests bestanden.")
