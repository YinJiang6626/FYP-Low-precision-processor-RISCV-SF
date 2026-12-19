# L2: typed C API and LLVM instruction selection

L2 starts at L1 commit `5d9cbeda781de0aa5572fb1cff6665612b5fd5b4` on
`codex/l2-clang-intrinsics`. L0 and L1 sources and published packets are preserved.
The extension remains the project-owned **DATE2020-local-v1**, LLVM feature
`+xfypnn`, ISA spelling `xfypnn1p0`, RV32 ILP32 little endian.

Compiler validation: **PASS**, 12 groups including O0/O2/O3, 148 independent
feature-negative compilations, opt/llc and three lit tests. Portable C and the
Clang-generated bare-metal suite pass independent Python gold. The accepted RTL
image, signatures and 828 timing records are in [the L2 packet](../../compiler_test/l2/README.md).
Physical board execution remains **NOT_RUN**.

This stage adds Clang builtins, typed LLVM IR intrinsics and SelectionDAG patterns
for all 72 INT4/INT2 forms plus the two existing signed INT8 dot forms. It uses
the same pinned [LLVM 21.1.8 source](https://github.com/llvm/llvm-project/tree/2078da43e25a4623cab2d0d60decddf709aaea28).
Clang's existing builtin-to-intrinsic mapping handles the frontend; no inline
assembly or source translator implements the API. L1's tied sdot operand encodes
the old accumulator. The machine instruction still has three assembly operands.

## C interface

Include `include/fyp_nn.h` and compile with the modified Clang:

```sh
clang --target=riscv32-unknown-elf -march=rv32imc_zicsr_xfypnn1p0 \
  -mabi=ilp32 -O2 -ffreestanding -Icompiler/l2/include -c example.c
```

```c
#include "fyp_nn.h"
uint32_t update(uint32_t acc, uint32_t a, uint32_t b) {
  return fyp_nn_sdotsp_n(acc, a, b);
}
```

`fyp_nn_<mnemonic with periods replaced by underscores>` returns unsigned
32-bit result bits. `abs` takes one word; sdot takes `(acc,a,b)`; qnt takes
`(activation_word,const int32_t *tables)`; other forms take `(a,b)`.
The `.sc` form broadcasts B's lowest lane. Lane zero is the lowest bits.
Arithmetic wraps according to the frozen local ABI, including average and abs.

The header selects builtins only for RV32 with `__riscv_xfypnn` defined.
`FYP_NN_FORCE_SCALAR` explicitly selects portable C. GCC and ordinary host builds
use that fallback. Packed values are bit patterns; this interface introduces no
new C vector ABI or implicit automatic recognition of ordinary C dot loops.

`qnt` reads two threshold tables at offsets 0 and 64 bytes. The base must be
64-byte aligned, at most `0xffffff80`, and both 64-byte channel regions must be
readable. Each channel's first `2^Q-1` int32 thresholds must be nondecreasing,
signed-16 values sign-extended to int32. Activations are signed16 in the low and
high halfwords. The intrinsic has argument-memory read effects; it is neither
`readnone` nor speculatable. Changed tables must affect subsequent results.
Alignment and accessible memory remain caller preconditions.

## Kernels and scope

`fyp_nn_kernels.h` declares checked packing, unpacking, arbitrary-length signed
dot (packed and runtime preparation), a small row-major GEMM with pretransposed
packed B, and scalar requantization. Widths are 8, 4 and 2. Dot and GEMM accumulate
modulo 2^32; incomplete words use scalar tails and ignore poisoned padding.
Pack rejects out-of-range input before touching the output. API buffers must
have the documented capacity and output/input storage must not overlap.
GEMM bias is one accumulator per output column. Empty inner dimensions yield bias.

Requantization is a separate scalar operation: signed 64-bit product, nearest
rounding with ties away from zero, then clamp. It is not the hardware `qnt`
instruction. Benchmark preparation includes range checking and packing.

The benchmark matrix uses dot lengths 3, 4, 5, 7, 8, 9, 15, 16, 17, 65, 257 and
1027; GEMM is 3x4 with K=7, 8, 9, 17 and 63, at each of the three widths.
Each variant runs three trials. The suite compares ordinary scalar C,
software packed C, and builtin packed C; dot additionally compares runtime
preparation. Separate `pack_once` measurements cover both operands. GEMM assumes
B is already transposed; transpose cost is excluded and is not a measured claim.
Packed B is reused across three output rows in each call. Reports retain case,
variant, scope, trial, raw cycles and checksum, and calculate median/min/max.
The first-call total includes measured packing plus the packed builtin call.
The complete signature contains 1,903 words, including 828 timing records.

## Reproduction

Python 3.12+, Git, CMake, Ninja and a C++17 host compiler are required. Source and
build products live outside this repository; `llvm.lock.json` pins the archive.
`prepare.py` applies the unchanged L1 patch and then the separate L2 patch.
Unknown local edits are refused. A matching unmodified LLVM 21.1.8 llvm-tblgen
may bootstrap the build; its identity is recorded. Otherwise LLVM builds it.
For a Clang host compiler that defaults to MSVC, `--host-target
x86_64-w64-windows-gnu --host-runtime-bin <MinGW bin>` selects MinGW and its
runtime; `--cc` and `--cxx` may both name clang.exe. `--host-opt O1` reduces
compiler build time; it does not change the tested RV32 program's optimization.
Use `--host-emulated-tls` when linking with a MinGW runtime configured for
emulated thread-local storage (including the local GCC 9.5 runtime).

```sh
python compiler/l2/build.py --work /path/to/llvm-l2 --jobs 4
python compiler/l2/run_tests.py --work /path/to/llvm-l2 --out artifacts/l2/codegen
python compiler/l2/run_host.py --cc gcc --out artifacts/l2/host
python -m unittest discover -s compiler/l2 -p test_l2.py -v
python compiler/l2/build_target.py --work /path/to/llvm-l2 \
  --prefix riscv64-unknown-elf- --out artifacts/l2/target
python l0/run_system_l0.py --image-dir artifacts/l2/target \
  --out artifacts/l2/system-sim --vivado-bin /path/to/Vivado/bin --max-cycles 30000000
python compiler/l2/publish.py --work /path/to/llvm-l2
python compiler/l2/audit.py
```

Choose fresh output directories for compiler/target runs. The host suite executes
portable C only. Full wrapper XSim executes the actual Clang-generated RV32 code.
Neither is a physical board test. Physical L2 execution remains `NOT_RUN` until
a board run is captured. Hardware and frozen L0/L1 images are not rebuilt here.

`run_tests.py` tests all forms at O0/O2/O3, independent ELF opcode decoding,
IR verification, llc lowering, feature/RV64/type rejection, scalar fallback and
qnt memory ordering. `suite.c` exercises independent L0 Python golden vectors,
packing, variable-length kernels, GEMM, requantization, input errors, live
accumulators and threshold mutation. Benchmark signatures retain raw cycles and
checksums for builtin/scalar and prepacked/runtime preparation separately.
Packing and unpacking process complete words with a bounded lane loop; they
avoid division/remainder for each element. Packing still validates every input
before writing any output. This cost is included in preparation measurements.
Instruction wrappers in the RTL image are compiled with five allocatable
registers and the machine verifier to exercise constrained allocation and accumulator copies;
the measured kernels use normal allocation. Offline `audit.py` recomputes the
golden signature, ELF opcodes, ROM bytes and cycle report, and checks source and
tool identities. Published simulation evidence is an execution record rather
than a replacement for rerunning Vivado.
