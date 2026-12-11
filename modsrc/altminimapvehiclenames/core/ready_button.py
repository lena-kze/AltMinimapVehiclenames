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

import logging

from altminimapvehiclenames.settings.config_param import g_configParams

_logger = logging.getLogger(__name__)

_TAG = '[AltMinimapVehiclenames] '

_PresenterCls = None
_orig_setStates = None
_orig_onAction = None
_PATCHED = False


def _featureEnabled():
    try:
        return bool(g_configParams.enabled() and g_configParams.squadReadyButton())
    except Exception:
        _logger.exception('%s Einstellung squad-ready-button nicht lesbar', _TAG)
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


def _patched_setStates(self):
    _orig_setStates(self)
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


def _patched_onAction(self, event):
    try:
        model = self.viewModel
        actionType = event.get('action')
        if actionType in (model.BATTLE_READY_ACTION_TYPE, model.BATTLE_START_ACTION_TYPE) and needsReadyButton(self):
            _logger.info(_TAG + 'Bereit-Button: Zugfuehrer meldet sich bereit.')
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
