"""Role-specific inspection and readback for pressure pulls."""
from dataclasses import dataclass

from ..library import BenchError


@dataclass(frozen=True)
class Bench:
    name: str
    style: str
    shape: str

    def check_labels(self, pull, card):
        if card.style != self.style:
            raise BenchError(f'{self.name} only takes {self.style} cards')
        expected = tuple(zip(card.backing, (glyph.key for glyph in card.faces)))
        actual = tuple((impression.backing, impression.glyph) for impression in pull.impressions)
        if expected != actual:
            raise BenchError('face labels or backing order disagree with the card')

    def product(self, pull, card):
        if self.style == 'solo':
            return {'format': self.shape, 'outline': pull.impressions[0].wire()}
        before, after = pull.impressions
        left, right = set(before.marks), set(after.marks)
        return {'format': self.shape, 'from': before.wire(), 'to': after.wire(),
                'visible_on_first': [p.wire() for p in sorted(left - right)],
                'visible_on_second': [p.wire() for p in sorted(right - left)]}


BENCHES = {'trace': Bench('trace', 'solo', 'single-outline'),
           'changeover': Bench('changeover', 'flip', 'backing-reenactment')}


def inspect(pull, card):
    bench = BENCHES.get(pull.bench)
    if bench is None:
        raise BenchError(f'unrecognized bench {pull.bench}')
    bench.check_labels(pull, card)
    shortages, missing_marks = [], []
    for impression, face, backing in zip(pull.impressions, card.faces, card.backing):
        required = set(face.marks)
        received = set(impression.marks)
        absent = sorted(required - received)
        if absent:
            shortages.append(backing)
            missing_marks.append({'backing': backing, 'glyph': face.key,
                                  'missing': [point.wire() for point in absent]})
    return {'receipt': pull.receipt, 'envelope': pull.envelope, 'card': pull.card, 'bench': bench.name,
            'status': 'held' if shortages else 'pressed', 'shortages': shortages,
            'missing_marks': missing_marks,
            'product': None if shortages else bench.product(pull, card)}


def pocket(outcomes, card):
    records = [entry for entry in outcomes if entry['card'] == card.number]
    if not records:
        return {'card': card.number, 'status': 'waiting', 'receipt': None}
    accepted = next((row for row in records if row['status'] == 'pressed'), None)
    outcome = accepted or records[-1]
    return {'card': card.number, 'status': outcome['status'], 'receipt': outcome['receipt']}


def all_pockets(outcomes, envelope):
    by_card = {card.number: [] for card in envelope.cards}
    for entry in outcomes:
        if entry['card'] not in by_card:
            raise BenchError('an archived pull points outside the envelope')
        by_card[entry['card']].append(entry)
    results = []
    for card in envelope.cards:
        records = by_card[card.number]
        mark = pocket(records, card)
        mark['attempts'] = len(records)
        mark['bench'] = 'trace' if card.style == 'solo' else 'changeover'
        results.append(mark)
    return results
