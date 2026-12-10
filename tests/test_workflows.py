"""Round-trip field tests for the standalone workshop process."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from shadowbench.desk.operator import Operator
from shadowbench.library.glyphs import BenchError

from tests.support import copy_workshop, run_cli, source


class TestWorkflows(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root / 'lesson.sqlite'
        copy_workshop(self.db)
        self.workroom = Operator(self.db)

    def write(self, name, payload):
        path = self.root / f'{name}.json'
        path.write_text(json.dumps(payload), encoding='utf-8')
        return path

    def test_cli_reopen_reads_masks_slips_truth_and_raw_call_directions(self):
        process = subprocess.run([sys.executable, '-m', 'shadowbench', '--store', str(self.db),
                                  'materials', 'loop', 'mist'], capture_output=True, text=True, timeout=5)
        self.assertEqual(process.returncode, 0, process.stderr)
        report = json.loads(process.stdout)
        reading = report['review']['viewings'][0]
        self.assertEqual(reading['first_slips'], ['p01-w', 'p01-wb'])
        self.assertEqual(reading['truth'], 'cloud')
        self.assertEqual(report['exceptions']['count'], 3)
        self.assertEqual(report['direction_notes']['changed'], 12)
        self.assertEqual(self.workroom.report('quiet')['first']['calls'],
                         self.workroom.report('loop')['first']['calls'])

    def test_flip_second_shortage_does_not_block_other_cards_in_same_envelope(self):
        folder = source('flip-order.json')
        self.workroom.prepare(folder)
        short = self.workroom.preview_pull('demo-flip', 'fish-leaf', 'short-leaf')
        short['impressions'][1]['marks'].pop()
        stopped = self.workroom.press(short)
        self.assertEqual(stopped['shortages'], ['linen'])
        self.assertEqual(stopped['status'], 'held')
        independent = self.workroom.preview_pull('demo-flip', 'leaf-bird', 'two-complete')
        self.assertEqual(self.workroom.press(independent)['status'], 'pressed')
        pockets = Operator(self.db).tray('demo-flip')['pockets']
        self.assertEqual([entry['status'] for entry in pockets], ['held', 'pressed', 'waiting'])

    def test_workshop_permissions_follow_the_original_envelope(self):
        self.workroom.prepare(source('solo-order.json'))
        self.workroom.prepare(source('flip-order.json'))
        attempted = self.workroom.preview_pull('demo-flip', 'fish-leaf', 'try-half')
        attempted['bench'] = 'trace'
        attempted['impressions'].pop()
        path = self.write('half', attempted)
        status, stdout, stderr = run_cli('--store', self.db, 'pull', path)
        self.assertEqual(status, 2)
        self.assertEqual(stdout, '')
        self.assertIn('takes solo', stderr)
        self.assertEqual(self.workroom.tray('demo-flip')['pulls'], [])
        self.assertEqual(self.workroom.tray('demo-solo')['pulls'], [])
        labels = self.workroom.dispatch_labels('demo-flip')
        self.assertEqual(labels['faces_by_card']['fish-leaf'], 2)
        self.assertIn('white/鱼 → linen/叶', labels['print'])

    def test_adopting_a_second_catalog_does_not_reassign_the_active_scene(self):
        self.workroom.prepare(source('solo-order.json'))
        alternative = source('book.json')
        alternative['book'] = 'spring'
        alternative['glyphs'][0]['marks'][0] = [5, 4]
        adopted = self.workroom.adopt(alternative)
        self.assertEqual(adopted['book'], 'spring')
        self.assertEqual(self.workroom.room.desk_index('spring')['scenes'], [])
        self.assertEqual(self.workroom.room.desk_index('autumn')['scenes'][0], {'scene': 'loop', 'envelopes': 1})
        pull = self.workroom.preview_pull('demo-solo', 'fish', 'issued')
        self.assertIn([1, 1], pull['impressions'][0]['marks'])
        self.assertNotIn([5, 4], pull['impressions'][0]['marks'])

    def test_file_roundtrip_after_an_unrelated_error(self):
        self.workroom.prepare(source('solo-order.json'))
        path = self.write('first', source('fish-short.json'))
        first = self.workroom.press(source('fish-short.json'))
        self.assertEqual(first['status'], 'held')
        self.assertEqual(Operator(self.db).room.pull_record('short-fish')['outcome'], first)
        wrong = json.loads(path.read_text())
        wrong['impressions'][0]['backing'] = 'linen'
        with self.assertRaisesRegex(BenchError, 'different content'):
            self.workroom.press(wrong)
        good = self.workroom.preview_pull('demo-solo', 'fish', 'second-fish')
        Operator(self.db).press(good)
        printed = Operator(self.db).print_copy('second-fish')
        self.assertEqual(printed['pages'], 1)
        self.assertEqual(printed['copy'].count('■'), 3)
        self.assertEqual(Operator(self.db).tray('demo-solo')['pockets'][0]['attempts'], 2)

    def test_fixed_lamp_and_swappable_lamp_respect_distinct_backing_order(self):
        data = source('flip-order.json')
        data['cards'][0]['lamp'] = 'fixed'
        self.workroom.prepare(data)
        issue = self.workroom.preview_pull('demo-flip', 'fish-leaf', 'fixed-scan')
        self.assertEqual([face['backing'] for face in issue['impressions']], ['red', 'linen'])
        returned = self.workroom.press(issue)
        self.assertEqual(returned['product']['from']['backing'], 'red')
        self.assertEqual(returned['product']['to']['backing'], 'linen')
        self.assertEqual(self.workroom.print_copy('fixed-scan')['pages'], 2)
