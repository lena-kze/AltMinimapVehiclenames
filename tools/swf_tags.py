# -*- coding: utf-8 -*-
"""Minimaler SWF-Tag-Leser/-Schreiber (Python 3) fuer die Ping-Varianten.

Kann nur das, was build_ping_swfs.py braucht: SWF (FWS/CWS) entpacken, Tags
aufzaehlen, DefineSprite-Inhalte lesen, PlaceObject2/3 auswerten und eine SWF
mit geaenderten Tags wieder schreiben. ActionScript-Bytecode (DoABC) wird nie
angefasst.
"""
import struct
import zlib

TAG_END = 0
TAG_SHOW_FRAME = 1
TAG_PLACE_OBJECT2 = 26
TAG_DEFINE_SPRITE = 39
TAG_FRAME_LABEL = 43
TAG_PLACE_OBJECT3 = 70
TAG_SYMBOL_CLASS = 76

FILTER_COLOR_MATRIX = 6


class Tag(object):
    __slots__ = ('code', 'data', 'longForm')

    def __init__(self, code, data, longForm=False):
        self.code = code
        self.data = data
        self.longForm = longForm

    def encode(self):
        n = len(self.data)
        # Kopfform wie im Original beibehalten (Bytegleichheit bei unveraenderten Tags).
        if n < 0x3f and not self.longForm:
            return struct.pack('<H', (self.code << 6) | n) + self.data
        return struct.pack('<HI', (self.code << 6) | 0x3f, n) + self.data


def readTags(buf, pos, end=None):
    tags = []
    end = len(buf) if end is None else end
    while pos < end:
        codeLen, = struct.unpack_from('<H', buf, pos)
        pos += 2
        code, length = codeLen >> 6, codeLen & 0x3f
        longForm = length == 0x3f
        if longForm:
            length, = struct.unpack_from('<I', buf, pos)
            pos += 4
        tags.append(Tag(code, bytes(buf[pos:pos + length]), longForm))
        pos += length
        if code == TAG_END:
            break
    return tags, pos


def _rectSize(buf, pos):
    nbits = buf[pos] >> 3
    return (5 + 4 * nbits + 7) // 8


class Swf(object):
    def __init__(self, raw):
        sig = raw[:3]
        if sig == b'CWS':
            body = zlib.decompress(raw[8:])
        elif sig == b'FWS':
            body = raw[8:]
        else:
            raise ValueError('Nicht unterstuetzte SWF-Signatur: %r' % sig)
        self.compressed = sig == b'CWS'
        self.version = raw[3]
        rs = _rectSize(body, 0)
        self.header = body[:rs + 4]  # RECT + frameRate + frameCount
        self.tags, _ = readTags(body, rs + 4)

    def toBytes(self):
        body = self.header + b''.join(t.encode() for t in self.tags)
        length = 8 + len(body)
        if self.compressed:
            return b'CWS' + bytes([self.version]) + struct.pack('<I', length) + zlib.compress(body, 9)
        return b'FWS' + bytes([self.version]) + struct.pack('<I', length) + body

    def symbolIds(self):
        result = {}
        for t in self.tags:
            if t.code != TAG_SYMBOL_CLASS:
                continue
            d = t.data
            count, = struct.unpack_from('<H', d, 0)
            p = 2
            for _ in range(count):
                cid, = struct.unpack_from('<H', d, p)
                p += 2
                e = d.index(b'\0', p)
                result[d[p:e].decode('utf-8')] = cid
                p = e + 1
        return result

    def findSprite(self, charId):
        for i, t in enumerate(self.tags):
            if t.code == TAG_DEFINE_SPRITE and struct.unpack_from('<H', t.data, 0)[0] == charId:
                return i
        raise KeyError('DefineSprite %d nicht gefunden' % charId)


class Sprite(object):
    def __init__(self, tag):
        self.charId, self.frameCount = struct.unpack_from('<HH', tag.data, 0)
        self.tags, _ = readTags(tag.data, 4)

    def toTag(self):
        data = struct.pack('<HH', self.charId, self.frameCount) + b''.join(t.encode() for t in self.tags)
        return Tag(TAG_DEFINE_SPRITE, data, True)


class _Bits(object):
    def __init__(self, data, pos):
        self.data, self.byte, self.bit = data, pos, 0

    def ub(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | ((self.data[self.byte] >> (7 - self.bit)) & 1)
            self.bit += 1
            if self.bit == 8:
                self.bit, self.byte = 0, self.byte + 1
        return v

    def align(self):
        if self.bit:
            self.bit, self.byte = 0, self.byte + 1
        return self.byte


def _skipMatrix(d, p):
    b = _Bits(d, p)
    if b.ub(1):
        n = b.ub(5); b.ub(n); b.ub(n)
    if b.ub(1):
        n = b.ub(5); b.ub(n); b.ub(n)
    n = b.ub(5); b.ub(n); b.ub(n)
    return b.align()


def _skipCxformAlpha(d, p):
    b = _Bits(d, p)
    hasAdd, hasMult = b.ub(1), b.ub(1)
    n = b.ub(4)
    if hasMult:
        for _ in range(4):
            b.ub(n)
    if hasAdd:
        for _ in range(4):
            b.ub(n)
    return b.align()


def parsePlace(tag):
    """Liefert dict(depth, charId, name, move, hasFilters) fuer PlaceObject2/3."""
    d = tag.data
    f1 = d[0]
    p = 1
    f2 = 0
    if tag.code == TAG_PLACE_OBJECT3:
        f2 = d[1]
        p = 2
    depth, = struct.unpack_from('<H', d, p)
    p += 2
    hasClassName = bool(f2 & 0x08) or (bool(f2 & 0x10) and bool(f1 & 0x02))
    if tag.code == TAG_PLACE_OBJECT3 and hasClassName:
        p = d.index(b'\0', p) + 1
    charId = None
    if f1 & 0x02:
        charId, = struct.unpack_from('<H', d, p)
        p += 2
    if f1 & 0x04:
        p = _skipMatrix(d, p)
    if f1 & 0x08:
        p = _skipCxformAlpha(d, p)
    if f1 & 0x10:
        p += 2
    name = None
    if f1 & 0x20:
        e = d.index(b'\0', p)
        name = d[p:e].decode('utf-8')
    return {'depth': depth, 'charId': charId, 'name': name, 'move': bool(f1 & 0x01),
            'hasFilters': bool(f2 & 0x01)}


def colorMatrixMove(depth, matrix20):
    """PlaceObject3: vorhandenes Objekt auf 'depth' bekommt einen ColorMatrixFilter."""
    assert len(matrix20) == 20
    data = struct.pack('<BBH', 0x01, 0x01, depth)  # Move | HasFilterList
    data += struct.pack('<BB', 1, FILTER_COLOR_MATRIX)
    data += struct.pack('<20f', *matrix20)
    return Tag(TAG_PLACE_OBJECT3, data)
