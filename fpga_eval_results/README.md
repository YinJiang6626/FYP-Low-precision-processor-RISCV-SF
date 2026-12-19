# FPGA comparison platform: acceptance evidence

Functional host: all 277 cases, both feature modes, 140 pages / 7,104 rows. RTL: 101 passing page runs, 173/277 observed cases, 2128 rows; every native form has dependency and four-stream tests.

This is a bounded RTL acceptance pilot, not the full planned physical campaign. Each RTL job has one timed sample plus a separately verified full reset replay. Host execution checks semantics only.

| Config | MHz | LUT primitives | FF primitives | BRAM36 | DSP | WNS ns | WHS ns | DRC errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 50 | 11444 | 5892 | 36 | 7 | 4.859 | 0.018 | 0 |
| nn | 50 | 12812 | 6111 | 36 | 7 | 1.135 | 0.014 | 0 |

Area is full-board scope including the matched PS/VIO/BRAM/monitor harness. Primitive counts are not core-only area. Both builds use the same ELF/ROM. One passing bin does not establish Fmax.

| Capability | Current evidence |
|---|---|
| Functional semantics | Host: all 277 cases; RTL: bounded subset, all 74 native forms |
| Performance | RTL cycles/instructions, multiplexed HPM, bus traffic and grant waits |
| Three configurations | Frozen baseline, disabled overlay control, enabled NN: RTL tested |
| Memory conditions | Four minimum intergrant-gap profiles; no cache/external DDR model |
| Routed implementation | Baseline + NN, 50 MHz, setup/hold/DRC pass |
| Board programming/capture | Runner provided; this platform physical run NOT_RUN, no matching JTAG target |
| Power/energy/temperature | Interfaces and wiring guide provided; actual measurements NOT_RUN |
| GPIO power trigger / long batch firmware | Not implemented; equipment-dependent follow-up |
| Control routing / additional frequency bins / Fmax | NOT_RUN / NOT_ESTABLISHED |

Legacy dot8 is a generic conversion/repacking compatibility path, not an optimized INT8 reference. INT8 dot hardware exists in the frozen baseline. Compare software-packed, legacy, scalar and end-to-end paths separately; do not attribute INT8 kernel ratios to a new execution unit.

## Recompute without Vivado

From the repository root:

```powershell
python fpga_eval/audit.py
```

The audit verifies byte hashes and source identities, independently reconstructs the matrix/gold signatures, validates every host/raw RTL record, reconstructs aggregates, and checks routed report receipts. It does not rerun Vivado or execute a board.

- [Detailed comparisons, including slower paths](report/README.md)
- [Machine-readable coverage and samples](report/report.json)
- [Raw measurement CSV](report/records.csv)
- [Pairing and missing comparisons CSV](report/comparisons.csv)
- [Area/timing and firmware-size data](implementation.json)
- [Platform instructions](../fpga_eval/README.md)
- [Power equipment and wiring guide](../fpga_eval/POWER_GUIDE_zh.md)

Binary bitstreams/DCPs and simulator binaries remain at the original local build paths recorded in release.json. Their hashes are retained; they are not bundled. Rebuild with build_sw.py/build_board.py to reproduce. Original machine paths in receipts are historical provenance; offline audit uses packet-relative paths.

The file manifest is sealed after optional figure generation. SHA-256 identities detect accidental changes; they are not third-party measurement certification. Existing L0/L1/L2 packets remain unchanged.
