"""The technician's manual sample envelopes."""
from dataclasses import dataclass
import hashlib
import json

from .card import Card, style_size
from ..library import BenchError, identifier, object_fields


@dataclass(frozen=True)
class Envelope:
    name: str
    scene: str
    edition: str
    cards: tuple[Card, ...]

    @classmethod
    def unpack(cls, raw):
        object_fields(raw, ('envelope', 'scene', 'edition', 'cards'))
        values = raw['cards']
        if not isinstance(values, list) or not values or len(values) > 64:
            raise BenchError('an envelope must have 1–64 cards')
        cards = tuple(Card.read(card) for card in values)
        if len({card.number for card in cards}) != len(cards):
            raise BenchError('card numbers repeat in the envelope')
        return cls(identifier(raw['envelope']), identifier(raw['scene']), raw['edition'], cards)

    def card(self, number):
        for card in self.cards:
            if card.number == number:
                return card
        raise BenchError(f'card {number} is absent from envelope {self.name}')

    def wire(self):
        return {'envelope': self.name, 'scene': self.scene, 'edition': self.edition,
                'cards': [card.wire() for card in self.cards]}

    def checksums(self):
        return {card.number: hashlib.sha256(json.dumps(card.wire(), sort_keys=True).encode()).hexdigest()
                for card in self.cards}


def ordered_cards(request, catalog):
    rows = request['cards']
    if not isinstance(rows, list) or not rows or len(rows) > 64:
        raise BenchError('the order must contain 1–64 cards')
    for row in rows:
        object_fields(row, ('number', 'lamp', 'style', 'glyphs', 'note'))
        lamp = catalog.lamp(row['lamp'])
        size = style_size(row['style'])
        if not isinstance(row['glyphs'], list) or len(row['glyphs']) != size:
            raise BenchError('the number of named samples differs from the card style')
        faces = [catalog.glyph(key).wire() for key in row['glyphs']]
        yield {'number': row['number'], 'lamp': lamp.key, 'width': catalog.width, 'height': catalog.height,
               'style': row['style'], 'faces': faces, 'backing': [lamp.first, lamp.second][:size], 'note': row['note']}


def pack(request, catalog, sheet):
    object_fields(request, ('envelope', 'scene', 'cards'))
    if request['scene'] != sheet.name or catalog.digest() != sheet.catalog_digest:
        raise BenchError('the order must reference the pinned scene sample book')
    return Envelope.unpack({'envelope': request['envelope'], 'scene': sheet.name, 'edition': catalog.digest(),
                            'cards': list(ordered_cards(request, catalog))})
