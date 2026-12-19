# 完整 L0：从 C 接口到整核执行与实板验收

本目录补齐会议路线图的 L0.1–L0.5，并按现有硬件 ABI 扩展覆盖范围。旧的 `l0_sdot.c` 单样例原发布于 `compiler/l0/01_test/`，当前工作区另有移至 `compiler_test/l0/01_test/` 的目录调整；完整测试使用独立目录 `compiler_test/l0/02_full/`。当前实测状态以该目录的验收报告为准。

## 范围与分工

选题是 **A RISC-V Processor with Low-Precision Operations**。选题说明中的 Student 1 负责低精度运算单元；Student 2 负责 ISA/软件接入及 kernel、benchmark。根据两段项目对话，你当前承担编译器与软件适配，同学已完成 CV32E40P 硬件、RTL 集成与此前板级验证。本次工作沿用这些电路。

实际目标是 `DATE2020-local-v1`：72 种 INT4/INT2 指令形式，外加既有 XPULP INT8 signed dot/sdot 对照。`lp.dot8/lp.dot4`、CUSTOM-0 和五级核是早期示意，不是本工程的实际接口。完整 L0 不需要先修改 LLVM/GCC 后端；FP4/FP8、完整 RVV、模型精度、功耗及 L1–L3 仍是其他阶段的工作。

## L0.1：独立参考、打包与尾部处理

`reference.h/.c` 是独立标量 C 实现，包含 signed lane 提取、pack/unpack、全部 ALU/dot/sdot 语义及双通道阈值量化。参考代码使用标准整数运算，不调用硬件 wrapper。累加使用 `uint32_t`，从而明确实现模 2^32，避免 C 有符号溢出。

元素 0 存在最低位。INT8 `[1,-2,3,-4]` 打包为 `0xFC03FE01`；INT4 `[1,2,3,4,-1,-2,-3,-4]` 打包为 `0xCDEF4321`。打包接口支持长度 0 和部分末字，未使用位清零；越界值、无效位宽或非空长度的空指针返回 -1，并在检查完成前不写输出。调用者须提供足够的、不重叠的输入输出缓冲区。

packing 测试逐 lane 穷举 INT8/INT4/INT2 全部可表示值，检查 round-trip、前后哨兵、手算例和错误输入，共 1,226 项。长向量测试还会用非零数据污染尾字的无效位。

## L0.2：固定向量与两份独立答案

`generate.py` 使用种子 `20261219`，调用既有独立 Python 数学模型，输出 `vectors.csv`、`vectors.h` 和 `expected.json`。C 参考实现重新计算这些答案；RV32 测试再执行实际指令，逐向量比较硬件、C 参考与 Python golden。3,070 条向量覆盖：

- 72 种新增形式与 2 种既有 INT8 signed 点积形式；
- 零、最大值、最小负数、混合 lane、广播低 lane、固定随机输入；
- dot 与 sdot 的初值差异、`0x7fffffff/0x80000000/0xffffffff` 累加回绕；
- `avg` 先截断再右移、`abs(min)` 回绕、移位量掩码；
- 量化阈值相等、重复阈值、两个通道不同表、signed16 极值、连续 qnt。

CSV 中的 `id` 为 `助记符/编号`。失败时，signature 中每组 `first` 是该组内从 1 开始的失败序号，减 1 即 CSV 编号。原始测试数据和输出不会混入历史硬件证据。

## L0.3：wrapper 与机器码

`intrinsics.h` 复用 `verification/sw/common/xpulpnn.h` 中的 72 个 C wrapper，并补上既有 INT8 点积。`generate.py` 生成 `dispatch.c`；`build.py` 将其编译进真实 ELF，再从可执行代码反汇编中检查全部 74 种编码。另对 O0/O2/O3 编译的 wrapper 对象逐一检查。

sdot 的 `rd` 同时保存累加输入与输出，因此用 `+r`；普通 dot 用 `=r`。qnt 会读取阈值内存，使用已有的 `volatile` 和 `memory` clobber。C helper 本身仍通过 `.insn` 发射指令，助记符支持属于 L1。

## L0.4：本机、整核与实板

所有命令在本仓库根目录的 PowerShell 执行。示例路径对应本机安装，可修改命令参数适配其他电脑。

```powershell
$env:RISCV_GCC_PREFIX = 'C:/Users/CEG/AppData/Local/xPacks/riscv-none-elf-gcc/xpack-riscv-none-elf-gcc-15.2.0-1/bin/riscv-none-elf-'
$vb = 'D:/AMD/AMDDesignTools/2026.2/Vivado/bin'
$hostcc = 'D:/AMD/AMDDesignTools/2026.2/Vivado/tps/mingw/10.0.0/win64.o/nt/bin/gcc.exe'
python l0/full/build.py --host-cc $hostcc
python -m unittest discover -s l0/full -p test_full.py -v

# --out 必须是新目录，以保留每次运行证据。
python l0/run_system_l0.py --image-dir artifacts/l0/full --out artifacts/l0/full-sim --vivado-bin $vb --max-cycles 50000000
python l0/full/check.py --simulation artifacts/l0/full-sim --out compiler_test/l0/02_full/simulation.json
```

`build.py` 生成真正的 RV32IMC_Zicsr/ILP32 ELF、反汇编及 IMEM/DMEM 初始化文件。本机可执行程序只检查标量 C 与 packing，不执行自定义指令。XSim 则在完整的 `fyp_nn_system` 和 CV32E40P 电路上运行 ELF 对应的内存镜像，逐字比对 signature。

仿真通过后才构建板级镜像：

完整测试使用专用的 `l0/build_board_full.tcl`，其中约束文件按 Tcl list 传递，支持含空格路径。历史 `scripts/build_board.tcl` 保持原始内容，以便继续核验旧板级记录中的源码哈希。Windows 上建议把大型 Vivado 工程放到较短路径；本次最终工程为 `D:/project_in_process/board_builds/l0-full-final-20261219`，最终交付文件单独复制回项目目录。

```powershell
python l0/build_board_l0.py --image-dir artifacts/l0/full --simulation artifacts/l0/full-sim --out artifacts/l0/full-board --vivado "$vb/vivado.bat"
& "$vb/vivado.bat" -mode batch -notrace -source l0/reimplement_50mhz.tcl -tclargs "$PWD/artifacts/l0/full-board"
python l0/record_l0_50mhz.py artifacts/l0/full-board
```

生成物分别解决不同问题：ELF 保存程序与地址；两份 hex 用于初始化 PL 内存；bitstream 把处理器电路与该程序做进 FPGA；LTX 描述 VIO 探针。裸机程序从 IMEM `0x200` 启动，signature 在 DMEM `0x10000000`；`crt0.S` 通过内部 MMIO `0x20000000` 发布结果地址、长度和完成状态。FPGA 将结果扫描进 capture RAM，电脑经 JTAG/VIO 读取。

完整 signature 是 479 个 32 位字，适合现有 512 字 capture RAM。每条指令形式保存 `[检查数,失败数,首个失败序号,硬件结果fold,golden结果fold]`；软件在板内对每个向量逐项比较。摘要 fold 只是便于读回的校验，不替代逐向量比较。其后是 packing、长向量摘要和 9 组周期记录。

给 KV260 供电并启动 Linux，连接 J4 数据线；Linux 为这版设计提供 PS 状态与 PL 时钟。若本机 3121 端口没有 `hw_server`，后台启动一次：

```powershell
Start-Process "$vb/hw_server.bat" -WindowStyle Hidden
python l0/full/run_board.py --out compiler_test/l0/02_full/trial1 --vivado-bin $vb
# 第二轮会重新编程，恢复程序及数据初值。
python l0/full/run_board.py --out compiler_test/l0/02_full/trial2 --vivado-bin $vb
```

脚本先检查软件/RTL/镜像哈希、最终 50 MHz 时序和 DRC，然后读取 PS 状态。只有既有时钟脚本识别的 PLL 状态才允许设置 PL0。之后重新下载 bitstream，核对 USR_ACCESS 和 VIO build ID，启动、读回 479 字、核对完成/通过标志和结果。`capture.json` 是 Windows 上从硬件实际读取后生成的文件；`result.json` 是复核结果。每轮需使用新输出目录。

`git pull` 只下载文件，不配置 FPGA，也不启动测试。这版设计没有 Linux AXI 上传/读回接口。可把真实的 capture JSON 用 SCP 传到 Linux 保存；它不会由板上 Linux 自动产生。

## L0.5：最小 baseline 与周期测量

`kernels.c` 提供三条可比较路径：普通标量乘加、已打包输入的硬件点积、在计算循环中打包后执行点积。三者使用同一批原始整数数据，输出完全一致。INT8/INT4/INT2 各测试 15 种长度 `0,1,3,4,5,7,8,9,15,16,17,63,65,257,4099`，每种长度使用 3 个累加初值，共 135 个用例。

性能测试每个位宽使用长度 1025，先热身，再记录 3 轮。`lp_cycles()` 在 RV32 上用高/低/高 CSR 读取避免回绕撕裂，编译器屏障与独立 noinline 函数保留测量边界。构建关闭 LTO 和自动向量化，并检查标量函数中没有 packed 指令。

每轮原始字段为 `[位宽,长度,轮次,标量结果,预打包结果,含打包结果,空窗口周期,标量周期,预打包周期,含打包周期]`。检查器只对周期字段使用 mask，并要求周期窗口大于空窗口；计算结果、失败数和 PASS 标记必须逐位一致。报告同时保存原始周期、扣空窗口周期和三轮中位数。

预打包路径不包含外部 packing 成本；“含打包”路径从同样的 int8 数组出发，在循环中执行 packing。这里不包含量化浮点输入、系统输出或完整模型。即使含打包路径更慢，也按实际记录，不把单指令/预打包收益当作端到端收益。XSim 周期不是 Windows 耗时；板级 elapsed 也不是 kernel 周期。50 MHz 下可按 `周期 / 50` 换算微秒，但只能在实际 PS 时钟读回确认后标为板上名义时间。

## 文件与交付物

| 文件 | 作用 |
|---|---|
| `reference.h/.c` | 独立 C 语义、packing 与 scalar baseline |
| `intrinsics.h`, `kernels.c` | 实际指令入口、尾部处理与测量计数器 |
| `suite.c` | 本机/裸机测试程序与 signature 协议 |
| `generate.py`, `build.py` | 固定向量、真实编译、编码审计与来源哈希 |
| `check.py`, `test_full.py` | 真实输出核对及损坏/错误证据拒绝测试 |
| `run_board.py`, `capture.tcl` | 最终镜像预检、JTAG 启动与实板读回 |
| `artifacts/l0/full*` | 大型可重建产物、完整日志；默认不进 Git |
| `compiler_test/l0/02_full/` | 紧凑结果、验收说明与最终交付镜像 |

验收时分开检查软件、本机 C、RTL、50 MHz 实现、实板结果。没有新的 `trial*/capture.json` 和通过复核的 `result.json` 时，完整实板验收仍是待完成状态；旧单样例结果不能作为本测试的实板证据。
