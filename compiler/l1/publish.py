"""Publish compact real-tool evidence; no compiler binaries or build cache."""
import argparse
import json
from pathlib import Path
import shutil
from audit import audit,sha
from fetch_source import DEFAULT_WORK
from generate import HERE,ROOT

def publish(work,mc,smoke,simulation,out):
    result=json.loads((mc/'result.json').read_text());built=json.loads((smoke/'build.json').read_text());sim=json.loads((simulation/'run.json').read_text())
    if any(x['status']!='PASS' for x in [result,built,sim]):raise ValueError('all actual execution stages must pass before publishing')
    if out.exists():raise ValueError('output already exists; choose a fresh publication directory')
    first=out/'01_mc';second=out/'02_smoke';first.mkdir(parents=True);second.mkdir()
    for path in mc.iterdir():
        if path.is_file() and path.suffix in ('.json','.s','.o','.txt'):shutil.copy2(path,first/path.name)
    for name in ['l0.elf','l1.elf','l0.o','l1.o','l0.s','l0.disasm','l1.disasm','imem.hex','dmem.hex','expected.json','build.json']:
        shutil.copy2(smoke/name,second/name)
    for name in ['run.json','actual.hex','result_sv.json']:
        shutil.copy2(simulation/name,second/name)
    for source,name in [(work/'build.json','llvm-build.json'),(work/'source/_fyp_source.json','upstream-source.json'),
                        (work/'source/_fyp_l1.json','patched-source.json'),(work/'build/.ninja_log','ninja-build.txt')]:
        shutil.copy2(source,first/name)
    suffixes={'.py','.td','.s','.c','.test','.patch','.json'}
    sources={p.relative_to(ROOT).as_posix():sha(p) for p in HERE.rglob('*') if p.is_file() and p.suffix in suffixes}
    sources['verification/manifests/xpulpnn_isa.json']=sha(ROOT/'verification/manifests/xpulpnn_isa.json')
    files={p.relative_to(out).as_posix():sha(p) for p in out.rglob('*') if p.is_file()}
    release=dict(mc_status='PASS',smoke_status='PASS',physical_board='NOT_RUN',llvm_commit=result['llvm_commit'],
                 extension='xfypnn',forms=74,new_forms=72,legacy_forms=2,matrix_cases=3922,
                 mc_groups=len(result['checks']),lit_tests=4,smoke_cycles=sim['cycles'],
                 source_scope='L1 project sources plus frozen ISA manifest',sources_sha256=sources,files_sha256=files)
    (out/'release.json').write_text(json.dumps(release,indent=2)+'\n',encoding='utf-8',newline='\n')
    checked=audit(out)
    (out/'audit.json').write_text(json.dumps(checked,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(checked,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',type=Path,default=DEFAULT_WORK)
    p.add_argument('--mc',type=Path,default=ROOT/'artifacts/l1/mc');p.add_argument('--smoke',type=Path,default=ROOT/'artifacts/l1/smoke')
    p.add_argument('--simulation',type=Path,default=ROOT/'artifacts/l1/smoke-sim');p.add_argument('--out',type=Path,default=ROOT/'compiler_test/l1')
    a=p.parse_args();publish(a.work.resolve(),a.mc.resolve(),a.smoke.resolve(),a.simulation.resolve(),a.out.resolve())
