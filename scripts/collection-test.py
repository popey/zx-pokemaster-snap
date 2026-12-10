#!/usr/bin/env python3
"""Exercise the real collection engine against an owned database and file bytes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', type=Path, default=os.environ.get('SNAP'))
parser.add_argument('--results', type=Path, required=True)
parser.add_argument('--native', action='store_true')
parser.add_argument('--expected-hashes', type=Path,
                    default=Path(__file__).resolve().parents[1] / 'tests/collection-source.json')
args = parser.parse_args()
if not args.source:
    parser.error('--source is required outside a snap')
source = args.source.resolve()
results = args.results.resolve()
results.mkdir(parents=True, exist_ok=True)
if not args.native:
    assert source == Path(os.environ['SNAP']).resolve()
result = {'passed': False, 'installed_snap': not args.native, 'checks': [], 'cases': {}}
expected_hashes = json.loads(args.expected_hashes.read_text())
old_cwd = Path.cwd()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(directory):
    return {str(p.relative_to(directory)): digest(p) for p in sorted(directory.rglob('*')) if p.is_file()}


try:
    result['source_hashes'] = {name: digest(source / name) for name in expected_hashes['sha256']}
    assert result['source_hashes'] == expected_hashes['sha256'], 'Application source does not match reviewed fixture policy'
    with tempfile.TemporaryDirectory(prefix='zx-collection-check-', dir=Path.home()) as temporary:
        root = Path(temporary)
        os.chdir(root)
        # Copy only the schema, never catalogue rows or a user's database.
        with sqlite3.connect(f'file:{source}/pokemaster.db?mode=ro', uri=True) as template, sqlite3.connect('pokemaster.db') as owned:
            for table in ('game', 'game_release', 'game_file'):
                sql = template.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", [table]).fetchone()[0]
                owned.execute(sql)
        for name in ('publisher_aliases.csv', 'game_name_aliases.csv'):
            (root / name).write_text('')
        sys.path.insert(0, str(source))
        from classes import sorter as engine
        from classes.game import Game
        from classes.game_release import GameRelease
        from classes.game_file import GameFile
        from classes.cheat import Cheat
        assert Path(engine.__file__).resolve() == source / 'classes/sorter.py'
        result['engine_sha256'] = digest(Path(engine.__file__))
        payloads = {'source-alpha.tap': b'original alpha fixture bytes',
                    'duplicate-alpha.tap': b'original alpha fixture bytes',
                    'source-zebra.z80': b'original zebra fixture bytes'}
        seeds = root / 'seeds'
        seeds.mkdir()
        for name, content in payloads.items():
            (seeds / name).write_bytes(content)
        for identity, title, filename in [(9999001, 'Alpha Fixture', 'source-alpha.tap'),
                                          (9999002, 'Zebra Fixture', 'source-zebra.z80')]:
            path = seeds / filename
            game = Game(name=title, zxdb_id=identity)
            game.year, game.publisher, game.author = 2026, 'Fixture Studio', 'Fixture Author'
            game.machine_type, game.language, game.genre = '48K', 'en', 'Arcade Game'
            release = GameRelease(game=game)
            release.files = [GameFile(str(path), size=path.stat().st_size, game=game, release=release)]
            game.releases = [release]
            cheat = Cheat('Owned change')
            cheat.addPoke(40000, 42)
            game.cheats = [cheat]
            engine.db.addGame(game)
        engine.db.commit()
        expected_payloads = {
            'a/Alpha Fixture (2026)(Fixture Studio).tap': payloads['source-alpha.tap'],
            'z/Zebra Fixture (2026)(Fixture Studio).z80': payloads['source-zebra.z80'],
        }
        expected_pok = b'NOwned change\nZ 8 40000 42 0\nY'

        def run_case(name, delete=False, subfolders=True, fail=False):
            case = root / name
            inp = case / 'input'
            inp.mkdir(parents=True)
            for filename, content in payloads.items():
                (inp / filename).write_bytes(content)
                (inp / (Path(filename).stem + '.pok')).write_bytes(b'owned original sidecar')
                (inp / 'POKES').mkdir(exist_ok=True)
                (inp / 'POKES' / (Path(filename).stem + '.pok')).write_bytes(b'owned original subfolder sidecar')
            before = snapshot(inp)
            output = case / 'output'
            if fail:
                output.write_bytes(b'owned destination blocker')
            sorter = engine.Sorter(input_locations=[str(inp)], output_location=str(output),
                                   output_folder_structure='{Letter}', cache=False,
                                   delete_source_files=delete,
                                   place_pok_files_in_pokes_subfolders=subfolders)
            sorter.sortFiles()
            after = snapshot(inp)
            case_result = {'source_before': before, 'source_after': after,
                           'files_sorted': sorter.files_sorted, 'files_skipped': sorter.files_skipped,
                           'errors': sorter.errors}
            result['cases'][name] = case_result
            if fail:
                assert before == after, 'Copy failure deleted or changed source files'
                assert output.read_bytes() == b'owned destination blocker'
                assert sorter.files_sorted == 0 and sorter.files_skipped == 2
                assert 'NotADirectoryError' in sorter.errors
                return
            assert not sorter.errors, sorter.errors
            assert sorter.files_sorted == 2 and sorter.files_skipped == 0
            expected = dict(expected_payloads)
            for path in expected_payloads:
                path = Path(path)
                pok = path.with_suffix('.pok')
                if subfolders:
                    pok = path.parent / 'POKES' / pok.name
                expected[str(pok)] = expected_pok
            actual = {str(p.relative_to(output)): p.read_bytes() for p in output.rglob('*') if p.is_file()}
            assert actual == expected, (actual, expected)
            if delete:
                assert not after, f'Deletion mode left source/duplicate sidecars: {after}'
            else:
                assert before == after, 'Copy mode changed the input collection'
            case_result['output_hashes'] = snapshot(output)
            shutil.copytree(output, results / name, dirs_exist_ok=True)

        run_case('copy-with-pok-subfolders')
        run_case('copy-with-pok-alongside', subfolders=False)
        run_case('delete-after-success', delete=True)
        run_case('failed-copy-preserves-all-inputs', delete=True, fail=True)
        engine.db.conn.close()
        result['checks'] = ['owned catalogue lookup and deterministic sorting/renaming',
                            'duplicate input becomes one output', 'exact POK bytes in both placements',
                            'copy mode preserves all inputs', 'successful deletion includes duplicate sidecars',
                            'failed copying preserves all source bytes and reports zero sorted files']
        result['passed'] = True
finally:
    os.chdir(old_cwd)
    (results / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
print('ZX Pokemaster collection checks passed')
