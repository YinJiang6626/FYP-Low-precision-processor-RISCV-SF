"""Run a minimal or full L0 image through the complete FPGA wrapper in XSim."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/'verification/scripts'
sys.path.insert(0, str(SCRIPTS))
from run_tests import invoke, resolve_sources


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image-dir', type=Path, default=ROOT/'artifacts/l0/sdot')
    parser.add_argument('--out', type=Path, default=ROOT/'artifacts/l0/system-sim')
    parser.add_argument('--vivado-bin', type=Path,
                        default=Path(r'D:\AMDDesignTools\2026.2\Vivado\bin'))
    parser.add_argument('--max-cycles', type=int, default=5000000)
    args = parser.parse_args()
    image = args.image_dir.resolve()
    out = args.out.resolve()
    vivado = args.vivado_bin.resolve()
    if out.exists():
        raise SystemExit(f'output already exists; choose a fresh --out: {out}')
    out.mkdir(parents=True)
    meta = {'config': 'overlay_nn1', 'test': 'l0_sdot',
            'scope': 'complete FPGA wrapper simulation', 'status': 'RUNNING'}
    try:
        for name in ('imem.hex', 'dmem.hex', 'expected.json'):
            shutil.copy2(image/name, out/name)
        specification = json.loads((out/'expected.json').read_text())
        expected = specification['signature']
        mask = specification.get('mask', [0xffffffff]*len(expected))
        if not 0 < len(expected) <= 16384 or len(mask) != len(expected):
            raise ValueError('invalid signature length or mask')
        digest_words = specification.get('digest_words', len(expected))
        meta['test'] = specification['test']
        padding = [0] * (16384-len(expected))
        (out/'expected.hex').write_text(
            ''.join(f'{value:08x}\n' for value in expected+padding))
        (out/'expected_mask.hex').write_text(
            ''.join(f'{value:08x}\n' for value in mask+padding))

        sources = resolve_sources('overlay_nn1', platform='fpga')
        sources += [ROOT/'rtl/platform/fpga/fyp_nn_system.sv',
                    ROOT/'verification/tb/tb_fyp_nn_system.sv']
        meta['sources_sha256'] = {path.relative_to(ROOT).as_posix(): sha(path) for path in sources}
        meta['expected_sha256'] = sha(out/'expected.json')
        glbl = vivado.parent/'data/verilog/src/glbl.v'
        if not glbl.is_file():
            raise FileNotFoundError(f'Vivado glbl.v not found: {glbl}')
        (out/'sources.prj').write_text(
            ''.join(f'sv xil_defaultlib "{path.as_posix()}"\n'
                    for path in sources if path.exists()) +
            f'verilog xil_defaultlib "{glbl.as_posix()}"\n')
        include_dirs = [ROOT/'rtl/core/include', ROOT/'vendor/cv32e40p/rtl/include',
                        ROOT/'vendor/cv32e40p/rtl/vendor/pulp_platform_common_cells/include']
        compile_command = [vivado/'xvlog.bat', '--sv', '--prj', 'sources.prj']
        for directory in include_dirs:
            compile_command += ['-i', directory]
        compile_command += ['-d', 'FYP_OVERLAY']
        invoke(compile_command, out, 'xvlog.stdout.log')
        (out/'xelab.args').write_text(
            '--generic_top "NN_ENABLE=1"\n'
            f'--generic_top "EXPECTED_WORDS={len(expected)}"\n'
            f'--generic_top "DIGEST_WORDS={digest_words}"\n'
            f'--generic_top "MAX_CYCLES={args.max_cycles}"\n')
        invoke([vivado/'xelab.bat', 'xil_defaultlib.tb_fyp_nn_system',
                'xil_defaultlib.glbl', '-L', 'unisims_ver', '--file', 'xelab.args',
                '--mt', '2', '--snapshot', 'wrapper'], out, 'xelab.stdout.log')
        (out/'run.tcl').write_text('run all\nquit\n')
        invoke([vivado/'xsim.bat', 'wrapper', '--tclbatch', 'run.tcl'],
               out, 'xsim.stdout.log')
        result = json.loads((out/'result_sv.json').read_text())
        if result['status'] != 'PASS':
            raise ValueError('wrapper did not pass')
        meta.update(result, image_origin=str(image), imem_sha256=sha(out/'imem.hex'),
                    dmem_sha256=sha(out/'dmem.hex'))
        print(json.dumps({'artifact': str(out), **result}, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        meta.update(status='FAIL', error=str(error))
        print(str(error), file=sys.stderr)
        return 1
    finally:
        (out/'run.json').write_text(json.dumps(meta, indent=2)+'\n')


if __name__ == '__main__':
    raise SystemExit(main())
