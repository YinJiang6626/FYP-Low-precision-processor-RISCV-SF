# L1 验收记录

本次 L1 基于已发布 L0 提交 `1e091f0`，开发分支为 `codex/l1-assembler-support`。固定 LLVM **21.1.8**，提交 `2078da43e25a4623cab2d0d60decddf709aaea28`。完整操作说明见 [`compiler/l1/README.md`](../../compiler/l1/README.md)。

## 结果

| 检查 | 实际结果 |
|---|---|
| 修改后的 LLVM 工具构建 | PASS：llvm-mc、llvm-objdump、llvm-readobj、FileCheck、not |
| 指令形式 | 72 个新增 INT4/INT2 形式 + 2 个既有 INT8 对照 |
| 寄存器与编码矩阵 | 3,922 个组合，覆盖 x0–x31，全部匹配冻结 ABI |
| L0/L1 对照 | 真实 GCC `.insn` 与 LLVM 助记符产生相同 `.text` 字节 |
| 对象反汇编/重新汇编 | 3,922 个组合逐字节不变 |
| sdot MC 操作数 | 13 个累加形式全部保留目的寄存器与旧累加值的绑定 |
| 扩展关闭 / RV64 | 全部 74 种形式均正确拒绝或保持未知解码 |
| 保留编码 | 376 个例子不被错误识别 |
| 错误操作数 | 6 个例子正确诊断 |
| 架构属性、option push/pop | PASS |
| 冻结 L0 ELF 反汇编 | 74 种形式、80 个 custom 指令地址全部匹配 |
| LLVM lit | 4/4 PASS，使用真实 FileCheck/not |
| 辅助代码单元测试 | 6/6 PASS |
| 补丁可复现性 | 在原始上游文件上实际 `git apply`，6 个结果文件的字节 hash 与构建源码相同 |
| 裸机 ROM 对照 | L0/L1 链接后整份 IMEM/DMEM 完全相同 |
| 整核 XSim | PASS：读回 `65` 和 `0x50415353` |
| FPGA 实板 | NOT_RUN；没有以软件或 RTL 测试替代实板证据 |

MC 验收共有 **16 个检查组**，原始记录为 [`01_mc/result.json`](01_mc/result.json)。原版 LLVM 21.1.8 对本项目助记符和 feature 的拒绝也已记录，避免把原版工具误认为适配后的工具。

## 接口与示例

```asm
# llvm-mc -triple=riscv32 -mattr=+xfypnn
xpulpnn.sdotsp.n a0, a1, a2
# 编码字 0xECC5857B，小端字节 7b 85 c5 ec
```

`xfypnn` 为本项目的本地扩展名，助记符使用 `xpulpnn.` 前缀。编码仍是 `DATE2020-local-v1`，不代表标准 RVV、上游 XCVsimd 或论文作者 ABI。

实际裸机示例的 C 函数调用 LLVM MC 生成的汇编函数，使用 `0xCDEF4321` 自点积与初值 5。整核 XSim 记录 **83 cycles**，涵盖启动、函数调用、计算、存储和完成扫描。这个程序比旧内联单样例多了函数调用，因此不把 83 与旧 62 cycles 的差值视为 L1 的性能变化。

## 原始证据

- [`01_mc`](01_mc)：实际 LLVM 输出、GCC 对照对象、编码矩阵、反汇编、MC/lit 诊断、构建来源及工具 hash。
- [`02_smoke`](02_smoke)：L0/L1 两个 ELF、汇编对象、ROM 初始化、构建记录和实际 XSim 输出。
- [`release.json`](release.json)：源码和交付文件 hash，阶段状态明确区分 MC、RTL 与实板。
- [`audit.json`](audit.json)：离线复核结果，可按下述命令重算。

```powershell
python compiler/l1/audit.py
```

审计从冻结 manifest 重建预期矩阵，重新解析真实 ELF 的 `.text`，对照 GCC 字节、反汇编寄存器、round-trip 输出、L0 ELF 地址、完整 ROM 与实际签名，并校验 LLVM 上游、补丁和工具来源记录。它不需要重新运行 LLVM 或 Vivado，也不会生成虚构的 FPGA capture。

本机工作目录是 `D:/project_in_process/llvm-l1`。源码归档、CMake/Ninja 缓存及编译出的可执行文件保留在那里，没有把大型第三方源码树或工具二进制加入本项目 Git 仓库。重建方法及新工具的具体路径见操作说明。

L0 的原始代码和已发布证据保持不变。L1 已建立从可读助记符到原有机器码的工程路径；C builtin、LLVM intrinsic 和自动选指令的实现留在后续阶段。
