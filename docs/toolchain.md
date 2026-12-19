# L0 工具链与运行环境

本记录对应 2026-12-19 的完整 L0。实现和命令见 [`l0/full/README.md`](../l0/full/README.md)，结果见 [`02_full/README.md`](../compiler_test/l0/02_full/README.md)。

| 工具/目标 | 本机实测版本或配置 |
|---|---|
| Python | 3.12.10 |
| RISC-V GCC | xPack GNU RISC-V Embedded GCC 15.2.0 |
| RISC-V objdump/binutils | xPack 2.45 |
| 本机 C 编译器 | MinGW-W64 x86_64 GCC 9.5.0（Vivado 自带工具目录） |
| RTL 仿真/实现 | Vivado/XSim 2026.2，SW Build 6713330 |
| RISC-V | RV32IMC + Zicsr，ILP32，小端，裸机 |
| 硬件配置 | CV32E40P，COREV_PULP=1，COREV_XPULPNN=1，COREV_CLUSTER=0，FPU=0，ZFINX=0 |
| 板卡目标 | KV260/K26，`xck26-sfvc784-2LV-c` |
| 最终时钟约束 | 20.000 ns，名义 50 MHz；需要与实板 PS 时钟读回相匹配 |

本机交叉编译器前缀是：

```text
C:/Users/CEG/AppData/Local/xPacks/riscv-none-elf-gcc/xpack-riscv-none-elf-gcc-15.2.0-1/bin/riscv-none-elf-
```

用 `RISCV_GCC_PREFIX` 或 `build.py --prefix` 显式指定。构建进程会把工具目录加入自己的 PATH，避免 Windows 下依赖 DLL 查找失败。完整精确编译命令保存在交付证据的 `build.json` 中。

本机 C 编译器位于 `D:/AMD/AMDDesignTools/2026.2/Vivado/tps/mingw/10.0.0/win64.o/nt/bin/gcc.exe`；目录中的 `10.0.0` 不代表实际 GCC 版本，其 `--version` 返回 9.5.0。

默认目标优化为 O2；使用 `-fno-lto`、`-fno-tree-vectorize` 和 `-fno-tree-slp-vectorize`，使初始标量 baseline 保持明确。`-nostdlib/-nostartfiles/-ffreestanding` 避免依赖 OS/libc；`-msmall-data-limit=0/-mno-relax/-mcmodel=medany` 与现有启动及链接环境配合。全部 74 种 wrapper 还在 O0/O2/O3 单独编译并检查实际机器码。

启动使用 `verification/sw/common/crt0.S`、`vectors.S`、`link.ld`。复位入口 0x200，IMEM 64 KiB，DMEM 64 KiB。启动代码设置栈、清 BSS、配置 trap vector，并写 `mcountinhibit=0`。异常入口记录 mcause/mepc 并发布失败；程序返回后发布 signature 的地址、长度和完成状态。

`lp_cycles()` 使用 RV32 的 cycleh/cycle/cycleh 重读，保留 64 位周期值；短窗口输出低 32 位差值前检查是否超过 uint32 范围。周期窗口在裸机中包住计算；XSim 总周期、板级 elapsed、kernel CSR 周期和电脑耗时是不同指标。原始周期及空窗口开销都随结果保留。

这版测试程序直接初始化到 PL 内存中，不由 KV260 ARM/Linux 执行。Linux 提供已启动的 PS 环境；Windows 通过 Vivado 自带 XSDB 和 Hardware Manager/JTAG/VIO 配置 PL0、加载镜像、启动 RISC-V、读回结果。测试不需要先构建 Linux 驱动或引入操作系统 runtime。

XSim 的 10 ns testbench 时钟用于功能/周期仿真，不是对 FPGA 能达到 100 MHz 的时序承诺。FPGA 可用频率由最终实现报告和板上时钟共同确定。
