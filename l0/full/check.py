"""Fail-closed comparison of real simulator/board output with the L0 contract."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median

ROOT=Path(__file__).resolve().parents[2]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def verify_image(image):
    build=json.loads((image/'build.json').read_text())
    if build['status']!='PASS':raise ValueError('software build did not pass')
    for name,digest in build['sources'].items():
        if sha(ROOT/name)!=digest:raise ValueError('software source changed: '+name)
    for name,digest in build['files'].items():
        if sha(image/name)!=digest:raise ValueError('software artifact changed: '+name)
    return build

def compare(words,spec):
    expected=spec['signature'];mask=spec['mask']
    if len(words)!=len(expected):raise ValueError(f'word count {len(words)} != {len(expected)}')
    for i,(actual,want,bits) in enumerate(zip(words,expected,mask)):
        if not isinstance(actual,int) or isinstance(actual,bool) or not 0<=actual<=0xffffffff:
            raise ValueError(f'invalid uint32 at word {i}')
        if (actual&bits)!=(want&bits):raise ValueError(f'word {i}: {actual:08x} != {want:08x} (mask {bits:08x})')
    benchmarks=[]
    for record in spec['benchmarks']:
        block=words[record['offset']:record['offset']+10]
        empty,scalar,packed,prepare=block[6:10]
        if min(scalar,packed,prepare)<=empty or empty==0:
            raise ValueError(f'invalid cycle window for Q{record["width"]} trial {record["trial"]}: {block[6:10]}')
        benchmarks.append(dict(width=record['width'],length=record['n'],trial=record['trial'],
                               empty_cycles=empty,scalar_cycles=scalar,packed_cycles=packed,
                               prepare_and_compute_cycles=prepare,scalar_result=block[3],
                               packed_speedup=scalar/packed,prepare_and_compute_speedup=scalar/prepare,
                               adjusted_scalar_cycles=scalar-empty,adjusted_packed_cycles=packed-empty,
                               adjusted_prepare_and_compute_cycles=prepare-empty))
    summary=[]
    for w in [8,4,2]:
        trials=[b for b in benchmarks if b['width']==w]
        summary.append(dict(width=w,scalar_median_cycles=median(t['scalar_cycles'] for t in trials),
                            packed_median_cycles=median(t['packed_cycles'] for t in trials),
                            prepare_median_cycles=median(t['prepare_and_compute_cycles'] for t in trials),
                            packed_speedup_median=median(t['packed_speedup'] for t in trials),
                            prepare_speedup_median=median(t['prepare_and_compute_speedup'] for t in trials)))
    return benchmarks,summary

def check(image,evidence,board=None):
    image=image.resolve();evidence=evidence.resolve();verify_image(image)
    spec=json.loads((image/'expected.json').read_text())
    if board is None:
        run=json.loads((evidence/'run.json').read_text())
        if run['status']!='PASS':raise ValueError('simulator did not pass')
        for name,key in [('imem.hex','imem_sha256'),('dmem.hex','dmem_sha256'),('expected.json','expected_sha256')]:
            if sha(image/name)!=run[key] or sha(evidence/name)!=run[key]:raise ValueError('simulation image mismatch: '+name)
        for name,digest in run['sources_sha256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('RTL/testbench changed since simulation: '+name)
        words=[int(line,16) for line in (evidence/'actual.hex').read_text().split()]
        scope='complete FPGA wrapper RTL simulation'
        identity=dict(run_sha256=sha(evidence/'run.json'),actual_sha256=sha(evidence/'actual.hex'))
    else:
        board=board.resolve();build=json.loads((board/'build.json').read_text())
        capture=json.loads(evidence.read_text())
        if build['status']!='PASS' or build['test']!='l0_full':raise ValueError('not a passing full L0 board build')
        for item in build['sources']:
            if sha(ROOT/item['path'])!=item['sha256']:raise ValueError('board source changed: '+item['path'])
        for name,digest in build['memory_sha256'].items():
            if sha(board/name)!=digest or sha(image/name)!=digest:raise ValueError('board ROM mismatch: '+name)
        for name,key in [('board.bit','bitstream_sha256'),('board.ltx','probes_sha256')]:
            if sha(board/name)!=build[key]:raise ValueError('board file changed: '+name)
        if capture['build_id']!=build['build_id'] or capture['usr_access']!=build['build_id']:
            raise ValueError('captured board identity mismatch')
        if capture['status']!=19:raise ValueError('board must be done/pass/NN with no running/overflow flags')
        words=capture['words']
        if capture['count']!=len(words):raise ValueError('capture count mismatch')
        folded=0
        for word in words[:356]:folded=(((folded<<5)|(folded>>27))^word)&0xffffffff
        if capture['signature']!=folded:raise ValueError('board signature fold mismatch')
        metrics=build['implementation']
        if metrics.get('period_ns')!=20 or min(metrics['wns_ns'],metrics['whs_ns'])<0 or metrics['drc_errors']:
            raise ValueError('board image lacks passing 50 MHz finalization')
        scope='KV260 physical FPGA execution'
        identity=dict(build_id=build['build_id'],capture_sha256=sha(evidence),
                      board_build_sha256=sha(board/'build.json'),nominal_clock_mhz=50)
    benchmarks,summary=compare(words,spec)
    return dict(status='PASS',scope=scope,seed=spec['seed'],instruction_vectors=spec['signature'][3],
                new_forms=72,legacy_int8_forms=2,packing_checks=spec['signature'][4],kernel_cases=spec['signature'][5],
                signature_words=len(words),mismatches=0,identity=identity,
                software_build_sha256=sha(image/'build.json'),benchmarks=benchmarks,performance_summary=summary)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,default=ROOT/'artifacts/l0/full')
    group=p.add_mutually_exclusive_group(required=True);group.add_argument('--simulation',type=Path);group.add_argument('--capture',type=Path)
    p.add_argument('--board-build',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if a.capture and not a.board_build:p.error('--capture requires --board-build')
    result=check(a.image,a.simulation or a.capture,a.board_build)
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['benchmarks']},indent=2))
