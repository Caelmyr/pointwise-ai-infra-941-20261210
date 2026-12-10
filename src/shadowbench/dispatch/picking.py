"""The assembly bench's materials list and ordered pocket labels."""
from collections import defaultdict
from dataclasses import dataclass, field

from .card import style_size
from ..library import BenchError


@dataclass
class CutoutStock:
    style: str
    label: str
    width: int
    height: int
    uses: list = field(default_factory=list)

    def wire(self):
        return {'style': self.style, 'backing': self.label, 'width': self.width, 'height': self.height,
                'quantity': len(self.uses), 'pockets': self.uses}


def pick_list(envelope, styles=()):
    allowed = frozenset(styles)
    for style in allowed:
        style_size(style)
    by_stock = {}
    pockets = defaultdict(list)
    for card in envelope.cards:
        if allowed and card.style not in allowed:
            continue
        pockets[card.lamp].append({'card': card.number, 'note': card.note, 'style': card.style,
                                   'positions': [{'face': glyph.key, 'backing': backing}
                                                 for backing, glyph in zip(card.backing, card.faces)]})
        for position, backing in enumerate(card.backing, 1):
            key = (card.style, backing, card.width, card.height)
            stock = by_stock.setdefault(key, CutoutStock(*key))
            stock.uses.append({'card': card.number, 'position': position})
    counts = [line.wire() for _, line in sorted(by_stock.items())]
    return {'envelope': envelope.name, 'cutouts': sum(line['quantity'] for line in counts), 'stock': counts,
            'pockets': dict(sorted(pockets.items()))}


def label_text(envelope, lamp=None):
    if lamp and not any(card.lamp == lamp for card in envelope.cards):
        raise BenchError(f'there are no packing slots for lamp {lamp}')
    labels = []
    for index, card in enumerate(envelope.cards, 1):
        if lamp is not None and card.lamp != lamp:
            continue
        faces = ' → '.join(f'{backing}/{glyph.label}' for backing, glyph in zip(card.backing, card.faces))
        labels.append(f'{index:02} {envelope.name}/{card.number}  {card.lamp}  {faces}')
    return '\n'.join(labels)


def order_proof(envelope):
    inventory = pick_list(envelope)
    inventory['print'] = label_text(envelope)
    inventory['faces_by_card'] = {card.number: len(card.faces) for card in envelope.cards}
    inventory['styles'] = sorted({card.style for card in envelope.cards})
    return inventory
