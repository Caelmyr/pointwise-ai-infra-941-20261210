"""Command line for the sample book, trial review and pressure benches."""
import argparse
import json
import os
from pathlib import Path
import sys

from .desk.operator import Operator, demonstrate, file_json, stock_examples
from .library.glyphs import BenchError


DEPOT = Path(__file__).resolve().parents[2] / 'sample_data'


def repetitions(value):
    parsed = int(value)
    if not 1 <= parsed <= 10000:
        raise argparse.ArgumentTypeError('iterations must be between 1 and 10000')
    return parsed


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument('--store', default=os.environ.get('SHADOW_STORE'), help='workroom SQLite file')
    root.add_argument('--samples', type=Path, default=DEPOT)
    commands = root.add_subparsers(dest='command', required=True)
    handlers = {
        'book': (('file',), lambda op, a: op.adopt(file_json(a.file))),
        'report': (('scene',), lambda op, a: op.report(a.scene)),
        'materials': (('scene', 'lamp?'), lambda op, a: op.materials(a.scene, a.lamp)),
        'envelope': (('file',), lambda op, a: op.prepare(file_json(a.file))),
        'verify': (('scene',), lambda op, a: op.verification(a.scene)),
        'evidence': (('envelope',), lambda op, a: op.envelope_evidence(a.envelope)),
        'sheet': (('envelope', 'card', 'receipt'), lambda op, a: op.preview_pull(a.envelope, a.card, a.receipt)),
        'pull': (('file',), lambda op, a: op.press(file_json(a.file))),
        'tray': (('envelope',), lambda op, a: op.tray(a.envelope)),
        'labels': (('envelope',), lambda op, a: op.dispatch_labels(a.envelope)),
        'alignment': (('receipt',), lambda op, a: op.alignment(a.receipt)),
        'print': (('receipt',), lambda op, a: op.print_copy(a.receipt)),
        'receipt': (('receipt',), lambda op, a: op.room.pull_record(a.receipt)),
        'proof': (('book', 'prefix?'), lambda op, a: op.proof(a.book, a.prefix or '')),
        'index': (('book',), lambda op, a: op.room.desk_index(a.book)),
        'stock': ((), lambda op, a: stock_examples(op, a.samples)),
        'demo': ((), lambda op, a: demonstrate(op, a.samples)),
        'record': (('book', 'file'), record),
    }
    for name, (positions, handler) in handlers.items():
        command = commands.add_parser(name)
        for position in positions:
            if position.endswith('?'):
                command.add_argument(position[:-1], nargs='?')
            else:
                command.add_argument(position)
        command.set_defaults(handler=handler)
    for name in ('bench', 'fuzz'):
        command = commands.add_parser(name)
        command.add_argument('--iterations', type=repetitions, default=30)
        if name == 'bench':
            command.add_argument('--scale', type=repetitions, default=8)
        if name == 'fuzz':
            command.add_argument('--seed', type=int, default=415)
    serve = commands.add_parser('serve')
    serve.add_argument('--host', default='127.0.0.1')
    serve.add_argument('--port', type=int, default=8080)
    return root


def record(operator, args):
    if args.file.endswith('.ndjson'):
        with open(args.file, encoding='utf-8') as source:
            return operator.record_lines(args.book, source)
    return operator.record(args.book, file_json(args.file))


def run(args, store):
    if args.command == 'bench':
        from .desk.probes import bench

        return bench(args.samples, args.iterations, args.scale)
    if args.command == 'fuzz':
        from .desk.probes import fuzz

        return fuzz(args.samples, args.iterations, args.seed)
    return args.handler(Operator(store), args)


def main(argv=None):
    root = parser()
    args = root.parse_args(argv)
    try:
        if args.command == 'serve':
            if not args.store:
                root.error('serve requires --store or SHADOW_STORE')
            from .desk.http import CounterServer

            with CounterServer((args.host, args.port), args.store) as counter:
                counter.serve_forever()
            return 0
        if args.store:
            result = run(args, args.store)
        elif args.command in {'demo', 'fuzz', 'bench'}:
            from tempfile import TemporaryDirectory

            with TemporaryDirectory(prefix='shadowbench-') as folder:
                result = run(args, Path(folder) / 'press.sqlite')
        else:
            root.error('this command requires --store or SHADOW_STORE')
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (BenchError, OSError, json.JSONDecodeError) as err:
        print(str(err), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
