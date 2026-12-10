"""Portable stencil sheets assembled against the sample book."""
from dataclasses import dataclass

from ..library import BenchError, Glyph, dimension, identifier, object_fields


STYLE_SIZE = {'solo': 1, 'flip': 2}


def style_size(style):
    if not isinstance(style, str) or style not in STYLE_SIZE:
        raise BenchError('the card style must be solo or flip')
    return STYLE_SIZE[style]


@dataclass(frozen=True)
class Card:
    number: str
    lamp: str
    width: int
    height: int
    faces: tuple[Glyph, ...]
    backing: tuple[str, ...]
    note: str

    @property
    def style(self):
        return 'solo' if len(self.faces) == 1 else 'flip'

    def wire(self):
        return {'number': self.number, 'lamp': self.lamp, 'width': self.width, 'height': self.height,
                'style': self.style, 'faces': [face.wire() for face in self.faces],
                'backing': list(self.backing), 'note': self.note}

    @classmethod
    def read(cls, raw):
        object_fields(raw, ('number', 'lamp', 'width', 'height', 'style', 'faces', 'backing', 'note'))
        number, lamp = identifier(raw['number']), identifier(raw['lamp'])
        width, height = dimension(raw['width']), dimension(raw['height'])
        size = style_size(raw['style'])
        if not isinstance(raw['faces'], list) or len(raw['faces']) != size:
            raise BenchError(f'{raw["style"]} requires {size} faces')
        if not isinstance(raw['backing'], list) or len(raw['backing']) != size:
            raise BenchError('the card requires one backing label per face')
        faces = tuple(Glyph.parse(face, width, height) for face in raw['faces'])
        backing = tuple(identifier(value) for value in raw['backing'])
        if len(set(backing)) != size or len({face.key for face in faces}) != size:
            raise BenchError('flip faces and backing labels must be distinct')
        note = raw['note']
        if not isinstance(note, str) or not note.strip() or len(note) > 120:
            raise BenchError('write a short packing note')
        return cls(number, lamp, width, height, faces, backing, note.strip())

    def preview(self):
        return '\n\n'.join(f'{backing}: {face.label}\n{face.preview(self.width, self.height)}'
                           for backing, face in zip(self.backing, self.faces))
