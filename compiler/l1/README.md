# L1：真实 LLVM 汇编器与反汇编器适配

本阶段在 `codex/l1-assembler-support` 上开发，直接承接已发布的 L0 提交 `1e091f0`。它让 LLVM 直接识别项目低精度指令的助记符，并与 L0 使用 `.insn` 生成的机器码逐字节对照。这里实现的是 LLVM MC 支持；C builtin、LLVM intrinsic 和自动选指令属于 L2/L3。

## 固定的接口

上游版本固定为 **LLVM 21.1.8**，提交 `2078da43e25a4623cab2d0d60decddf709aaea28`。源码归档地址和 SHA-256 存在 [`llvm.lock.json`](llvm.lock.json)，不是随时间变化的 main 分支。

| 项目 | 本阶段约定 |
|---|---|
| 目标 | `riscv32` / `riscv32-unknown-elf`，与现有 RV32 裸机程序配合 |
| 软件扩展开关 | `+xfypnn`，本地版本 1.0 |
| 指令命名 | `xpulpnn.<L0 form>`，如 `xpulpnn.sdotsp.n` |
| 新扩展形式 | 原有 ABI 的全部 72 种 INT4/INT2 形式 |
| 对照形式 | 既有 INT8 `xpulpnn.dotsp.b`、`xpulpnn.sdotsp.b` |
| 编码 | 沿用 `DATE2020-local-v1`，opcode `0x7b`；没有重新分配 opcode |
| RV64 | 指令被 RV32 predicate 拒绝 |
| 原子/线程/特权状态 | 不新增；沿用硬件现状 |

`xfypnn` 是本项目的本地扩展名，不是标准 RISC-V 扩展，也不表示与论文作者的 XpulpNN 工具链或上游 `XCVsimd` 二进制兼容。名字带 `xpulpnn.` 用于区分本地指令与普通 RISC-V/CORE-V 助记符。完整数值语义以 [`docs/xlp_isa.md`](../../docs/xlp_isa.md) 和冻结 manifest 为准。

例如：

```asm
xpulpnn.sdotsp.n a0, a1, a2
```

读取 a0 的原值作为累加输入，再加 a1/a2 的 8 对 signed INT4 乘积，写回 a0。实际字为 `0xECC5857B`，小端字节为 `[0x7b,0x85,0xc5,0xec]`，与相同寄存器的 L0 `.insn r 0x7b,0,118,a0,a1,a2` 一致。

ALU、dot、sdot、qnt 的汇编格式都是 `rd, rs1, rs2`，abs 为 `rd, rs1`。sdot 的累加输入是隐含的旧 rd，不应再写第四个汇编操作数。qnt 的第三个寄存器仍然保存阈值表地址，运行时对齐和可访问性要求沿用 L0，不由汇编器代替硬件检查。

## 在哪里修改了 LLVM

[`patches/0001-riscv-xfypnn-l1.patch`](patches/0001-riscv-xfypnn-l1.patch) 是可应用到上述上游提交的完整补丁：

| 文件 | 作用 |
|---|---|
| `llvm/lib/Target/RISCV/RISCVFeatures.td` | 注册 Xfypnn 1.0、启用条件与诊断 |
| `llvm/lib/Target/RISCV/RISCVInstrInfo.td` | include 本项目的指令定义 |
| `llvm/lib/Target/RISCV/RISCVInstrInfoXfypnn.td` | 定义 74 个编码、操作数和 RV32 限制 |
| `llvm/lib/Target/RISCV/Disassembler/RISCVDisassembler.cpp` | 在扩展开启时查询项目独立解码表 |
| `llvm/test/MC/RISCV/xfypnn-valid.s` | 全部形式的编码、扩展关闭和 RV64 测试 |
| `llvm/test/MC/RISCV/xfypnn-invalid.s` | 非法寄存器、操作数个数与类型诊断 |

`sdot` 定义包含 `"$rd = $rd_wb"` tied constraint，内部同时保留目的定义和旧值输入。`qnt` 标记 `mayLoad=1`、`hasSideEffects=1`，其余普通寄存器运算不标记内存副作用。新指令进入独立 `Xfypnn` decoder namespace，以免无条件接管其他 vendor 的 custom opcode。

`generate.py` 从冻结的 72 项 manifest 生成指令定义与 MC 测试，再补两项已存在的 INT8 对照。生成物保存在 [`llvm-overlay`](llvm-overlay)；改编码前必须先共同更新 ABI，不能仅修改生成文件绕过 L0 契约。

## 本机构建

所有项目命令在仓库根目录的 PowerShell 执行。本次大型源码/构建目录默认是 `D:/project_in_process/llvm-l1`；需要其他位置时对相关命令传同一个 `--work`。

本机使用已有 CMake 4.0.1、Ninja 1.11.1 和 MinGW GCC/G++ 9.5.0。可选复用同版本、未增加本项目指令的 `llvm-tblgen` 来生成表；实际 `llvm-mc`、`llvm-objdump`、`llvm-readobj`、`FileCheck` 和 `not` 都从修改后的源码构建。

```powershell
python compiler/l1/build.py --jobs 4 --tablegen 'D:/AMD/AMDDesignTools/2026.2/tps/win64/clangd-21.1.8/bin/llvm-tblgen.exe'
```

`build.py` 依次校验/获取固定归档、提取所需 LLVM 源码和依赖、应用本地修改、生成补丁，再用 CMake/Ninja 构建。未提供 `--tablegen` 时由 LLVM 构建所需 TableGen。其他电脑可以通过 `--cmake`、`--ninja`、`--cc`、`--cxx` 传入工具路径。构建限制为 RISCV 目标；Windows 可执行文件静态链接 MinGW runtime，避免运行时依赖工具目录的 DLL。

源码与本地改动有身份记录；遇到无法识别的外部编辑会拒绝覆盖。`prepare.py` 支持本项目生成内容的受控更新，不通过 reset/clean 丢弃未知改动。构建状态及精确命令、工具 hash 在工作目录的 `build.json`，日志为 `configure.txt` 和 `build.txt`。

也可在固定提交的独立 llvm-project checkout 中手动应用补丁。Windows 上需按 LLVM 的建议关闭该 checkout 的自动换行转换；例如 `git -c core.autocrlf=false apply /path/to/0001-riscv-xfypnn-l1.patch`。本项目已在未修改的上游文件上实际应用补丁，并核对生成文件与构建源码的字节 hash 完全相同。

## 编码与反汇编验收

新工具位于工作目录的 `build/bin`；本机可直接这样使用：

```powershell
$llvmBin = 'D:/project_in_process/llvm-l1/build/bin'
'xpulpnn.sdotsp.n a0, a1, a2' | & "$llvmBin/llvm-mc.exe" -triple=riscv32 -mattr=+xfypnn -show-encoding
& "$llvmBin/llvm-objdump.exe" -d --mattr=+xfypnn compiler_test/l1/02_smoke/l1.elf
```

输出应包含 `encoding: [0x7b,0x85,0xc5,0xec]`，而非未知指令或不认识 feature 的警告。

```powershell
$env:RISCV_GCC_PREFIX = 'C:/Users/CEG/AppData/Local/xPacks/riscv-none-elf-gcc/xpack-riscv-none-elf-gcc-15.2.0-1/bin/riscv-none-elf-'
python -m unittest discover -s compiler/l1 -p test_l1.py -v
python compiler/l1/run_tests.py --out artifacts/l1/mc
```

每次运行使用新 `--out`，保留真实输出和失败日志。测试检查：

1. 74 种形式、3,922 组寄存器组合的 `show-encoding`、ELF `.text`、寄存器顺序；每个寄存器字段都覆盖 x0–x31。
2. 用真正的 RISC-V GCC 汇编同一组 L0 `.insn`，比较原始 `.text` 字节。
3. 目标文件反汇编、重新汇编后的逐字节 round-trip。
4. 内部 MC 指令的操作数形状，尤其 sdot 的读写绑定。
5. 显式关闭扩展时的拒绝诊断，RV64 下的拒绝和未知解码。
6. bit25、保留 funct3、abs 的 rs2 非零、保留 funct6 的未知解码。
7. 非法操作数、架构属性和 `.option push/pop` 的扩展开关作用域。
8. 对真实冻结的 L0 ELF 反汇编，核对每个 custom 指令地址、机器字、助记符及寄存器。
9. 使用真实 LLVM lit/FileCheck/not 运行随补丁提供的 MC 测试。

测试不会把“工具能运行”当作“扩展可用”，也不会把未识别 feature 的警告当作扩展关闭测试通过。可通过 `--stock-mc` 指定原版 LLVM，额外证明原版不接受本项目助记符。

## 使用助记符的裸机程序

[`examples/sdot.c`](examples/sdot.c) 调用 [`examples/sdot.s`](examples/sdot.s) 中的汇编函数。汇编函数真正使用 `xpulpnn.sdotsp.n`；没有把名字预处理回 `.insn`。

```powershell
python compiler/l1/build_smoke.py --out artifacts/l1/smoke
python l0/run_system_l0.py --image-dir artifacts/l1/smoke --out artifacts/l1/smoke-sim --vivado-bin 'D:/AMD/AMDDesignTools/2026.2/Vivado/bin'
```

脚本分别构建 L1 助记符对象和等价 L0 `.insn` 对象，链接到相同 C 程序及原有启动/内存布局，并要求整份 IMEM/DMEM 完全相同。之后运行完整 FPGA wrapper 的 XSim，预期签名为 `65` 和 `0x50415353`。这是实际 C → LLVM 汇编对象 → 裸机链接 → RTL 执行的测试。

示例显式使用 `.option norelax`，在一致的 relaxation/对齐条件下比较两种汇编器，避免把 GNU 的额外 alignment relocation 与新指令编码混为一谈。

L1 解决指令表达和工具链识别；机器字相同意味着硬件执行语义相同，因此不把助记符支持本身宣称为性能加速。FPGA 实板状态另行记录，不以本机 MC 或 XSim PASS 替代实板结果。

## 文件与后续开发

- `llvm.lock.json`：上游版本、不可变提交、归档 hash、扩展名与版本。
- `fetch_source.py`、`prepare.py`：源码获取、来源检查与补丁生成。
- `generate.py`、`llvm-overlay/`：指令和 MC 测试定义。
- `build.py`：构建实际 LLVM 工具。
- `run_tests.py`、`test_l1.py`、`tests/`：实际工具验收、辅助代码回归与 lit 配置。
- `build_smoke.py`、`examples/`：使用新助记符的裸机端到端测试。

L0 的源码和已发布证据保持不变。L1 确认后再以其分支为基础开展 L2，把这些指令描述接入 C builtin / LLVM intrinsic 和指令选择。

已发布结果在 [`compiler_test/l1/README.md`](../../compiler_test/l1/README.md)。可用 `python compiler/l1/audit.py` 在没有 LLVM/Vivado 的环境中重新核对其原始对象、反汇编、ROM 和签名；这只复算已有证据，不重新执行编译器或 FPGA。CI 运行辅助代码测试和离线审计；实际 LLVM 构建、MC/lit 与 XSim 的本机结果单独保留。

上游机制参照固定版本的 [LLVM Getting Started](https://github.com/llvm/llvm-project/blob/llvmorg-21.1.8/llvm/docs/GettingStarted.rst)、[RISC-V feature 定义](https://github.com/llvm/llvm-project/blob/llvmorg-21.1.8/llvm/lib/Target/RISCV/RISCVFeatures.td) 和 [CORE-V 指令的 tied operand 定义](https://github.com/llvm/llvm-project/blob/llvmorg-21.1.8/llvm/lib/Target/RISCV/RISCVInstrInfoXCV.td)。项目的机器码以本仓库 ABI 为准。
