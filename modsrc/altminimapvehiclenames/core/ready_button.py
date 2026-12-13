# AltMinimapVehiclenames - "Bereit" im grossen Gefechts-Button der Garage
#
# Problem im Original (Client 2.4.2.1, Zufallsgefecht im Zug):
#   Der Zugfuehrer bekommt oben immer den Button "Gefecht!". Solange er selbst
#   nicht bereit ist und mehr als ein Spieler im Zug ist, meldet
#   BalancedSquadSlotsValidator COMMANDER_VEHICLE_NOT_SELECTED -> der Button ist
#   ausgegraut. Bereit melden ging nur im Zugfenster.
#
# Loesung (nur Python, die Gameface-Oberflaeche bleibt unveraendert):
#   PrebattlePresenter.__setStates fuellt die Zustaende des Buttons. Die
#   Oberflaeche (hangar/header/bundle.js) zeigt "Bereit!"/"Nicht bereit", wenn
#   playerCreator=False und readinessAvailable=True ist (so wie bei einem
#   Zugmitglied). Genau in der beschriebenen Lage setzen wir deshalb nach dem
#   Original:
#     playerCreator=False, playerReady=False, readinessAvailable=True,
#     actionEnabled = Fahrzeug bereit und keine Sperre/Abklingzeit.
#   Ein Klick (readyAction) wird in _onAction abgefangen und ruft nur
#   IPlatoonController.togglePlayerReadyAction() auf - dieselbe Funktion wie
#   der "Bereit"-Knopf im Zugfenster. Es wird kein Gefecht gestartet.
#   Sobald der Spieler bereit ist, greift die Bedingung nicht mehr und das
#   Original zeigt wieder "Gefecht!".
#
# Zusatz (1.5.0), beide nur fuer den Zugfuehrer:
#   - squad-ready-one-click: Sind beim Klick auf "Bereit" alle anderen schon
#     bereit, wird nach der Bestaetigung des Servers direkt das Gefecht
#     gestartet.
#   - squad-auto-start: Bin ich bereit, startet das Gefecht, sobald alle
#     anderen bereit sind.
#   Gestartet wird ueber den normalen Weg des Buttons
#   (PrebattlePresenter.__startBattleHandler inkl. aller Dialoge). Ausgeloest
#   wird nur beim Wechsel "nicht alle bereit" -> "alle bereit" (scharf/entschaerft),
#   damit nach Abbruch der Suche oder nach dem Gefecht nichts von selbst
#   wieder losgeht.

import logging

from altminimapvehiclenames.settings.config_param import g_configParams

_logger = logging.getLogger(__name__)

_TAG = '[AltMinimapVehiclenames] '

_PresenterCls = None
_orig_setStates = None
_orig_onAction = None
_PATCHED = False

# Zustand fuer den automatischen Start (es gibt nur einen Header-Presenter).
_auto = {'presenter': None, 'armed': None, 'oneClick': False}


def _featureEnabled():
    try:
        return bool(g_configParams.enabled() and g_configParams.squadReadyButton())
    except Exception:
        _logger.exception('%s Einstellung squad-ready-button nicht lesbar', _TAG)
        return False


def _optionEnabled(name):
    try:
        return bool(g_configParams.enabled() and getattr(g_configParams, name)())
    except Exception:
        _logger.exception('%s Einstellung %s nicht lesbar', _TAG, name)
        return False


def _commanderVehicleNotSelected():
    from gui.prb_control.settings import UNIT_RESTRICTION
    return UNIT_RESTRICTION.COMMANDER_VEHICLE_NOT_SELECTED


def _platoonCtrl():
    from helpers import dependency
    from skeletons.gui.game_control import IPlatoonController
    return dependency.instance(IPlatoonController)


def needsReadyButton(presenter):
    """True, wenn der Button "Bereit" statt eines grauen "Gefecht!" zeigen soll.

    Nur fuer den Zugfuehrer, der selbst noch nicht bereit ist, wenn die einzige
    Sperre "Fahrzeug des Zugfuehrers nicht gewaehlt" ist.
    """
    if not _featureEnabled():
        return False
    entity = getattr(presenter, 'prbEntity', None)
    dispatcher = getattr(presenter, 'prbDispatcher', None)
    if entity is None or dispatcher is None:
        return False
    if not dispatcher.getFunctionalState().isReadyActionSupported():
        return False
    pInfo = dispatcher.getPlayerInfo()
    if not pInfo.isCreator or pInfo.isReady:
        return False
    if entity.isInQueue():
        return False
    validation = entity.canPlayerDoAction()
    if validation is None or validation.isValid:
        return False
    return validation.restriction == _commanderVehicleNotSelected()


def _readyActionEnabled(presenter):
    from gui.prb_control.settings import REQUEST_TYPE
    if not getattr(presenter, '_PrebattlePresenter__enabled', True):
        return False
    entity = presenter.prbEntity
    if not entity.isVehiclesReadyToBattle():
        return False
    return not _platoonCtrl().isInCoolDown(REQUEST_TYPE.SET_PLAYER_STATE)


def squadState(presenter):
    """(andere Spieler, alle anderen bereit, ich bereit, in Warteschlange)
    fuer den Zugfuehrer im Zug, sonst None."""
    entity = getattr(presenter, 'prbEntity', None)
    dispatcher = getattr(presenter, 'prbDispatcher', None)
    if entity is None or dispatcher is None:
        return None
    if not dispatcher.getFunctionalState().isReadyActionSupported():
        return None
    pInfo = dispatcher.getPlayerInfo()
    if not pInfo.isCreator:
        return None
    fullData = entity.getUnitFullData(unitMgrID=entity.getID())
    myDbID = fullData.playerInfo.dbID
    others = 0
    othersReady = True
    for slot in fullData.slotsIterator:
        player = slot.player
        if not player or player.dbID == myDbID:
            continue
        others += 1
        if not player.isReady:
            othersReady = False
    return others, othersReady, bool(pInfo.isReady), bool(entity.isInQueue())


def _resetAuto(presenter):
    _auto['presenter'] = id(presenter)
    _auto['armed'] = None
    _auto['oneClick'] = False


def _startBattleLater(presenter):
    def _start():
        try:
            presenter._PrebattlePresenter__startBattleHandler()
        except Exception:
            _logger.exception('%s Automatischer Gefechtsstart fehlgeschlagen', _TAG)

    import BigWorld
    BigWorld.callback(0, _start)


def checkAutoStart(presenter):
    """Startet das Gefecht, wenn Ein-Klick oder Auto-Start greift."""
    if _auto['presenter'] != id(presenter):
        _resetAuto(presenter)
    state = squadState(presenter)
    if state is None:
        _resetAuto(presenter)
        return False
    others, othersReady, meReady, inQueue = state
    if inQueue:
        # Suche laeuft (egal wie gestartet): nach Abbruch nicht von selbst neu starten.
        _auto['armed'] = False
        _auto['oneClick'] = False
        return False
    allReady = others > 0 and othersReady and meReady
    if _auto['armed'] is None:
        # Erster Blick: schon alle bereit -> nicht sofort starten.
        _auto['armed'] = not allReady
        return False
    if not allReady:
        _auto['armed'] = True
        if not (others > 0 and othersReady):
            _auto['oneClick'] = False
        return False
    if not _auto['armed']:
        return False
    oneClick = _auto['oneClick'] and _optionEnabled('squadReadyOneClick')
    if not oneClick and not _optionEnabled('squadAutoStart'):
        return False
    if not getattr(presenter, '_PrebattlePresenter__enabled', True):
        return False
    validation = presenter.prbEntity.canPlayerDoAction()
    if validation is None or not validation.isValid:
        return False
    _auto['armed'] = False
    _auto['oneClick'] = False
    _logger.info(_TAG + ('Ein Klick: alle bereit, Gefecht startet.' if oneClick
                         else 'Auto-Start: alle bereit, Gefecht startet.'))
    _startBattleLater(presenter)
    return True


def _patched_setStates(self):
    _orig_setStates(self)
    try:
        checkAutoStart(self)
    except Exception:
        _logger.exception('%s Auto-Start: Zustand nicht auswertbar', _TAG)
    try:
        if not needsReadyButton(self):
            return
        model = self.viewModel
        model.getStates().update({
            model.ACTION_ENABLED: _readyActionEnabled(self),
            model.PLAYER_CREATOR: False,
            model.PLAYER_READY: False,
            model.READINESS_AVAILABLE: True})
    except Exception:
        _logger.exception('%s Bereit-Button konnte nicht gesetzt werden', _TAG)


def _toggleReady():
    from adisp import adisp_process

    @adisp_process
    def _run():
        yield _platoonCtrl().togglePlayerReadyAction()

    _run()


def _armOneClick(presenter):
    try:
        if not _optionEnabled('squadReadyOneClick'):
            return
        state = squadState(presenter)
        if state is None:
            return
        others, othersReady, _meReady, _inQueue = state
        if others > 0 and othersReady:
            if _auto['presenter'] != id(presenter):
                _resetAuto(presenter)
            _auto['oneClick'] = True
            _auto['armed'] = True
            _logger.info(_TAG + 'Ein Klick: alle anderen bereit, Gefecht folgt nach Bestaetigung.')
    except Exception:
        _logger.exception('%s Ein Klick: Zustand nicht auswertbar', _TAG)


def _patched_onAction(self, event):
    try:
        model = self.viewModel
        actionType = event.get('action')
        if actionType in (model.BATTLE_READY_ACTION_TYPE, model.BATTLE_START_ACTION_TYPE) and needsReadyButton(self):
            _logger.info(_TAG + 'Bereit-Button: Zugfuehrer meldet sich bereit.')
            _armOneClick(self)
            _toggleReady()
            return
    except Exception:
        _logger.exception('%s Bereit-Button: Klick nicht auswertbar, Original laeuft', _TAG)
    _orig_onAction(self, event)


def _importPresenter():
    global _PresenterCls
    if _PresenterCls is None:
        from gui.impl.lobby.page.prebattle_presenter import PrebattlePresenter
        _PresenterCls = PrebattlePresenter
    return _PresenterCls


def applyPatch():
    global _orig_setStates, _orig_onAction, _PATCHED
    if _PATCHED:
        return
    cls = _importPresenter()
    _orig_setStates = cls._PrebattlePresenter__setStates
    _orig_onAction = cls._onAction
    cls._PrebattlePresenter__setStates = _patched_setStates
    cls._onAction = _patched_onAction
    _PATCHED = True
    _logger.info(_TAG + 'Bereit-Button aktiv.')


def removePatch():
    global _orig_setStates, _orig_onAction, _PATCHED
    if not _PATCHED:
        return
    cls = _importPresenter()
    cls._PrebattlePresenter__setStates = _orig_setStates
    cls._onAction = _orig_onAction
    _orig_setStates = None
    _orig_onAction = None
    _PATCHED = False
    _logger.info(_TAG + 'Bereit-Button entfernt.')


def init():
    # Der Patch ist immer installiert; ob er eingreift, entscheidet die
    # Einstellung bei jedem Aufruf (Aenderungen im Menue wirken sofort).
    try:
        applyPatch()
    except Exception:
        _logger.exception('%s Bereit-Button konnte nicht aktiviert werden', _TAG)


def fini():
    try:
        removePatch()
    except Exception:
        _logger.exception('%s Bereit-Button konnte nicht entfernt werden', _TAG)
