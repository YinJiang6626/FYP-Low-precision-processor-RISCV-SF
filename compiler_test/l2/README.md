# L2 compiler and RTL evidence

Accepted software baseline: L1 `5d9cbeda781de0aa5572fb1cff6665612b5fd5b4`.
Local ABI: DATE2020-local-v1, RV32 ILP32, `+xfypnn` / `xfypnn1p0`.
Physical board execution: **NOT_RUN**. Results below are complete-wrapper XSim cycles.

## Validation

- Real modified Clang and LLVM 21.1.8: all 74 forms at O0/O2/O3; opt and llc; register pressure and machine verification.
- Disabled feature, RV64, arity and pointer diagnostics; portable fallback; qnt read effects and threshold mutation.
- Independent Python gold: 3,070 instruction vectors, 81 groups; 1,903 signature words; 828 benchmark records.
- Native scalar suite and actual Clang-generated RV32 code agree with the same gold.

## Cycle comparison

Three trials per variant. Values are medians; raw cycles, min/max, scopes and checksums are retained in [benchmark.json](benchmark.json).
The 10 ns simulation clock does not establish physical FPGA operating frequency.
Dispatch, API checks and call overhead are included. Packed kernels exclude preparation.
The pack+call column sums separately measured packing and builtin kernel medians.
Packing covers both operands. GEMM B is already transposed; transpose cost is excluded.
Each GEMM reuses packed B across three output rows. Speedups below compare the two packed variants.
Runtime preparation and ordinary scalar C comparisons are separately reported in the JSON; ratios below one indicate a slowdown.

| Case | Scalar packed cycles | Builtin packed cycles | Packed speedup | Pack once cycles | Pack + builtin call |
|---|---:|---:|---:|---:|---:|
| dot_w8_n3 | 200 | 170 | 1.176x | 419 | 589 |
| dot_w8_n4 | 192 | 139 | 1.381x | 463 | 602 |
| dot_w8_n5 | 216 | 163 | 1.325x | 527 | 690 |
| dot_w8_n7 | 246 | 193 | 1.275x | 615 | 808 |
| dot_w8_n8 | 238 | 150 | 1.587x | 659 | 809 |
| dot_w8_n9 | 262 | 174 | 1.506x | 723 | 897 |
| dot_w8_n15 | 338 | 215 | 1.572x | 1007 | 1222 |
| dot_w8_n16 | 330 | 172 | 1.919x | 1051 | 1223 |
| dot_w8_n17 | 354 | 196 | 1.806x | 1115 | 1311 |
| dot_w8_n65 | 906 | 328 | 2.762x | 3467 | 3795 |
| dot_w8_n257 | 3114 | 856 | 3.638x | 12875 | 13731 |
| dot_w8_n1027 | 11976 | 2998 | 3.995x | 50595 | 53593 |
| gemm_w8_m3_n4_k7 | 3115 | 2462 | 1.265x | 1995 | 4457 |
| gemm_w8_m3_n4_k8 | 3019 | 1946 | 1.551x | 2149 | 4095 |
| gemm_w8_m3_n4_k9 | 3307 | 2234 | 1.480x | 2373 | 4607 |
| gemm_w8_m3_n4_k17 | 4410 | 2497 | 1.766x | 3745 | 6242 |
| gemm_w8_m3_n4_k63 | 10840 | 4307 | 2.517x | 11599 | 15906 |
| dot_w4_n3 | 200 | 170 | 1.176x | 418 | 588 |
| dot_w4_n4 | 215 | 185 | 1.162x | 462 | 647 |
| dot_w4_n5 | 230 | 200 | 1.150x | 506 | 706 |
| dot_w4_n7 | 260 | 230 | 1.130x | 594 | 824 |
| dot_w4_n8 | 215 | 139 | 1.547x | 638 | 777 |
| dot_w4_n9 | 239 | 163 | 1.466x | 702 | 865 |
| dot_w4_n15 | 329 | 253 | 1.300x | 966 | 1219 |
| dot_w4_n16 | 284 | 150 | 1.893x | 1010 | 1160 |
| dot_w4_n17 | 308 | 174 | 1.770x | 1074 | 1248 |
| dot_w4_n65 | 722 | 240 | 3.008x | 3306 | 3546 |
| dot_w4_n257 | 2378 | 504 | 4.718x | 12234 | 12738 |
| dot_w4_n1027 | 9032 | 1590 | 5.681x | 48034 | 49624 |
| gemm_w4_m3_n4_k7 | 3284 | 2907 | 1.130x | 1925 | 4832 |
| gemm_w4_m3_n4_k8 | 2744 | 1815 | 1.512x | 2079 | 3894 |
| gemm_w4_m3_n4_k9 | 3031 | 2102 | 1.442x | 2303 | 4405 |
| gemm_w4_m3_n4_k17 | 3859 | 2234 | 1.727x | 3605 | 5839 |
| gemm_w4_m3_n4_k63 | 9077 | 3972 | 2.285x | 11039 | 15011 |
| dot_w2_n3 | 200 | 170 | 1.176x | 417 | 587 |
| dot_w2_n4 | 215 | 185 | 1.162x | 461 | 646 |
| dot_w2_n5 | 230 | 200 | 1.150x | 505 | 705 |
| dot_w2_n7 | 260 | 230 | 1.130x | 593 | 823 |
| dot_w2_n8 | 275 | 245 | 1.122x | 637 | 882 |
| dot_w2_n9 | 290 | 260 | 1.115x | 681 | 941 |
| dot_w2_n15 | 380 | 350 | 1.086x | 945 | 1295 |
| dot_w2_n16 | 378 | 142 | 2.662x | 989 | 1131 |
| dot_w2_n17 | 402 | 166 | 2.422x | 1053 | 1219 |
| dot_w2_n65 | 1098 | 208 | 5.279x | 3225 | 3433 |
| dot_w2_n257 | 3882 | 376 | 10.324x | 11913 | 12289 |
| dot_w2_n1027 | 15048 | 1078 | 13.959x | 46753 | 47831 |
| gemm_w2_m3_n4_k7 | 3284 | 2907 | 1.130x | 1925 | 4832 |
| gemm_w2_m3_n4_k8 | 3464 | 3087 | 1.122x | 2079 | 5166 |
| gemm_w2_m3_n4_k9 | 3644 | 3267 | 1.115x | 2233 | 5500 |
| gemm_w2_m3_n4_k17 | 4987 | 2138 | 2.333x | 3535 | 5673 |
| gemm_w2_m3_n4_k63 | 13074 | 4993 | 2.618x | 10759 | 15752 |

## Reproduce and inspect

- [Source and commands](../../compiler/l2/README.md)
- [Compiler checks](01_codegen/result.json)
- [ELF](02_target/test.elf), [disassembly](02_target/disasm.stdout.txt), [image build](02_target/build.json)
- [Golden signature](02_target/expected.json), [actual signature](02_target/actual.hex), [RTL execution](02_target/run.json)
- [Native execution](03_host/host.json)

Run `python compiler/l2/audit.py` to recompute the evidence without external LLVM or Vivado.
CI reruns portable C and the evidence audit; it does not rebuild LLVM or rerun XSim.
