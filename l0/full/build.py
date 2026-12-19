"""Build and audit the complete L0 C program without modifying hardware sources."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'l0'))
from build_l0 import convert_verilog_image,tool
sys.path.insert(0,str(ROOT/'verification/scripts'))
import riscv_toolchain
from generate import generate

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def audit(disassembly,forms):
    functions={};current=''
    for line in disassembly.splitlines():
        match=re.match(r'^[0-9a-f]+ <([^>]+)>:',line)
        if match: current=match[1];functions[current]=[]
        word=re.match(r'^\s*[0-9a-f]+:\s+([0-9a-f]{8})\s',line)
        if word and current:functions[current].append(int(word[1],16))
    words=[v for values in functions.values() for v in values if v&127==123]
    checked=[]
    for f in forms:
        matches=[v for v in words if v&f['mask']==f['value']]
        if not matches:raise ValueError('missing machine encoding: '+f['name'])
        checked.append(dict(name=f['name'],words=sorted(set(f'{v:08x}' for v in matches))))
    unknown=[hex(v) for v in words if not any(v&f['mask']==f['value'] for f in forms)]
    if unknown:raise ValueError(f'unexpected custom instructions: {unknown}')
    if 'lp_dot_scalar' in functions and any(v&127==123 for v in functions['lp_dot_scalar']):
        raise ValueError('scalar baseline contains a packed instruction')
    return checked

def build(out,prefix=None,opt='O2',host_cc=None):
    if not prefix:
        tc=riscv_toolchain.resolve()
        if tc:prefix=tc.prefix
    if not prefix:raise ValueError('set RISCV_GCC_PREFIX or pass --prefix')
    out=out.resolve();out.mkdir(parents=True,exist_ok=True)
    expected=generate(out)
    gcc=tool(prefix,'gcc');objcopy=tool(prefix,'objcopy');objdump=tool(prefix,'objdump')
    env=os.environ.copy();env['PATH']=str(Path(gcc).parent)+os.pathsep+env.get('PATH','')
    common=ROOT/'verification/sw/common'
    flags=['-std=c11','-Wall','-Wextra','-Werror','-'+opt,'-fno-tree-vectorize','-fno-tree-slp-vectorize',
           '-fno-lto','-fno-builtin','-I',str(HERE),'-I',str(out),'-I',str(common)]
    sources=[HERE/'reference.c',HERE/'kernels.c',HERE/'suite.c',out/'dispatch.c']
    command=[gcc,'-march=rv32imc_zicsr','-mabi=ilp32','-mcmodel=medany','-fno-use-linker-plugin',
             '-nostdlib','-nostartfiles','-ffreestanding','-fno-pic','-fno-pie','-msmall-data-limit=0','-mno-relax',
             *flags,'-T',str(common/'link.ld'),'-Wl,-Map='+str(out/'test.map'),
             str(common/'crt0.S'),str(common/'vectors.S'),*map(str,sources),'-o',str(out/'test.elf')]
    subprocess.run(command,check=True,env=env)
    subprocess.run([objcopy,'-O','verilog',out/'test.elf',out/'image.bytes.hex'],check=True,env=env)
    disasm=subprocess.check_output([objdump,'-d','-M','no-aliases',out/'test.elf'],text=True,env=env)
    (out/'test.disasm').write_text(disasm)
    checked=audit(disasm,expected['forms'])
    for name,words in zip(['imem.hex','dmem.hex'],convert_verilog_image((out/'image.bytes.hex').read_text())):
        (out/name).write_text(''.join(f'{v:08x}\n' for v in words))
    # Audit public helper constraints at the three optimization levels used by students.
    optimizations={}
    for level in ['O0','O2','O3']:
        obj=out/f'dispatch-{level}.o'
        subprocess.run([gcc,'-march=rv32imc_zicsr','-mabi=ilp32',*flags,'-'+level,'-c',out/'dispatch.c','-o',obj],check=True,env=env)
        text=subprocess.check_output([objdump,'-d','-M','no-aliases',obj],text=True,env=env)
        (out/f'dispatch-{level}.disasm').write_text(text)
        optimizations[level]=len(audit(text,expected['forms']))
    native={'status':'NOT_RUN','reason':'pass --host-cc with a native C compiler'}
    if host_cc:
        host_env=env.copy();host_env['PATH']=str(Path(host_cc).resolve().parent)+os.pathsep+host_env['PATH']
        host=out/('reference-host.exe' if os.name=='nt' else 'reference-host')
        host_command=[host_cc,*flags,'-DL0_HOST',str(HERE/'reference.c'),str(HERE/'suite.c'),'-o',str(host)]
        subprocess.run(host_command,check=True,env=host_env)
        native=json.loads(subprocess.check_output([host],text=True,env=host_env))
        (out/'native.json').write_text(json.dumps(native,indent=2)+'\n')
        if native['status']!='PASS':raise ValueError('native C reference check failed')
    tracked=[*HERE.glob('*.py'),*HERE.glob('*.c'),*HERE.glob('*.h'),*HERE.glob('*.tcl'),common/'crt0.S',common/'vectors.S',
             common/'link.ld',common/'xpulpnn.h',ROOT/'verification/manifests/xpulpnn_isa.json',
             *[ROOT/'verification/model'/n for n in ['packed.py','quant.py']]]
    manifest=dict(status='PASS',test='l0_full',optimization=opt,seed=expected['seed'],command=list(map(str,command)),
                  toolchain=subprocess.check_output([gcc,'--version'],text=True,env=env).splitlines()[0],
                  forms=checked,encoding_optimization_checks=optimizations,native=native,
                  signature_words=expected['signature_words'],
                  sources={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(set(tracked))},
                  files={n:sha(out/n) for n in ['test.elf','test.disasm','imem.hex','dmem.hex','expected.json','vectors.csv','vectors.h','dispatch.c']})
    (out/'build.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(dict(status='PASS',artifact=str(out),forms=len(checked),vectors=expected['signature'][3],
                          signature_words=expected['signature_words'],native=native),indent=2))
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'artifacts/l0/full')
    p.add_argument('--prefix',default=os.environ.get('RISCV_GCC_PREFIX'));p.add_argument('--opt',choices=['O0','O2','O3'],default='O2')
    p.add_argument('--host-cc');a=p.parse_args();build(a.out,a.prefix,a.opt,a.host_cc)
