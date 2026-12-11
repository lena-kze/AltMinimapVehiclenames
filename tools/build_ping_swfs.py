# -*- coding: utf-8 -*-
"""Erzeugt die Ping-SWFs mit fest eingebauter blauer Zug-Variante.

Aufruf (Python 3):  py -3 tools\\build_ping_swfs.py [WoT-Pfad]

Was passiert:
  1. minimapEntriesLibrary.swf und battleStaticMarkers.swf werden aus den
     gui-part*.pkg-Paketen des Clients gelesen (Spieldateien bleiben unberuehrt).
  2. Die Symbole MarkAttentionEntryUI (Minimap) und AttentionMarkerUI
     (Spielwelt) bekommen ein zweites Bild: dieselben Grafik-Objekte, nur mit
     einem ColorMatrixFilter (Orange -> Aqua-Blau, Weiss bleibt Weiss).
  3. Ergebnis nach modsrc/res/gui/flash/ (rebuild.py packt es in die .wotmod).

Es wird KEIN ActionScript geaendert oder neu kompiliert: Alle DoABC-Tags und
alle anderen Symbole bleiben byte-genau gleich (wird am Ende geprueft). Die
Mod schaltet zur Laufzeit mit der eingebauten Flash-Methode gotoAndStop auf
Bild 1 (Original-Gelb) oder Bild 2 (Zug-Blau).

Nach einem WoT-Update dieses Skript erneut ausfuehren und die Mod neu bauen.
"""
import os
import struct
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swf_tags import (Swf, Sprite, TAG_SHOW_FRAME, TAG_END, TAG_PLACE_OBJECT2,  # noqa: E402
                      TAG_PLACE_OBJECT3, TAG_DEFINE_SPRITE, Tag, parsePlace, colorMatrixMove)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, 'modsrc', 'res', 'gui', 'flash')
DEFAULT_WOT = r'J:\Wargaming\World_of_Tanks_EU'

# Gemessene Grundfarbe des orangen Glows und die feste Zug-Farbe (Aqua-Blau).
BASE_PING_COLOR = (224, 118, 10)
SQUAD_PING_COLOR = (46, 196, 255)

# SWF-Datei -> (Symbolklasse, Namen der Kind-Objekte, die eingefaerbt werden)
TARGETS = [
    ('minimapEntriesLibrary.swf', 'MarkAttentionEntryUI', ('animation', 'reply')),
    ('battleStaticMarkers.swf', 'AttentionMarkerUI', ('marker', 'greenPoint')),
]


# ---------------------------------------------------------------------------
# Farbmatrix
# ---------------------------------------------------------------------------
def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _columns(c0, c1, c2):
    return [[c0[i], c1[i], c2[i]] for i in range(3)]


def _inv3(m):
    det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
           - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
           + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    if abs(det) < 1e-9:
        raise ValueError('Matrix nicht invertierbar')
    return [[(m[(c + 1) % 3][(r + 1) % 3] * m[(c + 2) % 3][(r + 2) % 3]
              - m[(c + 1) % 3][(r + 2) % 3] * m[(c + 2) % 3][(r + 1) % 3]) / det
             for c in range(3)] for r in range(3)]


def _mul3(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


def buildPingColorMatrix(targetColor, sourceColor=BASE_PING_COLOR):
    """20 Werte fuer einen ColorMatrixFilter.

    Lineare Abbildung: Weiss -> Weiss, Quellfarbe -> Zielfarbe und
    Weiss x Quelle -> Weiss x Ziel (Graustufen bleiben, Schwarz bleibt Schwarz).
    """
    white = (1.0, 1.0, 1.0)
    source = tuple(c / 255.0 for c in sourceColor)
    target = tuple(c / 255.0 for c in targetColor)
    m = _mul3(_columns(white, target, _cross(white, target)),
              _inv3(_columns(white, source, _cross(white, source))))
    result = []
    for row in m:
        result.extend([round(v, 5) for v in row] + [0.0, 0.0])
    result.extend([0.0, 0.0, 0.0, 1.0, 0.0])
    return result


# ---------------------------------------------------------------------------
# SWF
# ---------------------------------------------------------------------------
def readFromPackages(wotPath, swfName):
    entry = 'gui/flash/' + swfName
    pkgDir = os.path.join(wotPath, 'res', 'packages')
    found = []
    for name in sorted(os.listdir(pkgDir)):
        if not (name.startswith('gui-part') and name.endswith('.pkg')):
            continue
        with zipfile.ZipFile(os.path.join(pkgDir, name)) as z:
            if entry in z.namelist():
                found.append((name, z.read(entry)))
    if len(found) != 1:
        raise RuntimeError('%s: erwartet genau ein Vorkommen, gefunden: %s' % (entry, [f[0] for f in found]))
    print('Gelesen: %s aus %s' % (entry, found[0][0]))
    return found[0][1]


def addSquadFrame(swf, className, childNames, matrix):
    ids = swf.symbolIds()
    if className not in ids:
        raise RuntimeError('Symbol %s nicht gefunden' % className)
    index = swf.findSprite(ids[className])
    sprite = Sprite(swf.tags[index])
    if sprite.frameCount != 1:
        raise RuntimeError('%s hat %d Bilder (erwartet 1) - Struktur geaendert?' % (className, sprite.frameCount))
    depths = {}
    for t in sprite.tags:
        if t.code in (TAG_PLACE_OBJECT2, TAG_PLACE_OBJECT3):
            info = parsePlace(t)
            if info['name'] in childNames:
                depths[info['name']] = info['depth']
    missing = [n for n in childNames if n not in depths]
    if missing:
        raise RuntimeError('%s: Kind-Objekte fehlen: %s' % (className, missing))
    if [t.code for t in sprite.tags[-2:]] != [TAG_SHOW_FRAME, TAG_END]:
        raise RuntimeError('%s: unerwartetes Ende der Zeitleiste' % className)
    frame2 = [colorMatrixMove(depths[n], matrix) for n in childNames] + [Tag(TAG_SHOW_FRAME, b'')]
    sprite.tags = sprite.tags[:-1] + frame2 + [sprite.tags[-1]]
    sprite.frameCount = 2
    swf.tags[index] = sprite.toTag()
    return ids[className], depths


def verify(originalRaw, patchedRaw, className, charId):
    a, b = Swf(originalRaw), Swf(patchedRaw)
    if len(a.tags) != len(b.tags):
        raise RuntimeError('Tag-Anzahl veraendert')
    changed = []
    for i, (ta, tb) in enumerate(zip(a.tags, b.tags)):
        if ta.code != tb.code:
            raise RuntimeError('Tag %d: Typ veraendert' % i)
        if ta.data != tb.data:
            changed.append(i)
    if len(changed) != 1:
        raise RuntimeError('Erwartet genau einen geaenderten Tag, gefunden: %s' % changed)
    tag = b.tags[changed[0]]
    if tag.code != TAG_DEFINE_SPRITE or struct.unpack_from('<H', tag.data, 0)[0] != charId:
        raise RuntimeError('Falscher Tag geaendert')
    sa, sb = Sprite(a.tags[changed[0]]), Sprite(tag)
    if [t.data for t in sa.tags[:-1]] != [t.data for t in sb.tags[:len(sa.tags) - 1]]:
        raise RuntimeError('Bild 1 von %s wurde veraendert' % className)
    if sb.frameCount != 2:
        raise RuntimeError('%s hat nicht 2 Bilder' % className)
    print('  geprueft: nur %s geaendert, Bild 1 und ActionScript unveraendert' % className)


def main():
    wotPath = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_WOT
    matrix = buildPingColorMatrix(SQUAD_PING_COLOR)
    if not os.path.isdir(OUT_DIR):
        os.makedirs(OUT_DIR)
    for swfName, className, childNames in TARGETS:
        raw = readFromPackages(wotPath, swfName)
        swf = Swf(raw)
        charId, depths = addSquadFrame(swf, className, childNames, matrix)
        out = swf.toBytes()
        verify(raw, out, className, charId)
        path = os.path.join(OUT_DIR, swfName)
        with open(path, 'wb') as f:
            f.write(out)
        print('  geschrieben: %s (%d Bytes, Sprite %d, Ebenen %s)' % (path, len(out), charId, depths))
    print('Fertig. Danach tools\\rebuild.py ausfuehren.')


if __name__ == '__main__':
    main()
