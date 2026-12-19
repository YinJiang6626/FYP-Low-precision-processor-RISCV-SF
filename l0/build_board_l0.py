"""Build a KV260 bitstream containing the minimal L0 SDOT image."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'verification/scripts'))
from run_tests import resolve_sources

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def brace(value):
    return '{' + str(value).replace('\\', '/') + '}'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image-dir', type=Path, default=ROOT/'artifacts/l0/sdot')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--simulation', type=Path,
                        help='required passing wrapper simulation for a full L0 image')
    parser.add_argument('--vivado', default=os.environ.get(
        'VIVADO', r'D:\AMDDesignTools\2026.2\Vivado\bin\vivado.bat'))
    args = parser.parse_args()
    image = args.image_dir.resolve()
    out = args.out.resolve()
    specification = json.loads((image/'expected.json').read_text())
    board_script = ROOT/('l0/build_board_full.tcl' if specification['test'] == 'l0_full'
                         else 'scripts/build_board.tcl')
    if specification['test'] == 'l0_full':
        if not args.simulation:
            raise SystemExit('full L0 board build requires --simulation DIR')
        sys.path.insert(0, str(ROOT/'l0/full'))
        from check import check
        check(image, args.simulation)
        if len(specification['signature']) > 512:
            raise SystemExit('signature exceeds the board capture RAM')
    if out.exists():
        raise SystemExit(f'output already exists: {out}')
    out.mkdir(parents=True)

    sources = resolve_sources('overlay_nn1', platform='fpga') + [
        ROOT/'rtl/platform/fpga/fyp_nn_system.sv',
        ROOT/'rtl/platform/fpga/fyp_board_capture.sv',
        ROOT/'rtl/platform/fpga/fyp_board_top.sv',
    ]
    include_dirs = [
        ROOT/'rtl/core/include', ROOT/'vendor/cv32e40p/rtl/include',
        ROOT/'vendor/cv32e40p/rtl/vendor/pulp_platform_common_cells/include',
    ]
    selected = set(sources)
    for directory in include_dirs:
        selected.update(path for path in directory.rglob('*') if path.is_file())
    selected.update((board_script, Path(__file__).resolve()))
    if specification['test'] == 'l0_full':
        software = json.loads((image/'build.json').read_text())
        selected.update(ROOT/path for path in software['sources'])
    records = [{'path': path.relative_to(ROOT).as_posix(), 'sha256': sha(path)}
               for path in sorted(selected)]
    memory = {name: sha(image/name)
              for name in ('imem.hex', 'dmem.hex', 'expected.json')}
    identity = json.dumps({'config': 'overlay_nn1', 'sources': records,
                           'memory': memory}, sort_keys=True).encode()
    build_id = hashlib.sha256(identity).hexdigest()[:8]
    for name in memory:
        shutil.copy2(image/name, out/name)
    manifest = {
        'config': 'overlay_nn1', 'test': specification['test'], 'build_id': build_id,
        'source_identity_sha256': hashlib.sha256(identity).hexdigest(),
        'sources': records, 'memory_sha256': memory, 'target_period_ns': 20,
        'status': 'BUILDING',
        'base_commit': subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
    }
    if specification['test'] == 'l0_full':
        shutil.copy2(image/'build.json', out/'software-build.json')
        manifest['software_build_sha256'] = sha(out/'software-build.json')
        manifest['simulation_run_sha256'] = sha(args.simulation/'run.json')
    values = {
        'board_sources': '[list ' + ' '.join(brace(path) for path in sources) + ']',
        'board_includes': '[list ' + ' '.join(brace(path)
                                              for path in dict.fromkeys(include_dirs)) + ']',
        'board_nn': '1', 'board_out': brace(out),
        'board_build_id': brace(build_id),
    }
    (out/'inputs.tcl').write_text(
        ''.join(f'set {key} {value}\n' for key, value in values.items()))
    (out/'build.json').write_text(json.dumps(manifest, indent=2) + '\n')
    command = [args.vivado, '-mode', 'batch', '-notrace', '-source',
               str(board_script), '-log', str(out/'vivado.log'),
               '-journal', str(out/'vivado.jou'), '-tclargs', str(out/'inputs.tcl')]
    with (out/'build.stdout.log').open('w') as log:
        code = subprocess.call(command, cwd=out, stdout=log,
                               stderr=subprocess.STDOUT)
    manifest['exit_code'] = code
    manifest['status'] = ('PASS' if code == 0 and (out/'board.bit').is_file()
                          else 'FAIL')
    if manifest['status'] == 'PASS':
        manifest['bitstream_sha256'] = sha(out/'board.bit')
        manifest['probes_sha256'] = sha(out/'board.ltx')
        manifest['implementation'] = json.loads((out/'implementation.json').read_text())
    (out/'build.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({key: value for key, value in manifest.items()
                      if key not in ('sources', 'memory_sha256')}, indent=2))
    return 0 if manifest['status'] == 'PASS' else 1

if __name__ == '__main__':
    raise SystemExit(main())
