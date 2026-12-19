"""Recompute published L2 evidence without Clang, Vivado or the external build."""
import argparse
import json
from pathlib import Path
import re
import statistics
from fetch_source import sha
from generate import HERE,ROOT,forms
from fixtures import expected,fold
from elf import ELF,check_wrappers,instructions

def summary(result):
    compact={k:v for k,v in result.items() if k!='benchmarks'}
    compact.update(benchmark_cases=len(result['benchmarks']['rows']),timing_records=len(result['benchmarks']['records']))
    return compact

def benchmark_report(spec,actual):
    records=[];cases={}
    for b in spec['benchmarks']:
        cycles=actual[b['cycles_index']];checksum=actual[b['cycles_index']+1]
        if cycles<=0 or checksum!=b['checksum']:raise ValueError('invalid cycle or checksum measurement')
        record={k:v for k,v in b.items() if k not in ['cycles_index','checksum']}
        record.update(cycles=cycles,checksum=checksum);records.append(record)
        cases.setdefault(b['case'],{}).setdefault(b['variant'],[]).append(cycles)
    rows=[]
    for case,variants in cases.items():
        stats={v:dict(raw_cycles=xs,median=statistics.median(xs),minimum=min(xs),maximum=max(xs)) for v,xs in variants.items()}
        row=dict(case=case,variants=stats,packed_speedup=stats['scalar_packed']['median']/stats['builtin_packed']['median'])
        if 'builtin_prepare' in stats:
            row['prepare_speedup']=stats['scalar_prepare']['median']/stats['builtin_prepare']['median']
            row['prepare_vs_scalar_c']=stats['scalar_c']['median']/stats['builtin_prepare']['median']
        row['pack_once_cycles']=stats['pack_once']['median']
        row['prepack_plus_first_call']=stats['pack_once']['median']+stats['builtin_packed']['median']
        row['prepack_plus_first_vs_scalar_c']=stats['scalar_c']['median']/row['prepack_plus_first_call']
        rows.append(row)
    return dict(scope='complete-wrapper RTL cycles; three trials per variant; physical board NOT_RUN',
                clock='10 ns testbench clock; cycle counts do not establish FPGA operating frequency',
                includes='API validation, dispatch and call overhead; prepare includes range checks and packing; prepacked excludes preparation',
                weight_reuse='packed B reused by three output rows per GEMM call; pack_once measures packing both A and BT, excludes transpose',
                records=records,rows=rows)

def audit(directory):
    release=json.loads((directory/'release.json').read_text())
    if release['status']!='PASS' or release['physical_board']!='NOT_RUN':raise ValueError('invalid acceptance status')
    for n,h in release['files_sha256'].items():
        if sha(directory/n)!=h:raise ValueError('changed evidence: '+n)
    for n,h in release['sources_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('source changed since acceptance: '+n)
    cg=directory/'01_codegen';target=directory/'02_target';host=directory/'03_host'
    result=json.loads((cg/'result.json').read_text());build=json.loads((cg/'llvm-build.json').read_text())
    patch=json.loads((cg/'patched-source.json').read_text());upstream=json.loads((cg/'upstream-source.json').read_text())
    lock=json.loads((HERE/'llvm.lock.json').read_text())
    if result['status']!='PASS' or build['status']!='PASS' or not result['checks'] or any(c['status']!='PASS' for c in result['checks']):raise ValueError('codegen failed')
    if sha(cg/'llvm-build.json')!=result['build_sha256']:raise ValueError('build identity changed')
    for b in [patch,build]:
        if b['patch_sha256']!=sha(HERE/'patches/0002-riscv-xfypnn-l2.patch'):raise ValueError('patch identity changed')
        if b['upstream_commit']!=lock['commit']:raise ValueError('upstream identity changed')
    if upstream['commit']!=lock['commit'] or upstream['archive_sha256']!=lock['archive_sha256']:raise ValueError('archive mismatch')
    patchaudit=json.loads((cg/'patch-audit.json').read_text())
    if patchaudit['status']!='PASS' or patchaudit['archive_sha256']!=lock['archive_sha256'] or patchaudit['files_sha256']!={**patch['files_sha256'],**patch['l1_unchanged_sha256']}:
        raise ValueError('pristine patch application mismatch')
    if patch['l1_patch_sha256']!=sha(ROOT/'compiler/l1/patches/0001-riscv-xfypnn-l1.patch'):raise ValueError('L1 baseline changed')
    l1=json.loads((ROOT/'compiler_test/l1/01_mc/patched-source.json').read_text())
    if patch['l1_unchanged_sha256']!={n:h for n,h in l1['files_sha256'].items() if not n.endswith('RISCVInstrInfoXfypnn.td')}:
        raise ValueError('L1 source identities differ from baseline')
    for n,record in build['tools'].items():
        if record['sha256']!=result['tools_sha256'][n]:raise ValueError('tool identity changed')
    for name in ['O0','O2','O3']:
        records=check_wrappers(cg/(name+'.o'),forms())
        if records!=json.loads((cg/(name+'-words.json')).read_text()):raise ValueError('word report mismatch')
        ir=(cg/(name+'.ll')).read_text()
        if re.search(r'\basm\b',ir) or '@__builtin_' in ir:raise ValueError('non-intrinsic lowering')
        for f in forms():
            if '@llvm.riscv.xfypnn.'+f['name']+'(' not in ir:raise ValueError('missing IR form')
        qdecl=re.search(r'declare i32 @llvm.riscv.xfypnn.qnt.n\([^\n]+#(\d+)',ir)
        if not qdecl:raise ValueError('missing qnt declaration')
        attrs=re.search(r'attributes #'+qdecl[1]+r' = \{([^\n]+)',ir)[1]
        if 'memory(argmem: read)' not in attrs or 'speculatable' in attrs:raise ValueError('qnt lost memory effects')
        if name!='O0':
            body=re.search(r'define [^\n]+@l2_qnt_mutation\([^}]+}',ir)[0]
            calls=[m.start() for m in re.finditer(r'call i32 @llvm.riscv.xfypnn.qnt.n',body)]
            if len(calls)!=2 or not calls[0]<body.find('store i32')<calls[1]:raise ValueError('qnt reordered')
    for name in ['llc.o','pressure.o']:check_wrappers(cg/name,forms())
    for name in ['fallback.o','disabled-fallback.o']:
        if any(v&127==123 for v in instructions(ELF(cg/name).text())):raise ValueError('fallback contains extension')
    for name in ['disabled','rv64']:
        diagnostics=(cg/(name+'.stderr.txt')).read_text()
        actual_names=re.findall(r"error: '(__builtin_riscv_xfypnn_\w+)' needs target feature",diagnostics)
        wanted={'__builtin_riscv_xfypnn_'+f['name'].replace('.','_') for f in forms()}
        if len(actual_names)!=74 or set(actual_names)!=wanted:raise ValueError('negative diagnostics incomplete')
    spec=expected()
    if json.loads((target/'expected.json').read_text())!=spec:raise ValueError('golden fixtures changed')
    compiled=json.loads((target/'build.json').read_text());sim=json.loads((target/'run.json').read_text())
    if compiled['status']!='PASS' or sim['status']!='PASS':raise ValueError('target build/execution failed')
    if compiled['build_sha256']!=sha(cg/'llvm-build.json') or compiled['clang_sha256']!=build['tools']['clang']['sha256']:raise ValueError('target compiler identity changed')
    if compiled['elf_sha256']!=sha(target/'test.elf'):raise ValueError('target ELF changed')
    images=ELF(target/'test.elf').images()
    for n,values in zip(['imem.hex','dmem.hex'],images):
        if [int(x,16) for x in (target/n).read_text().split()]!=values:raise ValueError('ELF/ROM mismatch: '+n)
        key=n.split('.')[0]+'_sha256'
        if sha(target/n)!=compiled[key] or sha(target/n)!=sim[key]:raise ValueError('different ROM simulated')
    check_wrappers(target/'wrappers.o',forms())
    for path,h in sim['sources_sha256'].items():
        if sha(ROOT/path)!=h:raise ValueError('RTL changed: '+path)
    for directory2 in [host,target]:
        actual=[int(x,16) for x in (directory2/'actual.hex').read_text().split()]
        if len(actual)!=len(spec['signature']):raise ValueError('signature length mismatch')
        if any(a&m!=b&m for a,b,m in zip(actual,spec['signature'],spec['mask'])):raise ValueError('signature mismatch')
    actual=[int(x,16) for x in (target/'actual.hex').read_text().split()];digest=0
    for v in actual[:spec['digest_words']]:digest=fold(digest,v)
    if digest!=sim['signature'] or sim['signature_words']!=len(actual):raise ValueError('external signature mismatch')
    bench=benchmark_report(spec,actual)
    if bench!=json.loads((directory/'benchmark.json').read_text()):raise ValueError('cycle report mismatch')
    return dict(status='PASS',scope='offline recomputation of actual L2 tool and RTL evidence',forms=74,
                instruction_vectors=3070,groups=81,signature_words=len(spec['signature']),codegen_checks=len(result['checks']),
                rtl_cycles=sim['cycles'],benchmarks=bench,physical_board='NOT_RUN')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,default=ROOT/'compiler_test/l2')
    print(json.dumps(summary(audit(p.parse_args().evidence.resolve())),indent=2))
