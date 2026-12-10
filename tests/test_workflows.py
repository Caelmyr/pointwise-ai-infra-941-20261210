"""Round-trip field tests for the standalone workshop process."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from shadowbench.desk.operator import Operator
from shadowbench.dispatch.folder import pack
from shadowbench.library.glyphs import BenchError

from tests.support import copy_workshop, run_cli, sample_book, sample_scene, source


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

    def test_unverified_scene_cannot_release_its_envelope(self):
        order = source('solo-order.json')
        order['envelope'] = 'quiet-solo'
        order['scene'] = 'quiet'
        with self.assertRaisesRegex(BenchError, 'direction-not-rare'):
            self.workroom.prepare(order)
        # no partial envelope reached the archive
        with self.assertRaisesRegex(BenchError, 'absent'):
            self.workroom.room.envelope('quiet-solo')
        verify = self.workroom.verification('loop')['verification']
        self.assertEqual({row['lamp']: row['status'] for row in verify},
                         {'fixed': 'pending', 'mist': 'approved'})

    def test_evidence_tracks_supporting_slips_back_to_the_register(self):
        bundle = self.workroom.prepare(source('solo-order.json'))
        evidence = {row['card']: row for row in bundle['evidence']}
        fish = evidence['fish']
        self.assertEqual(fish['status'], 'approved')
        self.assertIn('p01-wb', fish['slips'])
        self.assertIn('p12-l', fish['slips'])
        via_route = self.workroom.envelope_evidence('demo-solo')['cards']
        self.assertEqual([row['status'] for row in via_route], ['approved', 'approved', 'approved'])

    def test_shifted_sheet_with_right_count_still_fails_required_mark_coverage(self):
        self.workroom.prepare(source('solo-order.json'))
        shifted = self.workroom.press(source('fish-shifted.json'))
        self.assertEqual(shifted['status'], 'held')
        self.assertEqual(shifted['missing_marks'],
                         [{'backing': 'white', 'glyph': 'fish', 'missing': [[2, 1]]}])
        # the tray holds it; no product leaves
        self.assertIsNone(shifted['product'])
        ready = self.workroom.preview_pull('demo-solo', 'fish', 'made-whole')
        self.assertEqual(self.workroom.press(ready)['status'], 'pressed')
        reopened = Operator(self.db).tray('demo-solo')['pockets'][0]
        self.assertEqual(reopened['receipt'], 'made-whole')
        # both the bad attempt and the repair remain readable after reopen
        record = Operator(self.db).room.pull_record('wrong-fish')
        self.assertEqual(record['outcome']['missing_marks'][0]['missing'], [[2, 1]])
        self.assertEqual(Operator(self.db).room.pull_record('made-whole')['outcome']['status'], 'pressed')

    def test_extra_grid_marks_are_allowed_when_required_marks_are_covered(self):
        self.workroom.prepare(source('solo-order.json'))
        pull = self.workroom.preview_pull('demo-solo', 'fish', 'extra-mark')
        pull['impressions'][0]['marks'].append([0, 0])
        outcome = self.workroom.press(pull)
        self.assertEqual(outcome['status'], 'pressed')
        self.assertEqual(len(outcome['product']['outline']['marks']), 4)

    def test_flip_faces_are_checked_independently(self):
        self.workroom.prepare(source('flip-order.json'))
        pull = self.workroom.preview_pull('demo-flip', 'fish-leaf', 'split-short')
        pull['impressions'][1]['marks'].pop()
        outcome = self.workroom.press(pull)
        self.assertEqual(outcome['status'], 'held')
        self.assertEqual(outcome['shortages'], ['linen'])
        self.assertEqual(outcome['missing_marks'][0]['backing'], 'linen')
        # covering the missing point on the second face releases the double-sided product
        repair = self.workroom.preview_pull('demo-flip', 'fish-leaf', 'split-whole')
        pressed = self.workroom.press(repair)
        self.assertEqual(pressed['status'], 'pressed')
        self.assertEqual(pressed['product']['format'], 'backing-reenactment')

    def test_fixed_lamp_envelope_stays_pending_without_verification(self):
        from shadowbench.press import matching_pull

        data = source('flip-order.json')
        data['cards'][0]['lamp'] = 'fixed'
        with self.assertRaisesRegex(BenchError, 'fixed-lamp'):
            self.workroom.prepare(data)
        # the fixed lamp's natural backing order is still pinned on the card
        folder = pack(data, sample_book(), sample_scene())
        pull = matching_pull(folder, folder.card('fish-leaf'), 'fixed-scan')
        self.assertEqual([face['backing'] for face in pull.wire()['impressions']], ['red', 'linen'])
