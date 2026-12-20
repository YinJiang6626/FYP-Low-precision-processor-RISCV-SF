# Project workflow

## Branch management

The user authorizes autonomous branch management for the development work they request. Create the appropriate branch, commit completed milestones, and push them without requesting confirmation for each routine Git operation.

- Push project work to `sf`: `https://github.com/YinJiang6626/FYP-Low-precision-processor-RISCV-SF.git`.
- Preserve `origin` as the hardware author's upstream. Do not push student work there.
- Use a separate `codex/<stage>-<purpose>` branch for each development stage. Start each stage from its accepted predecessor, not from an older `main`.
- L0 baseline: `codex/l0-full-validation`, commit `1e091f049a839c4e560528f5f795863c0d6aba50`.
- L1 branch: `codex/l1-assembler-support`, created directly from that L0 baseline.
- L1 accepted baseline: `5d9cbeda781de0aa5572fb1cff6665612b5fd5b4`.
- L2 branch: `codex/l2-clang-intrinsics`, created directly from that L1 baseline. Preserve published L1 sources and evidence; implement L2 under `compiler/l2` and `compiler_test/l2`.
- L2 accepted baseline: `4e1144e6e865d439d11d1f655a4561bc2660e389`.
- FPGA comparison platform: `codex/fpga-comparison-platform`, based on that L2 commit. Keep all published L0/L1/L2 files byte-identical; put the new platform under `fpga_eval`.
- Preparation optimization: `codex/fpga-preparation-optimization`, based on accepted platform commit `37ff8e9160aa44166d05eb09e2a1deae6d53168f`. Preserve `fpga_eval` and `fpga_eval_results` byte-identically, in addition to L0/L1/L2; implement and publish the new work under `fpga_opt` and `fpga_opt_results`.
- Chronological cycle tracing: `codex/fpga-chronological-trace`, from the checkpoint on `codex/fpga-cycle-tracing` (accepted optimization `9f86879`, plus the user-requested L0 test-directory relocation). Preserve `fpga_eval`, `fpga_eval_results`, `fpga_opt`, and `fpga_opt_results`; implement under `fpga_trace` and publish under `fpga_trace_results`.
- INT2 packing and compiler-call optimization: `codex/int2-packing-call-optimization`, from accepted trace commit `78b13db2dbdcf13abbc179799f87bbf5e504ef8d`. Preserve all previous sources/results including `fpga_trace` and `fpga_trace_results`. Implement under `int2_opt`, publish under `int2_opt_results`. Optimize the NN software/compiler usage as requested; keep explicit ablations and existing reference paths. Existing PULP pack instructions may be used, but do not describe them as a new INT8-to-INT2 instruction.
- INT32-to-INT8 requantization: `codex/int32-int8-quantization`, from accepted INT2 optimization commit `6ddb88bd1a75664df1ebdac3db233858f4836a9d`. Preserve all prior stage sources/results, including `int2_opt` and `int2_opt_results`. Implement under `quant8_eval`, publish under `quant8_eval_results`. Distinguish numerical quantization from storage packing. Pair identical software on baseline/NN, and do not attribute fixed-scale specialization or inherited INT8 dot-product gains to the new INT2/INT4 hardware.
- Keep L0 history intact. Put L1 assembler/disassembler work and later L1 fixes on the L1 branch. Use a separate L0 fix branch if L0 itself needs a correction.
- Merge into `main` when the user requests integration; do not treat a request to develop the next stage as an instruction to merge.
- Inspect branch, status, staged diff and upstream before commits or pushes. Stage intended paths explicitly and leave unrelated existing changes alone.
- Do not force-push or rewrite published history unless the user explicitly requests it.
- Report the pushed branch and commit, and distinguish local validation from remote CI status.

## Existing workspace changes

At L1 initialization, the workspace already had deletions under `compiler/l0/01_test/` and an untracked `compiler_test/l0/01_test/` directory. The user subsequently explicitly requested committing pending work before the tracing branch. That relocation is now recorded on `codex/fpga-cycle-tracing`; the README, bitstream and probes were verified byte-identical before moving. Do not undo that relocation.

## Validation and scope

- Preserve byte-level identities in frozen sources and published L0 evidence. Do not normalize line endings in source-hashed files or generated reports.
- Use `DATE2020-local-v1` and the actual encoding manifest, rather than the early illustrative `lp.dot8/lp.dot4` encodings, for compiler work.
- The published L0 software, RTL simulation and 50 MHz implementation passed. Physical execution of the full L0 suite is still `NOT_RUN`; do not describe it as a completed board test.
- Run checks relevant to changed code. Documentation-only changes do not require repeating Vivado or FPGA runs.
