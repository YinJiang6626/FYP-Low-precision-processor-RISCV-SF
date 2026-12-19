"""Recompute published L1 evidence without running LLVM or proprietary tools."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from generate import HERE,ROOT,forms,mnemonic
from run_tests import matrix,section,parse_instructions

DEFAULT_EVIDENCE=ROOT/'compiler_test/l1'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def elf_images(path):
    data=path.read_bytes();section(path)  # Validate ELF class, endianness and machine first.
    offset=struct.unpack_from('<I',data,32)[0];size,count=struct.unpack_from('<HH',data,46)
    memory={}
    for i in range(count):
        sh=struct.unpack_from('<10I',data,offset+size*i)
        if not sh[2]&2 or sh[1]==8:continue
        start,address,length=sh[4],sh[3],sh[5]
        if start+length>len(data):raise ValueError('ELF allocated section exceeds file')
        for j,value in enumerate(data[start:start+length]):
            at=address+j
            if not (0<=at<0x10000 or 0x10000000<=at<0x10010000):raise ValueError('ELF allocated section outside platform memories')
            if at in memory:raise ValueError('overlapping allocated sections')
            memory[at]=value
    return [[sum(memory.get(base+i+b,0)<<(8*b) for b in range(4)) for i in range(0,0x10000,4)]
            for base in [0,0x10000000]]

def audit(directory=DEFAULT_EVIDENCE):
    directory=directory.resolve();release=json.loads((directory/'release.json').read_text())
    if release['mc_status']!='PASS' or release['smoke_status']!='PASS':raise ValueError('published L1 acceptance did not pass')
    for name,digest in release['files_sha256'].items():
        if sha(directory/name)!=digest:raise ValueError('published artifact changed: '+name)
    for name,digest in release['sources_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('L1 source changed since acceptance: '+name)
    mc=directory/'01_mc';smoke=directory/'02_smoke'
    lock=json.loads((HERE/'llvm.lock.json').read_text());report=json.loads((mc/'result.json').read_text())
    if report['status']!='PASS' or report['llvm_commit']!=lock['commit'] or report['patch_sha256']!=sha(HERE/'patches/0001-riscv-xfypnn-l1.patch'):
        raise ValueError('MC identity mismatch')
    if not report['checks'] or any(c['status']!='PASS' for c in report['checks']):raise ValueError('an MC check did not pass')
    build=json.loads((mc/'llvm-build.json').read_text());upstream=json.loads((mc/'upstream-source.json').read_text())
    patched=json.loads((mc/'patched-source.json').read_text())
    if sha(mc/'llvm-build.json')!=report['build_sha256'] or build['status']!='PASS':raise ValueError('LLVM build identity mismatch')
    if build['upstream_commit']!=lock['commit'] or patched['patch_sha256']!=report['patch_sha256']:
        raise ValueError('LLVM patch provenance mismatch')
    if upstream['archive_sha256']!=lock['archive_sha256'] or upstream['commit']!=lock['commit']:
        raise ValueError('LLVM upstream archive identity mismatch')
    for tool,record in build['tools'].items():
        if record['sha256']!=report['tools_sha256'][tool]:raise ValueError('LLVM tool hash mismatch: '+tool)
    cases=matrix()
    if json.loads((mc/'matrix.json').read_text())!=cases:raise ValueError('register matrix changed')
    golden=b''.join(c['word'].to_bytes(4,'little') for c in cases)
    if section(mc/'matrix.o')!=golden or section(mc/'l0-insn.o')!=golden:raise ValueError('L0/L1 object byte mismatch')
    expected=[(c['mnemonic'],c['operands']) for c in cases]
    if parse_instructions((mc/'disassembly.stdout.txt').read_text())!=expected:raise ValueError('disassembly operand mismatch')
    encoded=re.findall(r'encoding:\s*\[([^]]+)\]',(mc/'roundtrip.stdout.txt').read_text())
    if b''.join(bytes(int(v.strip(),16) for v in row.split(',')) for row in encoded)!=golden:
        raise ValueError('round-trip bytes mismatch')
    elf=ROOT/'compiler_test/l0/02_full/evidence/test.elf'
    if sha(elf)!=report['l0_elf_sha256']:raise ValueError('frozen L0 ELF changed')
    l0_addresses={int(m[1],16):int(m[2],16) for m in re.finditer(r'^\s*([0-9a-f]+):\s+([0-9a-f]{8})\s',
                    (elf.parent/'test.disasm').read_text(),re.M) if int(m[2],16)&127==123}
    dis={int(m[1],16):m[2] for m in re.finditer(r'^\s*([0-9a-f]+):\s+([^\n]+)',(mc/'frozen_l0_elf.stdout.txt').read_text(),re.M)}
    fs=forms()
    for address,value in l0_addresses.items():
        f=next(f for f in fs if value&f['mask']==f['value'])
        regs=[(value>>7)&31,(value>>15)&31]+([] if f['op']=='abs' else [(value>>20)&31])
        if parse_instructions(dis.get(address,''))!=[(mnemonic(f),regs)]:raise ValueError('frozen ELF instruction decode mismatch')
    built=json.loads((smoke/'build.json').read_text());sim=json.loads((smoke/'run.json').read_text())
    if built['status']!='PASS' or sim['status']!='PASS':raise ValueError('smoke build/simulation failed')
    if sha(smoke/'l1.elf')!=built['l1_elf_sha256']:raise ValueError('L1 smoke ELF changed')
    first,second=elf_images(smoke/'l0.elf'),elf_images(smoke/'l1.elf')
    if first!=second:raise ValueError('linked L0/L1 memories differ')
    for name,words,key in zip(['imem.hex','dmem.hex'],second,['imem_sha256','dmem_sha256']):
        if [int(x,16) for x in (smoke/name).read_text().split()]!=words:raise ValueError('ELF/ROM content mismatch: '+name)
        if sha(smoke/name)!=built[key] or sha(smoke/name)!=sim[key]:raise ValueError('simulation used a different image: '+name)
    actual=[int(x,16) for x in (smoke/'actual.hex').read_text().split()]
    if actual!=[65,0x50415353] or sim['signature_words']!=2:raise ValueError('smoke signature mismatch')
    folded=((actual[0]<<5)^actual[1])&0xffffffff
    if folded!=sim['signature']:raise ValueError('smoke signature fold mismatch')
    for path,digest in sim['sources_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('RTL changed since smoke simulation: '+path)
    return dict(status='PASS',scope='offline recomputation of published L1 evidence',forms=len(fs),matrix_cases=len(cases),
                mc_groups=len(report['checks']),l0_elf_sites=len(l0_addresses),smoke_words=actual,
                smoke_cycles=sim['cycles'],physical_board=release['physical_board'])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,default=DEFAULT_EVIDENCE)
    a=p.parse_args();print(json.dumps(audit(a.evidence),indent=2))
