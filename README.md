# FYP: Low-Precision RISC-V Processor

> 中文摘要：本项目基于 OpenHW CV32E40P 实现 DATE 2020 XpulpNN 范围内的 4/2-bit packed ALU、dot/sdot 与双通道阈值量化，并提供独立模型、整核仿真、FPGA 实现及 KV260 实板运行证据。

This Final Year Project extends a frozen CV32E40P baseline with a local `DATE2020-local-v1` low-precision ABI. It implements 72 instruction forms: packed 4-bit and 2-bit arithmetic, dot/sdot operations, and two quantization forms. It does not claim binary compatibility with the paper authors' compiler or include later MAC&LOAD, NN-RF, or unequal-width dot-product extensions.

**Student compiler work, full L0 (2026-12-19):** the independent C reference,
packing, all 72 new helpers plus two legacy INT8 dot helpers, 3,070 instruction
vectors and 135 variable-length kernel cases now pass complete-wrapper XSim.
The final 50 MHz board image also meets timing (WNS +1.517 ns, WHS +0.010 ns);
physical execution of this new full suite is pending a connected board.
See the [L0 implementation and reproduction manual](l0/full/README.md) and
[current acceptance record](compiler_test/l0/02_full/README.md), which separately
records simulation, implementation and physical-board status.

**L1 assembler/disassembler (LLVM 21.1.8):** the local `+xfypnn` extension
recognizes all 72 new forms and two legacy INT8 dot forms as `xpulpnn.*`
mnemonics. All 3,922 encoding/register cases match L0 `.insn` bytes; the
bare-metal mnemonic example also passes complete-wrapper XSim. See the
[implementation guide](compiler/l1/README.md) and [acceptance evidence](compiler_test/l1/README.md).

**L2 C API and compiler integration (LLVM/Clang 21.1.8):** all 74 forms have
typed Clang builtins, LLVM intrinsics and SelectionDAG patterns. A common C API
selects builtins or portable scalar C. Signed INT8/INT4/INT2 dot and small GEMM
kernels, checked packing and separate requantization are validated against
independent Python gold and complete-wrapper RTL. Codegen checks cover O0/O2/O3,
feature/type diagnostics, constrained register allocation and qnt memory ordering.
The 51-case benchmark matrix retains 828 records with three trials, packing
costs and scalar comparisons. Physical L2 execution is `NOT_RUN`. See the
[L2 guide](compiler/l2/README.md) and [compiler/RTL evidence](compiler_test/l2/README.md).

## Architecture

```mermaid
flowchart LR
  ID[Decode and forwarding] --> ALU[4/2-bit packed ALU]
  ID --> DOT[DOT4/DOT2 balanced reduction]
  ID --> QNT[qnt execution packet]
  QNT --> DRAIN[Drain normal LSU/writeback]
  DRAIN --> SEARCH[Two independent threshold searches]
  SEARCH <--> LSU[Tagged LSU/OBI side port]
  ALU --> WB[Register writeback]
  DOT --> WB
  SEARCH --> WB
```

Each 32-bit packed word has eight Q4 lanes or sixteen Q2 lanes. A quantization instruction converts two signed-16 accumulators through two threshold tables that are 64 bytes apart. Results write back only at the final done handshake, preserving ordinary LSU response ownership.

## Repository layout

| Path | Contents |
|---|---|
| [`rtl`](rtl) | Core overlays, low-precision execution units and FPGA wrapper |
| [`verification`](verification) | Independent models, software kernels, SV test benches and runners |
| [`scripts`](scripts) | Vivado project and OOC implementation Tcl scripts |
| [`docs`](docs) | Design ABI, paper analysis, test index and final report |
| [`vendor/cv32e40p`](vendor/cv32e40p) | Frozen upstream source and provenance manifest |
| [`compiler`](compiler) | Staged student compiler sources and reproducible LLVM/Clang patches |
| [`compiler_test`](compiler_test) | Frozen L0/L1/L2 acceptance images, reports and offline audits |
| [`artifacts`](artifacts) | Compact evidence, fixed benchmark ROM and result summaries |

The original [`FYP.xpr`](FYP.xpr) is retained as a baseline reference. Its recorded SHA-256 is `9d348bcda279dbd563006ed12d1ae816f06b0ff66022e54145c753f7af3f0e82`. It deliberately preserves the original machine-specific source references, so it is provenance rather than a portable project file; use the RTL, scripts, and verification environment to reproduce the work on a new machine. Generated Vivado caches, checkpoints and simulation logs are intentionally not versioned.

## Quick verification

The portable test suite requires Python 3.12 or later and no proprietary FPGA tools.

```powershell
python -m unittest discover -s verification/tests -v
python scripts/check_public_repository.py --index
python verification/scripts/summarize_board.py
```

These checks validate the local ABI/model, source hashes, fixed ROM inputs and public repository boundary. They do not run XSim, Vivado, or a physical FPGA.

The board audit recomputes the published hardware comparison from raw captures and checks the recorded source/ROM identity. The helper encoding test uses a RISC-V GCC/objdump pair from `RISCV_GCC_PREFIX` or PATH (`riscv-none-elf-`, `riscv64-unknown-elf-`, or `riscv32-unknown-elf-`). It skips locally if unavailable; CI installs and requires the toolchain.

For a Windows host with compatible installed tools, run the full core regression:

```powershell
./verification/scripts/run_tests.ps1 -Config overlay_nn1 -Suite all -Seed 1
./verification/scripts/run_tests.ps1 -Config overlay_nn1 -Suite obi_stress -Seed 42 -GrantMax 7 -ResponseMax 11
./verification/scripts/run_tests.ps1 -Config overlay_nn1 -Suite obi_stress -Seed 20261020 -GrantMax 7 -ResponseMax 11
```

Adjust the local tool paths in the scripts for another machine. The shared FPGA-wrapper ROM is pinned under [`artifacts/verification/overlay_nn1/bench/1/20261021-114500-136671`](artifacts/verification/overlay_nn1/bench/1/20261021-114500-136671).

## Results

**INT32 to INT8 quantization:** the [new quantization evaluation](quant8_eval/README.md)
measures scaling, rounding, saturation and packing with matched baseline/NN software.
See [real cycle CSVs, four-phase figures and the first-four-values A1 timeline](quant8_eval_results/README.md).
Earlier INT2 preparation figures measure packing of values already in range, not arbitrary INT8 quantization.

**INT2 packing and compiler-call optimization:** the [optimization ladder](int2_opt/README.md)
removes repeated value checks under an explicit trusted-input contract, improves
packing, and separates ordinary calls, inline specialization and inherited
`cv.pack` assistance. See the [new cycle evidence and figures](int2_opt_results/README.md).
The compiler remains the accepted L2 Clang at O2; no new automatic GEMM pass or
INT8-to-INT2 hardware compression instruction is claimed. Physical execution
and power remain `NOT_RUN`.

**Chronological cycle tracing:** the [new tracing workflow](fpga_trace/README.md)
checks every output in every round, captures lossless RTL cycle CSVs and publishes
the [A1 → B → G1 → check viewer and figures](fpga_trace_results/README.md).
The same common ELF compares scalar C, the existing INT8 baseline and NN.
First-round and complete-reuse speedups are reported separately. These are
100 MHz RTL measurements; physical execution and power remain `NOT_RUN`.

**Preparation optimization:** the [follow-up experiment](fpga_opt/README.md)
retains historical paths in a common ELF, fuses checked packing/transpose/im2col,
tiles GEMM and adds fair raw-input scalar and stronger existing INT8 baselines.
See the [Chinese cause analysis and measured results](fpga_opt_results/分析与结果_zh.md).
Physical execution and power for this experiment remain `NOT_RUN`.

**L2-based FPGA comparison platform:** the new [evaluation workflow](fpga_eval/README.md)
uses one common ELF across frozen baseline, disabled-overlay control and NN cores.
The [acceptance packet](fpga_eval_results/README.md) contains complete 277-case host
functional checks, a bounded RTL performance regression covering all 74 native
forms, and matched baseline/NN 50 MHz routed reports. This new platform's physical
execution and measured power remain `NOT_RUN`; the hardware results below are
the earlier fixed-benchmark release. See the [power equipment and wiring guide](fpga_eval/POWER_GUIDE_zh.md).

**KV260 hardware validation, 2026-10-29: PASS.** Both frozen baseline and XPulpNN images passed two fresh JTAG programming trials at register-derived nominal 50 MHz. Each trial captured 472 words, including 356 matching deterministic outputs. Native kernels took 9.025–23.718× fewer cycles than this project's scalar kernels; for the main MatMul/Conv workloads, preparation plus kernel speedup was 2.039–2.282×. The full NN board design meets 20 ns with WNS +0.338 ns and WHS +0.012 ns. See the [physical board report and reproduction steps](docs/results/kv260-board-validation.md) and [raw evidence](docs/results/board-2026-10-29).

The following OOC and functional figures are the historical 2026-10-21 release snapshot:

Functional release evidence reports PASS for 19 top-level groups and 42 leaf tests; three OBI stress seeds have current RTL/testbench hashes. The full expanded system OOC implementation meets 20 ns (50 MHz): 8,745 LUT, 2,863 FF, 7 DSP, 32 BRAM tiles, WNS +0.594 ns and WHS +0.025 ns. The NN-enabled 10 ns OOC implementation does not meet timing and remains recorded as a failure.

The main benchmark comparison is the project’s portable legacy XPULP dot8 path against the native low-precision path. It includes the legacy path's required unpack/sign-extension and software quantization. It is not the paper authors' optimized baseline, and whole-program cycles are not used as speedup.

- [Final validation report](docs/results/xpulpnn-route-a-validation.md)
- [KV260 physical validation report](docs/results/kv260-board-validation.md)
- [Verification evidence index](docs/results/verification-index.md)
- [Benchmark comparison](docs/results/benchmark-comparison.md)
- [Independent RTL review](docs/results/independent-review.md)
- [Approved local ABI specification](docs/superpowers/specs/2026-10-20-xpulpnn-cv32e40p-design.md)

## Scope limits

The results include physical execution of the fixed benchmark on KV260 through a PS-clocked, JTAG-controlled top. The FPGA image is volatile; QSPI/boot media were not programmed. The clock is register-derived nominal 50 MHz, without an oscilloscope measurement. Power consumption, long-duration reliability, and real-model accuracy remain unmeasured. The historical delivery source manifest describes the 2026-10-21 snapshot; board build manifests cover the new hardware sources.

## License and third-party code

Original project files are released under [Apache-2.0](LICENSE). The frozen CV32E40P source and recursive vendor components retain their own licenses; see [Third-party notices](THIRD_PARTY_NOTICES.md) and [`vendor/cv32e40p`](vendor/cv32e40p).
