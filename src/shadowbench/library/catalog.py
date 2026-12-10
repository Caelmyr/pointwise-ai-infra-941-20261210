"""The workshop's sample book and its interchangeable backings."""
from dataclasses import dataclass
import hashlib
import json

from .glyphs import BenchError, Glyph, dimension, identifier, object_fields


@dataclass(frozen=True)
class Lamp:
    key: str
    first: str
    second: str
    swappable: bool

    @classmethod
    def read(cls, row):
        object_fields(row, ('key', 'first', 'second', 'swappable'))
        key, left, right = (identifier(row[name]) for name in ('key', 'first', 'second'))
        if left == right or type(row['swappable']) is not bool:
            raise BenchError('a lamp needs two distinct backings and a swap declaration')
        return cls(key, left, right, row['swappable'])

    def wire(self):
        return {'key': self.key, 'first': self.first, 'second': self.second, 'swappable': self.swappable}

    def position(self, backing):
        if backing == self.first:
            return 0
        if backing == self.second:
            return 1
        raise BenchError(f'unknown backing {backing} on {self.key}')


def indexed(rows, parse, kind):
    if not isinstance(rows, list) or not rows or len(rows) > 64:
        raise BenchError(f'need 1–64 {kind}')
    registry = {}
    for row in rows:
        item = parse(row)
        if item.key in registry:
            raise BenchError(f'duplicate {kind} key {item.key}')
        registry[item.key] = item
    return registry


@dataclass(frozen=True)
class Catalog:
    key: str
    width: int
    height: int
    glyphs: dict[str, Glyph]
    lamps: dict[str, Lamp]

    @classmethod
    def read(cls, raw):
        object_fields(raw, ('book', 'width', 'height', 'glyphs', 'lamps'))
        width = dimension(raw['width'])
        height = dimension(raw['height'])
        glyphs = indexed(raw['glyphs'], lambda row: Glyph.parse(row, width, height), 'glyphs')
        lamps = indexed(raw['lamps'], Lamp.read, 'lamps')
        return cls(identifier(raw['book']), width, height, glyphs, lamps)

    def wire(self):
        return {'book': self.key, 'width': self.width, 'height': self.height,
                'glyphs': [self.glyphs[key].wire() for key in sorted(self.glyphs)],
                'lamps': [self.lamps[key].wire() for key in sorted(self.lamps)]}

    def digest(self):
        document = json.dumps(self.wire(), separators=(',', ':'), sort_keys=True)
        return hashlib.sha256(document.encode()).hexdigest()

    def glyph(self, key):
        try:
            return self.glyphs[identifier(key)]
        except KeyError as err:
            raise BenchError(f'glyph {key} is not in {self.key}') from err

    def lamp(self, key):
        try:
            return self.lamps[identifier(key)]
        except KeyError as err:
            raise BenchError(f'lamp {key} is not in {self.key}') from err

    def proof_sheet(self):
        panels = []
        for key, glyph in sorted(self.glyphs.items()):
            art = glyph.preview(self.width, self.height)
            panels.append(f'{key} {glyph.label}\n{art}')
        return '\n\n'.join(panels)
