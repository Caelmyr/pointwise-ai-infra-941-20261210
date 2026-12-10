"""Direction and support of observed call pairs for manual review."""
from collections import defaultdict
from dataclasses import dataclass

from ..library import BenchError


@dataclass
class Direction:
    low: str
    high: str
    low_first: list
    high_first: list

    @property
    def total(self):
        return len(self.low_first) + len(self.high_first)

    @property
    def difference(self):
        return len(self.low_first) - len(self.high_first)

    def wire(self):
        return {'calls': [self.low, self.high], 'low_to_high': sorted(self.low_first),
                'high_to_low': sorted(self.high_first), 'count': self.total, 'difference': self.difference}


def direction_ledger(review, catalog, lamp=None):
    keys = [catalog.lamp(lamp).key] if lamp is not None else sorted(catalog.lamps)
    output = []
    for key in keys:
        bins = {}
        same = 0
        used = 0
        for pair in review.at_lamp(key):
            if pair.first == pair.second:
                same += 1
                continue
            first, second = sorted((pair.first, pair.second))
            direction = bins.setdefault((first, second), Direction(first, second, [], []))
            chosen = direction.low_first if pair.first == first else direction.high_first
            chosen.append(pair.trial)
            used += 1
        output.append({'lamp': key, 'swappable': catalog.lamp(key).swappable, 'same': same, 'changed': used,
                       'directions': [bins[pair].wire() for pair in sorted(bins)]})
    return output


def by_trial(review, lamp):
    return {pair.trial: pair.truth for pair in review.at_lamp(lamp)}


def locate_trials(truths, identifiers):
    seen = defaultdict(list)
    for trial in sorted(set(identifiers)):
        truth = truths.get(trial)
        if truth is None:
            raise BenchError(f'trials absent from the lamp: {trial}')
        seen[truth].append(trial)
    return dict(sorted(seen.items()))


def trial_index(review, identifiers, lamp):
    return locate_trials(by_trial(review, lamp), identifiers)


def readout(review, catalog, lamp):
    """Join the counter's manual direction notes back to the truth slips."""
    table = direction_ledger(review, catalog, lamp)[0]
    truths = by_trial(review, lamp)
    for row in table['directions']:
        for field in ('low_to_high', 'high_to_low'):
            row[f'{field}_truth'] = locate_trials(truths, row[field])
    return table
