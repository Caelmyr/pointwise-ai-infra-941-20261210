"""Loopback report and receipt counter for a classroom operator."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import parse_qs, urlparse

from .operator import Operator
from ..library import BenchError


MAX_BODY = 1024 * 1024


def endpoint(op, path, query):
    parts = path.strip('/').split('/')
    if parts in (['healthz'], ['health']):
        return {'counter': 'shadowbench', 'ready': True}
    if parts == ['routes']:
        return {'get': ['/healthz', '/report/{scene}', '/verify/{scene}', '/materials/{scene}',
                        '/evidence/{envelope}', '/tray/{envelope}',
                        '/labels/{envelope}', '/print/{receipt}', '/receipt/{receipt}'],
                'post': ['/book', '/scene/{book}', '/envelope', '/pull']}
    if len(parts) == 2 and parts[0] == 'verify':
        return op.verification(parts[1])
    if len(parts) == 2 and parts[0] == 'evidence':
        return op.envelope_evidence(parts[1])
    if len(parts) == 2 and parts[0] == 'labels':
        return op.dispatch_labels(parts[1])
    if len(parts) == 2 and parts[0] == 'print':
        return op.print_copy(parts[1])
    if len(parts) == 2 and parts[0] == 'receipt':
        return op.room.pull_record(parts[1])
    if len(parts) == 2 and parts[0] == 'report':
        return op.report(parts[1])
    if len(parts) == 2 and parts[0] == 'materials':
        lamps = query.get('lamp', [])
        if len(lamps) > 1:
            raise BenchError('only one lamp may be selected')
        return op.materials(parts[1], lamps[0] if lamps else None)
    if len(parts) == 2 and parts[0] == 'tray':
        return op.tray(parts[1])
    raise LookupError(path)


def submission(op, path, payload):
    if path == '/envelope':
        return op.prepare(payload)
    if path == '/pull':
        return op.press(payload)
    if path == '/book':
        return op.adopt(payload)
    if path.startswith('/scene/'):
        return op.record(path.removeprefix('/scene/'), payload)
    raise LookupError(path)


class CounterRequest(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        if not self.server.quiet:
            super().log_message(format, *args)

    def reply(self, code, payload):
        wire = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(wire)))
        self.end_headers()
        self.wfile.write(wire)

    def operation(self, action):
        try:
            result = action()
        except LookupError:
            self.reply(404, {'error': 'unknown station path'})
        except (BenchError, json.JSONDecodeError, UnicodeDecodeError) as err:
            self.reply(400, {'error': str(err)})
        else:
            self.reply(200, result)

    def do_GET(self):
        target = urlparse(self.path)
        self.operation(lambda: endpoint(self.server.operator, target.path, parse_qs(target.query)))

    def read_body(self):
        length = self.headers.get('Content-Length', '')
        if not length.isascii() or not length.isdecimal() or len(length) > len(str(MAX_BODY)):
            raise BenchError('send a bounded JSON body with Content-Length')
        count = int(length)
        if not 0 < count <= MAX_BODY:
            raise BenchError('JSON submission exceeds the counter or is empty')
        self.connection.settimeout(5)
        try:
            payload = self.rfile.read(count)
        except TimeoutError as err:
            raise BenchError('the JSON body was not completed') from err
        if len(payload) != count:
            raise BenchError('truncated JSON submission')
        return json.loads(payload)

    def do_POST(self):
        path = urlparse(self.path).path
        self.operation(lambda: submission(self.server.operator, path, self.read_body()))


class CounterServer(ThreadingHTTPServer):
    def __init__(self, address, filename, quiet=False):
        self.operator = Operator(filename)
        self.quiet = quiet
        super().__init__(address, CounterRequest)
