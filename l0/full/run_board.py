"""Verify a finalized image, program once, capture physical words, then audit them."""
import argparse
import json
from pathlib import Path
import subprocess
from check import verify_image,sha,check

ROOT=Path(__file__).resolve().parents[2]
def preflight(image,board):
    verify_image(image)
    spec=json.loads((image/'expected.json').read_text())
    build=json.loads((board/'build.json').read_text())
    if spec['test']!='l0_full' or build['test']!='l0_full' or build['status']!='PASS':
        raise ValueError('a full L0 software/board build is required')
    for item in build['sources']:
        if sha(ROOT/item['path'])!=item['sha256']:raise ValueError('board source changed: '+item['path'])
    for name,digest in build['memory_sha256'].items():
        if sha(board/name)!=digest or sha(image/name)!=digest:raise ValueError('board ROM mismatch: '+name)
    for name,key in [('board.bit','bitstream_sha256'),('board.ltx','probes_sha256')]:
        if sha(board/name)!=build[key]:raise ValueError('board file changed: '+name)
    metrics=build['implementation']
    if metrics.get('period_ns')!=20 or min(metrics['wns_ns'],metrics['whs_ns'])<0 or metrics['drc_errors']:
        raise ValueError('final 50 MHz timing and DRC must pass')
    if len(spec['signature'])>512:raise ValueError('capture RAM capacity exceeded')
    return spec,build

def main():
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,default=ROOT/'artifacts/l0/full')
    p.add_argument('--board',type=Path,default=ROOT/'artifacts/l0/full-board')
    p.add_argument('--vivado-bin',type=Path,default=Path('D:/AMD/AMDDesignTools/2026.2/Vivado/bin'))
    p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    image=a.image.resolve();board=a.board.resolve();out=a.out.resolve();bin=a.vivado_bin.resolve()
    spec,build=preflight(image,board)
    if out.exists():raise ValueError('choose a fresh --out for each physical trial')
    out.mkdir(parents=True)
    (board/'full-expected.tcl').write_text(
        'set expected_words {'+' '.join(f'0x{x:08x}' for x in spec['signature'])+'}\n'+
        'set expected_masks {'+' '.join(f'0x{x:08x}' for x in spec['mask'])+'}\n')
    def run(command,name):
        with (out/name).open('w') as stream:
            subprocess.run(list(map(str,command)),check=True,cwd=out,stdout=stream,stderr=subprocess.STDOUT)
    try:
        # The existing clock script accepts only the previously observed PS PLL state.
        run([bin/'xsdb.bat',ROOT/'scripts/inspect_ps_clock.tcl'],'ps-before.txt')
        run([bin/'xsdb.bat',ROOT/'scripts/configure_pl_clock.tcl'],'ps-configure.txt')
        run([bin/'xsdb.bat',ROOT/'scripts/inspect_ps_clock.tcl'],'ps-final.txt')
        for script,args,name in [
            (ROOT/'scripts/program_board.tcl',[board,build['build_id']],'program.txt'),
            (ROOT/'l0/full/capture.tcl',[board,build['build_id'],out/'capture.json'],'capture.txt')]:
            run([bin/'vivado.bat','-mode','batch','-notrace','-source',script,'-tclargs',*args],name)
        result=check(image,out/'capture.json',board)
        (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(dict(status='PASS',scope=result['scope'],artifact=str(out)),indent=2))
    except Exception as error:
        (out/'result.json').write_text(json.dumps(dict(status='FAIL',error=str(error)),indent=2)+'\n')
        raise

if __name__=='__main__':main()
