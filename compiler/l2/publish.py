"""Publish compact compiler/RTL evidence and verify it without external tools."""
import argparse
import json
from pathlib import Path
import shutil
from fetch_source import DEFAULT_WORK,sha
from generate import HERE,ROOT,write
from fixtures import expected
from audit import audit,benchmark_report,summary

def publish(work,codegen,target,simulation,host,out):
    for p,n in [(codegen,'result.json'),(target,'build.json'),(simulation,'run.json'),(host,'host.json')]:
        if json.loads((p/n).read_text())['status']!='PASS':raise ValueError('stage did not pass: '+str(p))
    if out.exists():raise ValueError('publication directory already exists')
    cg=out/'01_codegen';t=out/'02_target';h=out/'03_host'
    for p in [cg,t,h]:p.mkdir(parents=True)
    for p in codegen.iterdir():
        if p.is_file() and p.suffix in ['.json','.txt','.ll','.s','.o','.c']:shutil.copy2(p,cg/p.name)
    for p in target.iterdir():
        if p.is_file() and p.suffix in ['.json','.txt','.o','.elf','.hex','.map','.c','.h']:shutil.copy2(p,t/p.name)
    for n in ['run.json','result_sv.json','actual.hex']:shutil.copy2(simulation/n,t/n)
    for n in ['actual.hex','host.json','compile.txt','expected.json']:shutil.copy2(host/n,h/n)
    for src,n in [(work/'build.json','llvm-build.json'),(work/'source/_fyp_source.json','upstream-source.json'),
                  (work/'source/_fyp_l2.json','patched-source.json'),(work/'build/.ninja_log','ninja-build.txt')]:shutil.copy2(src,cg/n)
    actual=[int(x,16) for x in (t/'actual.hex').read_text().split()]
    bench=benchmark_report(expected(),actual)
    write(out/'benchmark.json',json.dumps(bench,indent=2)+'\n')
    lines=['# L2 compiler and RTL evidence','',
           'Accepted software baseline: L1 `5d9cbeda781de0aa5572fb1cff6665612b5fd5b4`.',
           'Local ABI: DATE2020-local-v1, RV32 ILP32, `+xfypnn` / `xfypnn1p0`.',
           'Physical board execution: **NOT_RUN**. Results below are complete-wrapper XSim cycles.',
           '', '## Validation', '',
           '- Real modified Clang and LLVM 21.1.8: all 74 forms at O0/O2/O3; opt and llc; register pressure and machine verification.',
           '- Disabled feature, RV64, arity and pointer diagnostics; portable fallback; qnt read effects and threshold mutation.',
           '- Independent Python gold: 3,070 instruction vectors, 81 groups; 1,903 signature words; 828 benchmark records.',
           '- Native scalar suite and actual Clang-generated RV32 code agree with the same gold.',
           '', '## Cycle comparison', '',
           'Three trials per variant. Values are medians; raw cycles, min/max, scopes and checksums are retained in [benchmark.json](benchmark.json).',
           'The 10 ns simulation clock does not establish physical FPGA operating frequency.',
           'Dispatch, API checks and call overhead are included. Packed kernels exclude preparation.',
           'The pack+call column sums separately measured packing and builtin kernel medians.',
           'Packing covers both operands. GEMM B is already transposed; transpose cost is excluded.',
           'Each GEMM reuses packed B across three output rows. Speedups below compare the two packed variants.',
           'Runtime preparation and ordinary scalar C comparisons are separately reported in the JSON; ratios below one indicate a slowdown.',
           '', '| Case | Scalar packed cycles | Builtin packed cycles | Packed speedup | Pack once cycles | Pack + builtin call |',
           '|---|---:|---:|---:|---:|---:|']
    for row in bench['rows']:
        v=row['variants'];lines.append(f'| {row["case"]} | {v["scalar_packed"]["median"]} | {v["builtin_packed"]["median"]} | {row["packed_speedup"]:.3f}x | {row["pack_once_cycles"]} | {row["prepack_plus_first_call"]} |')
    lines += ['', '## Reproduce and inspect', '',
              '- [Source and commands](../../compiler/l2/README.md)',
              '- [Compiler checks](01_codegen/result.json)',
              '- [ELF](02_target/test.elf), [disassembly](02_target/disasm.stdout.txt), [image build](02_target/build.json)',
              '- [Golden signature](02_target/expected.json), [actual signature](02_target/actual.hex), [RTL execution](02_target/run.json)',
              '- [Native execution](03_host/host.json)',
              '', 'Run `python compiler/l2/audit.py` to recompute the evidence without external LLVM or Vivado.',
              'CI reruns portable C and the evidence audit; it does not rebuild LLVM or rerun XSim.']
    write(out/'README.md','\n'.join(lines)+'\n')
    suffixes={'.py','.td','.h','.s','.c','.ll','.test','.patch','.json','.md'}
    sources={p.relative_to(ROOT).as_posix():sha(p) for p in HERE.rglob('*') if p.is_file() and p.suffix in suffixes}
    for p in ['verification/manifests/xpulpnn_isa.json','l0/full/generate.py','verification/model/packed.py','verification/model/quant.py',
              'verification/sw/common/crt0.S','verification/sw/common/vectors.S','verification/sw/common/link.ld',
              'compiler/l1/patches/0001-riscv-xfypnn-l1.patch']:sources[p]=sha(ROOT/p)
    release=dict(status='PASS',physical_board='NOT_RUN',l1_baseline='5d9cbeda781de0aa5572fb1cff6665612b5fd5b4',
                 forms=74,instruction_vectors=3070,groups=81,sources_sha256=sources,
                 files_sha256={p.relative_to(out).as_posix():sha(p) for p in out.rglob('*') if p.is_file()})
    write(out/'release.json',json.dumps(release,indent=2)+'\n')
    checked=audit(out);write(out/'audit.json',json.dumps(checked,indent=2)+'\n');print(json.dumps(summary(checked),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',type=Path,default=DEFAULT_WORK)
    for name,default in [('codegen','artifacts/l2/codegen'),('target','artifacts/l2/target'),('simulation','artifacts/l2/system-sim'),
                         ('host','artifacts/l2/host'),('out','compiler_test/l2')]:p.add_argument('--'+name,type=Path,default=ROOT/default)
    a=p.parse_args();publish(a.work.resolve(),a.codegen.resolve(),a.target.resolve(),a.simulation.resolve(),a.host.resolve(),a.out.resolve())
