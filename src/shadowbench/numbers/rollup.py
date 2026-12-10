"""Public totals for the clerk's registered trials."""
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction


def counts_as_rows(counter, names):
    return [{**dict(zip(names, key)), 'count': count} for key, count in sorted(counter.items())]


def rate(numerator, denominator):
    if not denominator:
        return None
    value = Fraction(numerator, denominator)
    return {'n': value.numerator, 'd': value.denominator}


@dataclass
class BackingTotals:
    labels: Counter = field(default_factory=Counter)
    confusion: Counter = field(default_factory=Counter)
    correct: int = 0

    def count(self, truth, call):
        self.labels[call] += 1
        self.confusion[truth, call] += 1
        self.correct += truth == call

    def wire(self, total):
        return {'calls': dict(sorted(self.labels.items())), 'correct': self.correct,
                'accuracy': rate(self.correct, total),
                'confusion': counts_as_rows(self.confusion, ('truth', 'call'))}


@dataclass
class LampTotals:
    first: BackingTotals = field(default_factory=BackingTotals)
    second: BackingTotals = field(default_factory=BackingTotals)
    paired: Counter = field(default_factory=Counter)
    confusion: Counter = field(default_factory=Counter)
    total: int = 0

    def add(self, observation):
        self.first.count(observation.truth, observation.first)
        self.second.count(observation.truth, observation.second)
        self.paired[observation.truth == observation.first, observation.truth == observation.second] += 1
        self.confusion[observation.first, observation.second] += 1
        self.total += 1

    def wire(self):
        return {'pairs': self.total, 'first': self.first.wire(self.total), 'second': self.second.wire(self.total),
                'accuracy_changes': counts_as_rows(self.paired, ('correct_first', 'correct_second'))}


def summarize(review, catalog):
    totals = LampTotals()
    lamps = {name: LampTotals() for name in sorted(catalog.lamps)}
    for pair in review.viewings:
        totals.add(pair)
        lamps[pair.lamp].add(pair)
    return {'scene': review.scene, 'excluded': len(review.exclusions), **totals.wire(),
            'lamps': {key: totals.wire() for key, totals in lamps.items()}}


def call_table(review, lamp):
    totals = LampTotals()
    for pair in review.at_lamp(lamp):
        totals.add(pair)
    return counts_as_rows(totals.confusion, ('first', 'second'))
