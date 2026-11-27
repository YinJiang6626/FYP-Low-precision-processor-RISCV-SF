"""Build the minimal C-level L0 SDOT program without changing release scripts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def tool(prefix, name):
    suffix = '.exe' if os.name == 'nt' else ''
    candidate = prefix + name + suffix
    resolved = shutil.which(candidate)
    if not resolved and Path(candidate).is_file():
        resolved = candidate
    if not resolved:
        raise FileNotFoundError(f'missing tool: {candidate}')
    return resolved


def convert_verilog_image(text):
    memory = {}
    address = 0
    for line in text.splitlines():
        for token in line.split('//')[0].split():
            if token.startswith('@'):
                address = int(token[1:], 16)
                continue
            value = int(token, 16)
            if not 0 <= value <= 255:
                raise ValueError('objcopy image is not byte addressed')
            if not (0 <= address < 0x10000 or 0x10000000 <= address < 0x10010000):
                raise ValueError(f'image address outside IMEM/DMEM: {address:#x}')
            if address in memory:
                raise ValueError(f'overlapping image byte: {address:#x}')
            memory[address] = value
            address += 1
    images = []
    for base in (0, 0x10000000):
        images.append([
            sum(memory.get(address + byte, 0) << (8 * byte) for byte in range(4))
            for address in range(base, base + 0x10000, 4)
        ])
    return images


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=ROOT/'artifacts/l0/sdot')
    parser.add_argument('--prefix', default=os.environ.get('RISCV_GCC_PREFIX'))
    args = parser.parse_args()
    if not args.prefix:
        raise SystemExit('set RISCV_GCC_PREFIX or pass --prefix')

    gcc = tool(args.prefix, 'gcc')
    objcopy = tool(args.prefix, 'objcopy')
    objdump = tool(args.prefix, 'objdump')
    build_env = os.environ.copy()
    build_env['PATH'] = str(Path(gcc).parent) + os.pathsep + build_env.get('PATH', '')
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    common = ROOT/'verification/sw/common'
    source = ROOT/'verification/sw/tests/l0_sdot.c'
    elf = out/'test.elf'
    command = [
        gcc, '-march=rv32imc_zicsr', '-mabi=ilp32', '-mcmodel=medany',
        '-fno-use-linker-plugin',
        '-nostdlib', '-nostartfiles', '-ffreestanding', '-fno-builtin',
        '-fno-pic', '-fno-pie', '-msmall-data-limit=0', '-mno-relax', '-O2',
        '-I', str(common), '-T', str(common/'link.ld'),
        '-Wl,-Map='+str(out/'test.map'), str(common/'crt0.S'),
        str(common/'vectors.S'), str(source), '-o', str(elf),
    ]
    subprocess.run(command, check=True, env=build_env)
    byte_image = out/'image.bytes.hex'
    subprocess.run([objcopy, '-O', 'verilog', str(elf), str(byte_image)],
                   check=True, env=build_env)
    with (out/'test.disasm').open('w') as stream:
        subprocess.run([objdump, '-D', '-M', 'no-aliases', str(elf)],
                       check=True, stdout=stream, env=build_env)
    disassembly = (out/'test.disasm').read_text()
    custom_words = [int(match, 16) for match in
                    re.findall(r'^\s*[0-9a-f]+:\s+([0-9a-f]{8})\s',
                               disassembly, re.MULTILINE)
                    if int(match, 16) & 0x7f == 0x7b]
    isa = json.loads((ROOT/'verification/manifests/xpulpnn_isa.json').read_text())
    form = next(item for item in isa['forms'] if item['name'] == 'sdotsp.n')
    if len(custom_words) != 1 or custom_words[0] & form['mask'] != form['value']:
        raise ValueError(f'unexpected SDOT encoding(s): {[hex(x) for x in custom_words]}')
    for name, words in zip(('imem.hex', 'dmem.hex'),
                           convert_verilog_image(byte_image.read_text())):
        (out/name).write_text(''.join(f'{word:08x}\n' for word in words))

    expected = {'test': 'l0_sdot', 'isa': 'xpulpnn', 'signature': [65, 0x50415353]}
    (out/'expected.json').write_text(json.dumps(expected, indent=2)+'\n')
    manifest = {
        'status': 'PASS',
        'command': command,
        'toolchain': subprocess.check_output([gcc, '--version'], text=True,
                                             env=build_env).splitlines()[0],
        'elf_sha256': hashlib.sha256(elf.read_bytes()).hexdigest(),
        'imem_sha256': hashlib.sha256((out/'imem.hex').read_bytes()).hexdigest(),
        'dmem_sha256': hashlib.sha256((out/'dmem.hex').read_bytes()).hexdigest(),
        'expected': expected['signature'],
        'custom_instruction_word': f'{custom_words[0]:08x}',
        'custom_instruction_form': form['name'],
    }
    (out/'build.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps({'artifact': str(out), **manifest}, indent=2))


if __name__ == '__main__':
    main()
