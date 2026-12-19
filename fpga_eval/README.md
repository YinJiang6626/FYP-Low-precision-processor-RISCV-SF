# FPGA baseline / low-precision evaluation platform

Based on accepted L2 commit `4e1144e6e865d439d11d1f655a4561bc2660e389`.
Branch: `codex/fpga-comparison-platform`. Published L0/L1/L2 files are unchanged.

This directory contains a complete, paged **KV260 evaluation workflow**, not a
claim that every possible matrix cell has already been measured. Development
receipts distinguish host functionality, RTL execution, routed implementation,
physical execution and power measurement. Physical execution and measured power
remain `NOT_RUN` while no JTAG target or instrument is connected.

The standard firmware has **277 cases / 70 pages**. Its host oracle check covers
both feature modes, 140 page runs and 7,104 records. The RTL acceptance regression
executes all 74 native forms in dependency and independent-stream microkernels,
matched representative workloads on three core configurations, all nine supported
HPM selectors, memory grant-gap profiles, capture RAM and soft-reset replay.
The published results directory records the actual completed coverage, including
missing cells; it is not an exhaustive claim over all 277 cases on hardware.
See the [published acceptance packet](../fpga_eval_results/README.md) for actual
coverage, raw records and the paired 50 MHz routed reports. Recompute it with
`python fpga_eval/audit.py`; no Vivado installation is required for this audit.

## Comparison design

| Configuration | Core source | NN capability | Role |
|---|---|---:|---|
| `baseline` | frozen vendor core, FF register file, COREV_PULP=1 | 0 | Original INT8/PULP baseline |
| `control` | overlay core, FF register file | 0 | Detect changes unrelated to enabling NN |
| `nn` | overlay core | 1 | DATE2020-local-v1 INT4/INT2 ALU, dot/sdot and qnt |

All use RV32IMC+Zicsr, ILP32, FPU/ZFINX/cluster disabled, one 64-bit programmable
HPM counter, the same memory size, and the same evaluation shell. **One common
ELF and identical ROM images run on all three cores**. Software reads the NN
capability register and never executes unsupported native paths. Legacy signed
INT8 dot is available on the frozen baseline. Its low-precision compatibility
path expands packed lanes; it is this repository's baseline implementation,
not the paper authors' optimized compiler. The generic legacy path also converts
and repacks INT8 lanes; it is not an optimized INT8 reference. INT8 dot hardware
already exists in the baseline, so INT8 kernel ratios cannot isolate a new
hardware benefit. Scalar, software-packed, legacy and end-to-end comparisons
are retained separately.

```mermaid
flowchart LR
  M[Matrix and Python gold] --> F[Common L2 Clang firmware]
  F --> B[Frozen baseline]
  F --> C[Overlay NN disabled]
  F --> N[Overlay NN enabled]
  B --> P[Paged post-run capture]
  C --> P
  N --> P
  P --> A[Raw validation and matched analysis]
  A --> R[JSON / CSV / Markdown / SVG / PNG]
```

## Workloads and variants

- Signed INT8/INT4/INT2 dot: lengths 0, 1, 3, 4, 5, 7, 8, 9, 15, 16, 17,
  31, 32, 33, 63, 65, 257 and 1027. Logical byte inputs use offsets 0–3;
  packed word arrays remain correctly aligned.
- GEMM: zero inner dimensions, small/tail cases, up to 8x8 with K=65;
  weight reuse counts 1 and 4.
- Valid 3x3 convolution: im2col preparation is explicit; multiple input-channel
  and output-channel shapes are included.
- Dual-channel Q4/Q2 threshold quantization: 1, 4, 32 and 128 pairs; random,
  signed extrema and sparse activation patterns.
- All 72 new forms plus two signed INT8 forms: 32 native instructions per
  microkernel, dependent chains and four interleaved streams.
- `--tier exhaustive` extends dot patterns to random/extrema/sparse. These are
  synthetic arithmetic workloads, not neural-network model accuracy tests.

Kernel variants: ordinary scalar C, software packed C, legacy INT8 compatibility,
native packed, three end-to-end preparation variants, and preparation-only.
Quantization and instruction cases use applicable scalar/native variants.
Unsupported measurements are explicit rows with no counters or speedup.

Prepacked kernels exclude preparation. End-to-end windows include im2col when
applicable, transpose, packing and execution. B is prepared once and reused;
A preparation is repeated per reuse. Results from every reuse feed a rolling
checksum inside the measured window. Quantization windows currently include
activation generation. No compiler is allowed to erase a repeated measurement.

## Metrics and interpretation

| Metric | How it is obtained | Scope / limitation |
|---|---|---|
| Correctness | independent Python oracle, every row checksum, final status | Failure invalidates performance |
| Cycles, retired instructions | frozen 64-bit `mcycle/minstret` | Call/dispatch/checksum overhead retained |
| CPI, MAC/cycle, output units/cycle | recomputed from raw counters and logical work | Preparation has zero MACs |
| Time, MAC/s, BRAM bytes/s | counters plus recorded clock basis | RTL time is not FPGA frequency evidence |
| Load-use / JR hazards | HPM event 2 / 3 | Native core event semantics |
| Instruction fetch wait | HPM event 4 | Excludes jumps/branches per core RTL |
| Retired loads/stores | HPM event 5 / 6 | Quantizer memory reads are not all retired loads |
| Jumps, branches, taken branches | HPM event 7 / 8 / 9 | Raw event counts, not branch-predictor misses |
| Compressed instructions | HPM event 10 | Retired compressed-instruction count |
| Fetch/data transactions and grant stalls | passive 64-bit bus monitor | Includes qnt traffic; same monitor on every core |
| LUT/FF/BRAM/DSP | routed full-device reports and primitive counts | Includes PS/debug/capture/monitor shell |
| Setup/hold slack, DRC, clock constraints | actual place-and-route | Failed clock bins are retained |
| Firmware sections and function bytes | ELF decoding | Standalone symbol sizes exclude shared callees |
| Power estimate | Vivado vectorless report | Estimate only, never measured energy |
| Power/energy/temperature | synchronized external CSV or Linux telemetry | Equipment and window alignment required |

The one HPM counter is multiplexed across deterministic replay runs rather than
adding counters to only one design. Events 11–15 are not reported as useful NN
metrics: cluster is disabled and APU events are not a qnt-specific counter.
There is no cache, external DDR, external-memory bandwidth measurement, or real
model accuracy result in this TCM system.

### Measurement boundaries

CSR counters are frozen before initialization, zeroed, enabled around the timed
function and frozen before readback. Full 64-bit values are retained. Hardware
bus counters use a slightly enclosing MMIO gate and include its fixed boundary
instructions; they are not subtracted from CSR cycles. Bus bytes mean 32-bit
BRAM bus transactions, not unique application bytes or DRAM traffic.

Microkernel windows contain 32 native instructions plus setup/return, dispatch
and gating overhead. Dependent versus independent-stream results describe
these windows; they are not exact single-instruction latency measurements.
No automatic overhead subtraction or fabricated zero-overhead timing is used.

## Environment

Python 3.12+, native GCC for host checks, accepted L2 Clang, RISC-V GCC/linker,
Vivado/XSDB 2026.2, KV260 for physical runs. Defaults match this workstation.
Override before launching scripts when needed:

```powershell
$env:FYP_L2_WORK = 'D:/project_in_process/llvm-l2'
$env:VIVADO_BIN = 'D:/AMD/AMDDesignTools/2026.2/Vivado/bin'
$env:RISCV_GCC_PREFIX = 'C:/path/to/riscv-none-elf-'
```

Use fresh output directories. **Use short Windows paths for board projects**,
for example `D:/feval/b50`: debug-IP insertion has a stricter temporary path
limit than normal Windows long-path support. The builder rejects unsafe lengths.

```powershell
python fpga_eval/doctor.py --probe --out D:/feval/doctor-new
python -m unittest discover -s fpga_eval/tests -v
python fpga_eval/build_sw.py --host --tier standard --out D:/feval/host-new
python fpga_eval/run_host.py --firmware D:/feval/host-new --out D:/feval/host-check-new
python fpga_eval/build_sw.py --tier standard --out D:/feval/fw-new
```

## RTL and transport verification

```powershell
python fpga_eval/test_capture.py --out D:/feval/capture-new
python fpga_eval/simulate.py --firmware D:/feval/fw-new --config baseline --out D:/feval/sbase-new --trials 1
python fpga_eval/simulate.py --firmware D:/feval/fw-new --config control --out D:/feval/sctrl-new --trials 1
python fpga_eval/simulate.py --firmware D:/feval/fw-new --config nn --out D:/feval/snn-new --trials 1
```

The testbench validates every streamed word and every captured RAM word, refuses
an extra stale start, and reruns with a new nonce after soft reset without
reinitializing RAM. Firmware explicitly reconstructs mutable state on each boot.
Changing the page or HPM selector does not require a new bitstream.

Create a cache mapping JSON, then execute the bounded acceptance regression:

```json
{"baseline":"D:/feval/sbase-new","control":"D:/feval/sctrl-new","nn":"D:/feval/snn-new"}
```

```powershell
python fpga_eval/regress_rtl.py --firmware D:/feval/fw-new --caches D:/feval/caches.json --out D:/feval/regression-new
```

Cached snapshots require matching RTL/includes, core configuration and ROM.
Each run has local simulator metadata; only immutable executable/DLL files may
be hard-linked. This avoids XSim's Windows `--xsimdir` path-quoting issues.
Runtime argument quoting is explicit; the returned header proves that the
requested page/event/nonce/profile/trial count actually reached the firmware.

## Full board implementation and physical capture

```powershell
python fpga_eval/build_board.py --firmware D:/feval/fw-new --config baseline --mhz 50 --out D:/feval/b50-new
python fpga_eval/build_board.py --firmware D:/feval/fw-new --config nn --mhz 50 --out D:/feval/n50-new
# Optional matched disabled-overlay implementation:
python fpga_eval/build_board.py --firmware D:/feval/fw-new --config control --mhz 50 --out D:/feval/c50-new
```

The requested clock constraint is installed **before implementation** and
verified after routing. Bitstreams are produced only when setup/hold and DRC
pass. Timing, hierarchical resource and vectorless power reports remain on
disk, including failures. One passing 50 MHz design does not establish Fmax.
Repeat complete implementation at 25/50/75/100 MHz to test additional bins.

Connect the powered, initialized KV260 and its JTAG cable. `--target` accepts an
exact target returned by `doctor.py`; omitting it requires one unique K26 target.

```powershell
python fpga_eval/run_board.py --board D:/feval/n50-new --page 26 --event 5 --trials 3 --out D:/feval/physical-new
```

The runner verifies bitstream/LTX/ROM/source identities, programs the FPGA,
checks USR_ACCESS and VIO build IDs, verifies the known PS PLL state, configures
only PL0, captures the page and rechecks the clock afterward. No flash, DDR,
PLL reprogramming or PS processor reset is performed. Cold-start PS bring-up
is not provided; unexpected PLL state is rejected.

Fresh programming is the default per independent job. `--replay` intentionally
uses soft reset in an existing verified configuration. The capture is accepted
only after reset clears completion/count, heartbeat is live, and the new nonce
appears in a complete, passing stream. Replays are not independent power cycles.

## Campaign management

```powershell
python fpga_eval/campaign.py plan --firmware D:/feval/fw-new --level standard --scope PHYSICAL --mhz 50 --out D:/feval/plan.json
python fpga_eval/campaign.py plan --firmware D:/feval/fw-new --level comprehensive --scope PHYSICAL --out D:/feval/full-plan.json
```

`standard`: all pages at the selected clock, cycles/instret on each page.
`comprehensive`: three cores, all pages, four grant-gap profiles, four clock bins,
and all supported HPM events on nonempty representative pages for every
precision/workload class. Add `--all-hpm` for the much larger full cross-product.
Plans are explicit JSON with identities and job counts; large physical campaigns
can take days. Inspect and select the scope before execution.

Board mappings can use `baseline@25`, `baseline@50`, `nn@50`, etc. Simple names
are accepted only when their actual build frequency matches the requested bin.

```powershell
python fpga_eval/campaign.py run --plan D:/feval/plan.json --firmware D:/feval/fw-new --scope PHYSICAL --boards D:/feval/boards.json --out D:/feval/campaign-new --limit 3
```

Resume by rerunning the same command/output. Completed result identities are
checked. Failed directories are retained. `--skip-unavailable` records missing
or timing-failed frequency builds as `NOT_RUN`; the campaign stays `PARTIAL`.
An RTL plan is separate and uses the testbench's 100 MHz simulated clock, not a
physical 100 MHz claim.

## Analysis and export

```powershell
python fpga_eval/analyze.py --firmware D:/feval/fw-new --runs D:/feval/run-a D:/feval/run-b --out D:/feval/report-new
python fpga_eval/implementation.py --firmware D:/feval/fw-new --boards D:/feval/b50-new D:/feval/n50-new --out D:/feval/implementation.json
python -m pip install -r fpga_eval/requirements-plots.txt
python fpga_eval/plot.py --report D:/feval/report-new/report.json --implementation D:/feval/implementation.json --out D:/feval/figures
```

Physical analysis additionally requires `--boards` with a matching configuration
mapping. Analysis revalidates raw words and receipts, never treats host execution
as performance, and exports JSON, CSV and Markdown. Figures are standalone
SVG/PNG. Statistics retain individual samples, median, mean, min/max and stdev.
Most pilot RTL cases have one timed sample plus verified reset replay; do not
claim three independent physical trials for them.

Ratios require matching ELF, workload/precision, clock, memory profile and event
cohort. Packed and end-to-end comparisons are separate, and ratios below one
remain visible. Missing, unsupported and failed measurements never produce a
ratio. Replayed HPM data is retained per selector, so instruction counts and
timing can be checked before interpreting cross-selector event ratios.

## Power, energy and temperature

See [the detailed Chinese equipment/wiring guide](POWER_GUIDE_zh.md), also saved
at the user's requested project root. Linux `telemetry.py` is read-only and
requires explicit channel selection; `power.py` integrates synchronized rail
samples and rejects undersampled or unaligned windows. Units follow the
[Linux hwmon ABI](https://docs.kernel.org/hwmon/sysfs-interface.html).

No external trigger pin, calibrated instrument or seconds-long power-batch
firmware is currently present. Short per-kernel energy measurement requires
that additional equipment-dependent integration. Power/energy remains
`NOT_RUN`; vectorless tool estimates are labeled separately. Temperature traces
can be collected when an identified sensor is available.

## Files and preservation

- `sw`, `generate.py`, `model.py`: common firmware, independent gold, matrix.
- `rtl`: isolated system/monitor, 4096-word capture, board top and testbenches.
- `tcl`: matched board implementation, bounded clock setup and JTAG transport.
- `results.py`, `analyze.py`: strict decoding, cohort matching and exports.
- `campaign.py`: explicit plans, bounded runs, resume and missing-cell handling.
- `power.py`, `telemetry.py`, `plot.py`: equipment interfaces and report figures.
- `tests`: failure, identity, 64-bit, pairing, Tcl serialization and energy tests.

Large Vivado products and simulator binaries stay outside Git. Compact source,
ELF/ROM, raw captures, routed reports and reproducible summaries are published
under `fpga_eval_results`. Its `release.json` records original paths and omitted
binary hashes; `files.json` seals every included file. `publish.py` creates a new
packet and refuses an existing output directory. `audit.py` revalidates raw
signatures and reconstructs coverage, comparisons and implementation summaries.
No existing L0/L1/L2 packet is rewritten.
