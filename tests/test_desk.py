import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from shadowbench.desk.http import CounterServer
from shadowbench.desk.operator import Operator, demonstrate
from shadowbench.desk.probes import bench, fuzz

from tests.support import SAMPLES, copy_workshop, prepared, run_cli, source


class TestDesk(unittest.TestCase):
    def test_demo_reports_real_physical_pulls(self):
        with TemporaryDirectory() as directory:
            op = Operator(Path(directory) / 'counter.sqlite')
            output = demonstrate(op, SAMPLES)
            self.assertEqual(output['reports']['quiet']['pairs'], 16)
            self.assertEqual(output['reports']['loop']['excluded'], 3)
            self.assertEqual(len(output['trays']['solo']['pulls']), 3)
            self.assertTrue(all(row['product']['format'] == 'single-outline' for row in output['trays']['solo']['pulls']))
            self.assertTrue(all(row['product']['format'] == 'backing-reenactment' for row in output['trays']['flip']['pulls']))

    def test_cli_proves_materials_without_persistent_global_file(self):
        with TemporaryDirectory() as directory, patch('tempfile.tempdir', directory), patch.dict(os.environ):
            os.environ.pop('SHADOW_STORE', None)
            status, stdout, stderr = run_cli('fuzz', '--iterations', 3)
            self.assertEqual(status, 0, stderr)
            self.assertEqual(list(Path(directory).iterdir()), [])
        payload = json.loads(stdout)
        self.assertEqual(payload['passes'], 3)
        self.assertEqual(payload['valid_trials'], 16)

    def test_fixed_seed_proves_reordering_instead_of_using_report_only(self):
        self.assertEqual(fuzz(SAMPLES, 12, 72), fuzz(SAMPLES, 12, 72))
        self.assertEqual(fuzz(SAMPLES, 0, 72)['valid_trials'], 16)

    def test_bench_scales_complete_workloads_and_measures_p95(self):
        tiny = bench(SAMPLES, 2, 1)
        big = bench(SAMPLES, 2, 3)
        self.assertEqual(big['pairs'], 3 * tiny['pairs'])
        self.assertEqual(big['slips'], 3 * tiny['slips'])
        self.assertGreater(big['p95_ms'], 0)
        self.assertGreater(big['peak_bytes'], 0)
        self.assertGreater(big['slips_per_second'], 0)

    def test_workroom_copies_registered_shape_only_after_press(self):
        with prepared() as (path, _):
            op = Operator(path)
            pull = op.preview_pull('demo-flip', 'fish-leaf', 'ready')
            op.press(pull)
            self.assertEqual(op.print_copy('ready')['pages'], 2)
            self.assertEqual(op.alignment('ready')['faces'][0]['drawing'].count('x'), 3)
            self.assertEqual(op.dispatch_labels('demo-flip')['cutouts'], 6)
            self.assertEqual(op.proof('autumn', 'l')['printed'], 1)

    def test_http_register_press_and_read_in_real_request_cycle(self):
        with TemporaryDirectory() as directory:
            filename = Path(directory) / 'workshop.sqlite'
            copy_workshop(filename)
            with CounterServer(('127.0.0.1', 0), filename, quiet=True) as server:
                thread = Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True)
                thread.start()
                try:
                    home = f'http://127.0.0.1:{server.server_port}'

                    def read(route, data=None):
                        raw = None if data is None else json.dumps(data).encode()
                        with urlopen(Request(home + route, raw), timeout=2) as response:
                            return json.load(response)

                    self.assertTrue(read('/healthz')['ready'])
                    self.assertIn('/pull', read('/routes')['post'])
                    self.assertIn('/verify/{scene}', read('/routes')['get'])
                    self.assertEqual(
                        {row['lamp']: row['status'] for row in read('/verify/loop')['verification']},
                        {'fixed': 'pending', 'mist': 'approved'})
                    self.assertEqual(read('/materials/loop?lamp=mist')['direction_notes']['changed'], 12)
                    self.assertEqual(read('/envelope', source('solo-order.json'))['bundle']['envelope'], 'demo-solo')
                    self.assertEqual(read('/evidence/demo-solo')['cards'][0]['status'], 'approved')
                    self.assertEqual(read('/pull', source('fish-short.json'))['status'], 'held')
                    self.assertEqual(read('/tray/demo-solo')['pockets'][0]['status'], 'held')
                    self.assertEqual(read('/receipt/short-fish')['submitted']['bench'], 'trace')
                    with self.assertRaises(HTTPError) as invalid:
                        read('/materials/loop?lamp=mist&lamp=fixed')
                    invalid.exception.close()
                    self.assertEqual(invalid.exception.code, 400)
                    with self.assertRaises(HTTPError) as missing:
                        read('/outside')
                    missing.exception.close()
                    self.assertEqual(missing.exception.code, 404)
                finally:
                    server.shutdown()
                    thread.join(timeout=2)
