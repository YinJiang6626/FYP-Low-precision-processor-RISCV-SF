# Preparation and kernel optimization

Branch `codex/fpga-preparation-optimization`, based on accepted platform commit
`37ff8e9160aa44166d05eb09e2a1deae6d53168f`. Published L0/L1/L2, `fpga_eval`
and `fpga_eval_results` remain byte-identical. This directory implements a new
experiment using the same core RTL, memory system, clock, counters and transport.

## Why the old end-to-end path was slower

1. The original packer validates each row in one traversal and packs in a second.
   Runtime width, division, lane extraction and variable shifts add work that the
   unpacked scalar MAC loop does not need.
2. B is first transposed into a temporary byte array, then validated and packed.
   Conv additionally materializes im2col into bytes before packing that matrix.
3. Generic GEMM calls a checked, width-dispatched, noinline dot function for every
   output. This repeats pointer/shape checks and tail handling and reloads A for
   each output column.
4. The frozen scalar Conv result is **kernel-only after untimed im2col**. Comparing
   it directly with an NN window that includes im2col is not a fair raw-input
   end-to-end comparison. It remains a labeled historical result, excluded from
   the fair Conv baseline envelope.
5. With int8 source activations and weights, a one-output short dot may cost more
   to pack than it saves in multiply work. Existing INT8 dot instructions in the
   baseline are a stronger reference than generic low-bit unpack/repack code.

The historical INT2 K=63 dot illustrates the issue: its published NN window was
5,052 cycles versus scalar C's 864, while prepacked NN took 789. Its separately
measured preparation window took 4,478 cycles. These windows have different
checksum work, so those numbers are diagnostic, **not an additive time partition**.

## Implemented changes

- Checked, single-pass width-specialized packing. Four byte lanes are compressed
  with word masks/shifts. The SWAR range check verifies signed representability;
  input checks have not been moved outside the timed end-to-end path.
- Aligned loads only when the address is actually aligned, with a byte-load path
  otherwise. All offsets 0–3 and partial words are tested; tails are zero padded.
- B transpose and packing are fused, processing four columns together. This same
  improvement is available to the stronger INT8 baseline.
- Conv im2col and packing are fused directly from the same image, including every
  activation reuse. The scalar end-to-end reference also includes its im2col.
- A four-output GEMM tile shares A loads and removes repeated public dot calls.
  It consumes only complete zero-padded packed words. The software packed path
  and INT8 baseline use the same tiling structure.
- A transparent structural dispatch policy uses scalar for `M*N < 16` or `K < 8`;
  otherwise it uses NN packed on NN hardware and INT8 packed on baseline hardware.
  It has no benchmark-ID branches, timing probes or table of measured winners.
  It is a simple policy and is not promised to beat every measured alternative.

## Fair comparison rules

All paths use **one common ELF/ROM**, identical logical inputs, shapes, bit widths,
modulo-2^32 accumulation, bias, output checksum, reuse count, memory profile,
CSR boundaries and clock. Host execution validates semantics only. Width-specific
intrinsics are selected only when supported; INT8 dot remains usable on baseline.
No core RTL or compiler optimization level is changed for one competitor.
Common input generation and fixed bias initialization are outside every window.
Dispatch, calls/returns and the ordered output checksum are inside. Explicitly
prepacked variants allow preparation outside; every end-to-end variant performs
its own required preparation inside the window. The historical Conv scalar
variant remains kernel-only after untimed im2col, as described above. No timing
overhead is subtracted.

Sixteen variants preserve the historical implementations and add checked optimized
preparation, prepacked and end-to-end paths, a scalar reference including Conv
preparation, and raw-INT8 packed reference paths. The original implementations
are included from the frozen source. Both source sets use the same compiler flags.

| Variant IDs | Timed work |
|---|---|
| 0–7 | Historical scalar kernel, software/legacy/native packed kernels, their packed end-to-end paths and preparation |
| 8 | Fair scalar end-to-end, including Conv im2col for every activation reuse |
| 9 | Optimized low-bit preparation and prepared-buffer checksum |
| 10 / 11 | Optimized native prepacked / end-to-end |
| 12 | Optimized software packed end-to-end |
| 13 / 15 | Strong existing INT8 dot end-to-end / prepacked |
| 14 | Structural adaptive end-to-end policy |

New C routines are private bounded experiment kernels, not replacements for the
published checked L2 API. Callers supply valid, nonaliasing buffers and the matrix
generator's bounded dimensions; preparation capacity is 1,024 words per matrix.
`opt_gemm` requires valid width and correctly zero-padded input words. The tests
check range errors in packing but do not claim a general public API for arbitrary
untrusted shapes or pointers. Fused packing may partially write its destination
before reporting a range error; callers discard that output. It is not a
transactional replacement for the historical two-pass API. All benchmark
competitors receive the same valid, representable inputs.

The main conservative comparison also reports the **best observed eligible
baseline** among scalar, strong INT8 and baseline dispatch. For dot/GEMM this
includes the faster historical scalar result; for Conv its untimed-im2col result
is ineligible. This envelope is explicitly post-hoc descriptive analysis, not a
deployable policy. Slower NN results remain in the report.

The 105 mathematical dot/GEMM/Conv cases come unchanged from the accepted matrix.
Packing, transpose and im2col are measured from int8 source buffers. Benefits of
already low-bit-stored model weights are not assumed. Weights are prepared once
per timed reuse group; activation preparation is repeated, equally for both
packed end-to-end competitors. This is not a real-model accuracy experiment.

## Reproduction

From the repository root, using fresh output paths:

```powershell
python -m unittest discover -s fpga_opt/tests -v
python fpga_opt/build.py --host --out artifacts/fpga_opt/host-new
python fpga_opt/run_host.py --firmware artifacts/fpga_opt/host-new --out artifacts/fpga_opt/host-check-new
python fpga_opt/build.py --out artifacts/fpga_opt/fw-new
python fpga_opt/experiment.py --firmware artifacts/fpga_opt/fw-new --config baseline --out D:/feval/opt-baseline-new
python fpga_opt/experiment.py --firmware artifacts/fpga_opt/fw-new --config nn --out D:/feval/opt-nn-new
python fpga_opt/experiment.py --firmware artifacts/fpga_opt/fw-new --config control --out D:/feval/opt-control-new
```

The bounded acceptance plan has 22 jobs each for baseline/NN and three control
jobs. It includes three precisions, short/long/zero dots, GEMM, Conv, reuse, three
memory profiles and selected load/load-stall HPM replays. Two small/medium pages
use three timed trials; other jobs use one trial. Every job also verifies a full
soft-reset replay. It is not all 105 cases on RTL, nor independent physical trials.
Resume the same command: completed results are independently audited before reuse.
Failed directories are retained and are never silently overwritten.
Supplemental pages 33, 51 and 26 align the three precisions' largest GEMM/reuse,
all Conv shapes and 1,027-element dot coverage despite the two-case page boundaries.

The accepted tool paths/environment overrides from `fpga_eval/README.md` apply.
The new firmware fits the original 64 KiB instruction and 64 KiB data memories.
The frozen platform's generic build wrapper can produce fresh FPGA images:

```powershell
python fpga_eval/build_board.py --firmware artifacts/fpga_opt/fw-new --config baseline --mhz 50 --out D:/feval/ob50-new
python fpga_eval/build_board.py --firmware artifacts/fpga_opt/fw-new --config nn --mhz 50 --out D:/feval/on50-new
```

With an initialized, connected KV260, the **new protocol runner** is required:

```powershell
python fpga_opt/run_board.py --board D:/feval/on50-new --page 32 --trials 3 --out D:/feval/opt-physical-new
```

The runner checks bit/LTX/build/ROM identities, clock and nonce. Programming and
physical capture remain unexecuted when no target is available. Old firmware
bitstreams must not be used to claim execution of these optimized algorithms.

## Evidence

[Published Chinese analysis and measured results](../fpga_opt_results/分析与结果_zh.md)
and [raw packet](../fpga_opt_results/README.md). Recompute with:

```powershell
python fpga_opt/audit_opt.py
```

The audit checks source/file hashes, regenerates the Python matrix and gold,
decodes all host and RTL raw captures, reconstructs every comparison and checks
routed reports. It does not simulate or execute an FPGA. Power and real-board
performance are explicitly separate from RTL cycles and implementation timing.
