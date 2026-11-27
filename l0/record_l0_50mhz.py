"""Finalize the L0 manifest against the rerouted 50 MHz board image."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main(out):
    build = json.loads((out/'build.json').read_text())
    if build['status'] != 'PASS':
        raise ValueError('initial build did not pass')
    for item in build['sources']:
        if sha(ROOT/item['path']) != item['sha256']:
            raise ValueError('source changed since build: ' + item['path'])
    for name, digest in build['memory_sha256'].items():
        if sha(out/name) != digest:
            raise ValueError('memory changed: ' + name)
    metrics = json.loads((out/'implementation_50mhz.json').read_text())
    if metrics['period_ns'] != 20 or min(metrics['wns_ns'], metrics['whs_ns']) < 0 or metrics['drc_errors']:
        raise ValueError('50 MHz implementation did not pass')
    if '20.000' not in (out/'clocks_50mhz.rpt').read_text():
        raise ValueError('50 MHz clock missing from report')
    build['initial_implementation'] = build['implementation']
    build['implementation'] = metrics
    build['bitstream_sha256'] = sha(out/'board.bit')
    build['probes_sha256'] = sha(out/'board.ltx')
    build['finalization_script'] = {
        'path': 'l0/reimplement_50mhz.tcl',
        'sha256': sha(ROOT/'l0/reimplement_50mhz.tcl'),
    }
    (out/'build.json').write_text(json.dumps(build, indent=2) + '\n')
    print(json.dumps({'status': 'PASS', 'build_id': build['build_id'],
                      'implementation': metrics,
                      'bitstream_sha256': build['bitstream_sha256'],
                      'probes_sha256': build['probes_sha256']}, indent=2))

if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
