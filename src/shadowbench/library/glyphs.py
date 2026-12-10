"""Coordinates and labels for reusable shadow cutouts."""
from dataclasses import dataclass
import re


class BenchError(ValueError):
    """A user-supplied operation could not be completed."""


def object_fields(value, required, optional=()):
    if not isinstance(value, dict):
        raise BenchError('expected an object')
    missing = set(required) - value.keys()
    extra = value.keys() - set(required) - set(optional)
    if missing or extra:
        raise BenchError(f'missing fields {sorted(missing)}; unexpected fields {sorted(extra)}')
    return value


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,31}', value):
        raise BenchError('labels require 1–32 lowercase letters, digits, underscores or dashes')
    return value


def dimension(value):
    if type(value) is not int or not 2 <= value <= 32:
        raise BenchError('grid side must be an integer from 2 to 32')
    return value


@dataclass(frozen=True, order=True)
class Point:
    x: int
    y: int

    @classmethod
    def parse(cls, raw, width, height):
        if not isinstance(raw, list) or len(raw) != 2 or any(type(v) is not int for v in raw):
            raise BenchError('a pressure mark must be a pair of integers')
        x, y = raw
        if not 0 <= x < width or not 0 <= y < height:
            raise BenchError(f'point outside the sheet: {x},{y}')
        return cls(x, y)

    def wire(self):
        return [self.x, self.y]


def points(raw, width, height):
    if not isinstance(raw, list) or not raw:
        raise BenchError('the sheet requires at least one pressure mark')
    result = tuple(sorted(Point.parse(value, width, height) for value in raw))
    if len(set(result)) != len(result):
        raise BenchError('a sheet repeats a pressure mark')
    return result


@dataclass(frozen=True)
class Glyph:
    key: str
    label: str
    marks: tuple[Point, ...]

    @classmethod
    def parse(cls, raw, width, height):
        object_fields(raw, ('key', 'label', 'marks'))
        label = raw['label']
        if not isinstance(label, str) or not label.strip() or len(label) > 40:
            raise BenchError('the display name must have 1–40 characters')
        return cls(identifier(raw['key']), label.strip(), points(raw['marks'], width, height))

    def wire(self):
        return {'key': self.key, 'label': self.label, 'marks': [point.wire() for point in self.marks]}

    def preview(self, width, height):
        ink = {(point.x, point.y) for point in self.marks}
        return '\n'.join(''.join('#' if (x, y) in ink else '.' for x in range(width)) for y in range(height))
