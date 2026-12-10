"""Break down the paired register by actual sample and capability of the lamp."""
from collections import defaultdict
from dataclasses import dataclass, field

from .rollup import counts_as_rows, rate


@dataclass
class TrialPanel:
    matched: int = 0
    first_only: int = 0
    second_only: int = 0
    missed: int = 0
    changed: int = 0
    first_calls: dict = field(default_factory=lambda: defaultdict(int))
    second_calls: dict = field(default_factory=lambda: defaultdict(int))

    def mark(self, trial):
        first, second = trial.first == trial.truth, trial.second == trial.truth
        if first and second:
            self.matched += 1
        elif first:
            self.first_only += 1
        elif second:
            self.second_only += 1
        else:
            self.missed += 1
        self.changed += trial.first != trial.second
        self.first_calls[(trial.first,)] += 1
        self.second_calls[(trial.second,)] += 1

    def wire(self):
        total = self.matched + self.first_only + self.second_only + self.missed
        return {'trials': total, 'matched': self.matched, 'missed': self.missed,
                'correct_first_only': self.first_only, 'correct_second_only': self.second_only,
                'net_second_gain': rate(self.second_only - self.first_only, total),
                'changed_calls': self.changed, 'first': counts_as_rows(self.first_calls, ('call',)),
                'second': counts_as_rows(self.second_calls, ('call',))}


def truth_panel(review, catalog, lamp):
    panels = {label: TrialPanel() for label in sorted(catalog.glyphs)}
    for viewing in review.at_lamp(lamp):
        panels[viewing.truth].mark(viewing)
    return [{'truth': label, **panel.wire()} for label, panel in panels.items()]
