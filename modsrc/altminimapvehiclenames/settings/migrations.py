import logging

from altminimapvehiclenames.settings import ConfigException
from altminimapvehiclenames.settings.config_file import g_configFiles

logger = logging.getLogger(__name__)


class ConfigVersion(object):
    V1 = 1
    V2 = 2
    V3 = 3
    V4 = 4
    V5 = 5
    V6 = 6
    V7 = 7
    V8 = 8
    V9 = 9
    V10 = 10
    V11 = 11
    CURRENT = V11


def _migrateV1ToV2(configDict):
    # V1: squad-names "default" (Spielername/Fahrzeugname-Tausch) wurde durch
    # die einheitlichen Modi ersetzt; der alte Standard entspricht "always".
    if configDict.get('squad-names') == 'default':
        configDict['squad-names'] = 'always'


def _migrateV2ToV3(configDict):
    # V2: squad-names-no-alt/-alt wurden eingefuehrt; Defaults entsprechen
    # dem bisherigen Zug-Standard (ohne Alt Spielername, mit Alt Fahrzeugname).
    if 'squad-names-no-alt' not in configDict:
        configDict['squad-names-no-alt'] = 'username'
    if 'squad-names-alt' not in configDict:
        configDict['squad-names-alt'] = 'vehicle'


def _migrateV3ToV4(configDict):
    configDict.setdefault('mark-enemy-squads', True)


def _migrateV5ToV6(configDict):
    configDict.setdefault('enemy-squad-star-only', False)


def _migrateV6ToV7(configDict):
    configDict.setdefault('enemy-squad-star-position', 'after')
    configDict.setdefault('enemy-squad-star-only', False)


def _migrateV7ToV8(configDict):
    configDict.setdefault('enemy-squad-keep-visible-on-alt', False)
    configDict.setdefault('enemy-squad-number-normal-size', False)
    configDict.setdefault('enemy-squad-marker-space', False)


def _migrateV8ToV9(configDict):
    # V9: Pings des eigenen Zuges in Blau (fest eingebaute Variante).
    configDict.setdefault('squad-ping-color-enabled', True)


def _migrateV9ToV10(configDict):
    # V10: "Bereit"-Button oben in der Garage fuer den Zugfuehrer.
    configDict.setdefault('squad-ready-button', True)


def _migrateV10ToV11(configDict):
    # V11: Zugfuehrer - ein Klick bereit + Gefecht, automatischer Start.
    configDict.setdefault('squad-ready-one-click', False)
    configDict.setdefault('squad-auto-start', False)


_MIGRATIONS = {
    ConfigVersion.V2: _migrateV1ToV2,
    ConfigVersion.V3: _migrateV2ToV3,
    ConfigVersion.V4: _migrateV3ToV4,
    ConfigVersion.V6: _migrateV5ToV6,
    ConfigVersion.V7: _migrateV6ToV7,
    ConfigVersion.V8: _migrateV7ToV8,
    ConfigVersion.V9: _migrateV8ToV9,
    ConfigVersion.V10: _migrateV9ToV10,
    ConfigVersion.V11: _migrateV10ToV11,
}


def _currentVersion(configDict):
    if '__version__' not in configDict:
        return ConfigVersion.V1
    return int(configDict['__version__'])


def performConfigMigrations():
    try:
        if not g_configFiles.config.exists():
            return
        configDict = g_configFiles.config.loadConfigDict()
        version = _currentVersion(configDict)
        targetVersion = ConfigVersion.CURRENT
        while version < targetVersion:
            version += 1
            migration = _MIGRATIONS.get(version)
            if migration is not None:
                migration(configDict)
            configDict['__version__'] = version
        g_configFiles.config.writeConfigDict(configDict)
    except ConfigException:
        logger.error('Failed to perform config file migration.')
        raise
    except Exception:
        logger.error('Failed to perform config file migration.', exc_info=True)
        raise ConfigException('Failed to perform config file migration due to unknown error.\nContact mod developer for further support with provided logs.')


def isLegacyConfig(configDict):
    return '__version__' not in configDict and set(configDict.keys()).issubset(['enabled', 'enemy-names', 'ally-names', 'squad-names'])


def progressVersion(configDict):
    if '__version__' not in configDict:
        configDict['__version__'] = ConfigVersion.V1
        return
    configDict['__version__'] = int(configDict['__version__']) + 1


def isVersion(configDict, version):
    if '__version__' not in configDict:
        return ConfigVersion.V1 == version
    return int(configDict['__version__']) == version
