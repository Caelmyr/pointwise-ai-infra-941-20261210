"""Join viewing slips by physical trial, keeping exclusions observable."""
from collections import defaultdict
from dataclasses import dataclass

from .sheet import Read


@dataclass(frozen=True)
class Exclusion:
    trial: str
    lamp: str
    reason: str
    slips: tuple[str, ...]

    def wire(self):
        return {'trial': self.trial, 'lamp': self.lamp, 'reason': self.reason, 'slips': list(self.slips)}


@dataclass(frozen=True)
class Viewing:
    trial: str
    lamp: str
    truth: str
    first: str
    second: str
    first_slips: tuple[str, ...]
    second_slips: tuple[str, ...]
    swappable: bool

    def wire(self):
        return {'trial': self.trial, 'lamp': self.lamp, 'truth': self.truth,
                'first': self.first, 'second': self.second, 'swappable': self.swappable,
                'first_slips': list(self.first_slips), 'second_slips': list(self.second_slips)}


def agree(entries: list[Read]):
    return len({row.call for row in entries}) == 1


def join_trial(trial, lamp, rows):
    by_backing = defaultdict(list)
    for row in rows:
        by_backing[row.backing].append(row)
    front, reverse = by_backing[lamp.first], by_backing[lamp.second]
    truth = {row.truth for row in rows}
    reason = ''
    if len(truth) > 1:
        reason = 'truth-disagrees'
    elif not front or not reverse:
        reason = 'missing-backing'
    elif not agree(front) or not agree(reverse):
        reason = 'multiple-calls'
    elif front[0].call is None or reverse[0].call is None:
        reason = 'blank-call'
    if reason:
        return Exclusion(trial, lamp.key, reason, tuple(row.slip for row in rows))
    return Viewing(trial, lamp.key, front[0].truth, front[0].call, reverse[0].call,
                   tuple(row.slip for row in front), tuple(row.slip for row in reverse), lamp.swappable)


@dataclass(frozen=True)
class Review:
    scene: str
    viewings: tuple[Viewing, ...]
    exclusions: tuple[Exclusion, ...]

    @classmethod
    def build(cls, sheet, catalog):
        groups = defaultdict(list)
        for slip in sheet.reads:
            groups[slip.lamp, slip.trial].append(slip)
        pairs, exclusions = [], []
        for (lamp, trial), rows in sorted(groups.items()):
            outcome = join_trial(trial, catalog.lamp(lamp), rows)
            if isinstance(outcome, Exclusion):
                exclusions.append(outcome)
            else:
                pairs.append(outcome)
        return cls(sheet.name, tuple(pairs), tuple(exclusions))

    def at_lamp(self, key):
        return (pair for pair in self.viewings if pair.lamp == key)

    def wire(self):
        return {'scene': self.scene, 'viewings': [pair.wire() for pair in self.viewings],
                'exclusions': [item.wire() for item in self.exclusions]}
