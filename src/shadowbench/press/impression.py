"""Raw pressure marks brought back by the workshop's two benches."""
from dataclasses import dataclass

from ..library import BenchError, identifier, object_fields, points


@dataclass(frozen=True)
class Impression:
    backing: str
    glyph: str
    marks: tuple

    @classmethod
    def read(cls, raw, width, height):
        object_fields(raw, ('backing', 'glyph', 'marks'))
        return cls(identifier(raw['backing']), identifier(raw['glyph']), points(raw['marks'], width, height))

    def wire(self):
        return {'backing': self.backing, 'glyph': self.glyph, 'marks': [point.wire() for point in self.marks]}


@dataclass(frozen=True)
class Pull:
    receipt: str
    envelope: str
    card: str
    bench: str
    impressions: tuple[Impression, ...]

    @classmethod
    def read(cls, raw, card):
        object_fields(raw, ('receipt', 'envelope', 'card', 'bench', 'impressions'))
        strings = [identifier(raw[key]) for key in ('receipt', 'envelope', 'card', 'bench')]
        stack = raw['impressions']
        if not isinstance(stack, list) or not 1 <= len(stack) <= 2:
            raise BenchError('one or two sheets are expected in a pull')
        return cls(*strings, tuple(Impression.read(row, card.width, card.height) for row in stack))

    def wire(self):
        return {'receipt': self.receipt, 'envelope': self.envelope, 'card': self.card, 'bench': self.bench,
                'impressions': [face.wire() for face in self.impressions]}


def matching_pull(envelope, card, receipt):
    bench = 'trace' if card.style == 'solo' else 'changeover'
    images = [Impression(backing, glyph.key, glyph.marks) for backing, glyph in zip(card.backing, card.faces)]
    return Pull(identifier(receipt), envelope.name, card.number, bench, tuple(images))
