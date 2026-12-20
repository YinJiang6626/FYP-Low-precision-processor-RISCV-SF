# INT2 打包与编译器调用优化

本阶段从 `78b13db2dbdcf13abbc179799f87bbf5e504ef8d` 新建 `codex/int2-packing-call-optimization`。之前发布的 L0/L1/L2、`fpga_eval`、`fpga_opt`、`fpga_trace` 及各自证据保持字节不变。新实现位于 `int2_opt`，新结果位于 `int2_opt_results`。

研究对象是既有专用指令 CPU 的软件使用方式：取消重复范围检查、改进 INT2 打包算法、减少调用/寄存器保存恢复开销，并评估既有 pack 电路的利用。不是新建一种硬件压缩指令，也不是仅切换 CPU 的硬件净收益实验。

## 硬件问题的准确答案

新增的 72 个 NN 指令形式包含 INT2/INT4 lane 运算、点积和量化，没有独立 INT8→INT2 位收拢指令。基础 CV32E40P 在 `COREV_PULP=1` 下已有 `cv.pack`、`cv.pack.h`、`cv.packlo/hi`、shuffle 等指令，以及 ALU 中的 `ALU_PCKLO/HI`、`pack_result` 电路。其拼接粒度是字节/半字。

本阶段确实增加了使用既有 `cv.pack` 的版本，但只用它合并两个 16-bit 片段：

```text
result = ((rs1 & 0xffff) << 16) | (rs2 & 0xffff)
```

四个原始字节低两位的收拢仍是软件执行，不能将此版本称为“一条指令完成 INT8→INT2”。量化 `qnt` 的输入、阈值读取和输出语义不同，也没有被冒充为普通位压缩。

编码来自已存在的 decoder：CUSTOM_3 `0x7b`，funct7 `0x78`，funct3 `0`；掩码 `0xfe00707f`，固定值 `0xf000007b`。与全部 NN 编码无重叠。使用 `.insn` 内联包装发出，未修改既有 assembler、LLVM 或核 RTL。原始 objdump 和仅补充该助记符的可读反汇编同时保留，审计逐字与 ELF 对照。

## 优化阶梯

| backend | 名称 | 含义 |
|---:|---|---|
| 0 | scalar reference | 原有普通标量路径，仅作上下文参照 |
| 1 | INT8 reference | 原有 INT8 准备/点积路径，仅作上下文参照 |
| 2 | historical checked NN | 原有带检查 NN 算法，在新共同 ELF 中重测 |
| 3 | unchecked original pack | 原有打包算法去掉逐元素范围检查，保留形状/容量处理 |
| 4 | software pack / calls | 新的软件打包算法，采用普通分离编译的函数接口 |
| 5 | software pack / inline | 与 4 相同算术和准备算法，将内部函数显式内联并允许常量特化 |
| 6 | cv.pack assisted / inline | 与 5 相同优化设置，最后拼接使用既有 `cv.pack` |

**“不包含编译器优化”的版本 4，准确含义是没有本阶段额外的调用/内联特化；仍使用正常 `-O2`。** 版本 5 通过头文件可见函数体和 `always_inline` 让编译器消除内部调用、传播固定的位宽/组大小。两者没有换算法、没有用整程序 `-O0` 制造差距，也没有新增普通 C GEMM 的自动识别 pass。定制 Clang 的版本、目标 ISA 和 O2 设置相同。

所有后端装入同一 ELF，由显式 backend 选择；当前不是同一普通乘加循环分别经原版与定制编译器自动改写的比较。

## 输入契约与检查

版本 3–6 的调用者负责保证逻辑位宽与输入一致。主性能场景由共同生成器保证每个原始 INT8 存储的值属于对应低位宽范围，因此不在打包内核中重复检查。也不人为给 INT8 参照增加范围检查。

打包使用无符号掩码保留低位，若调用者传入超范围值，结果按低位截断后解释。测试额外验证了这一位模式语义，代码不返回范围错误。没有任意精度量化、饱和或隐式修正。32-bit 累加按模 2³²；这与 C 有符号溢出未定义行为分开。

正确性验证继续保留：每轮逐元素对照独立 Python gold、带 case/round/index 的诊断 checksum、完整输出向量及外部逐字检查。`check` 阶段仍在总览中，并同时报告可从阶段表读取的 A+B+G 成本。用户要求移除的是重复输入范围检查，不是删除结果正确性证据。

## 软件打包改变了什么

A：四个字节的低两位先用 `0x03030303` 掩码保留，再通过无符号乘 `0x01041040` 和右移 24 位收拢成一个字节；四组字节组合为 16 个 INT2 元素的 32-bit word。读取继续区分对齐 word load 和安全的 byte fallback，不越界读取尾部。

B：对四个相邻列，以四行×四列为小块读取；对四行低两位分别左移 0/2/4/6 后合并，每个字节就表示该列四个元素。再合并四块，形成四列各自的 16 元素 packed word。减少逐元素动态移位与四条列累加链的开销。不足四行/十六行、剩余列和 N=1 都有明确处理。

Conv 保留 fused im2col + packing，去掉重复范围检查；没有把 im2col 移到计时之外。INT4/INT8 使用对应的 unchecked 既有准备实现，新的批量算法与 `cv.pack` 路径针对 INT2，不宣称对所有位宽都优化。

## 测试和时序证据

- 105 个既有数学场景，9 种后端/核组合；指定场景增加三类错误注入，共 **972 次主机运行**。
- 打包单元测试独立核对全部四 lane 低位模式、高位忽略、尾部、四种地址对齐、B 列转换、Conv 和输出哨兵；包括超范围原始字节的定义截断语义。
- 固定种子和样例仍为 `[101,82,52,98,60,104,67]`。7 场景×7 主要路径，加上额外访存等待、核隔离和负面测试，共 **64 个 RTL 测试**。每个都复位换 nonce、不重装 RAM 重跑，共 **128 次实际执行**。
- 所有原始逐周期记录与 CSR mcycle/minstret 完全对账；每轮输出独立核对；异常注入要求固件报告失败，外部验证识别预期失败后测试才 PASS。
- 沿用 `issue-slot-carry-v1` 颜色规则及被动 monitor。阶段入口仍为 A/B/G/check 的真实发射 PC，不插入阶段 MMIO 指令。
- 输出 `codegen.csv`：每阶段栈读写指令、jalr、ret、普通 row 函数进入次数和实际 `cv.pack` 次数。不是只根据编译属性声称发生了内联。

所有性能数据是 **100 MHz RTL**；物理板测、功耗和新综合布线均为 `NOT_RUN`。旧 bitstream 的频率或功耗不能当成本阶段实测。

## 对比与图表口径

主要报告优化阶梯，各阶段均保留真实先后顺序。INT8 和 scalar 为上下文参照，性能主结论来自同一新 ELF 内版本 2/3/4/5/6 的逐级对照。B 一次准备，A 每轮准备；首轮和完整 reuse 结果分列。

新 ELF 增加了分派和函数，链接布局也改变。即使算法未改，新包中的参照计数也可能与旧 `fpga_trace_results` 不同。不能拿旧 ELF 的 40,450 周期直接减新 ELF 数值作为唯一消融证据；使用新包的版本 2 作为 NN 起点。

`cv.pack` 版本可能因寄存器分配或调度变差而不快；不强制选它作为部署赢家，不删除退化结果，不按场景建立赢家表。图表和 CSV 保留全部版本。

## 文件与复现

`int2_opt_results/` 内：

- `viewer.html`：可选择任意两个版本或显示全部阶梯；A1/B/G1/check 展开及局部周期窗口。
- `figures/case101-overview.png/svg`、`case101-expanded.png/svg`：指定场景六条路径的总览/展开，其余六个场景也导出。
- `records.csv`、`phases.csv`、`comparisons.csv`：完整计数、阶段和逐级收益。
- `runs/<run>/raw_cycles.csv.gz`：两个 epoch 的原始周期信号；`actual.hex`、`replay.hex` 为全部结果。
- `analysis/<run>/`：逐周期、时序区间、指令种类/PC、操作统计、`codegen.csv`；指定场景还提供普通首轮 CSV。
- `firmware/`、`host/`、`release.json`、`files.json`：构建身份、独立 gold、捕获和全部哈希。

从仓库根运行：

```powershell
python -m unittest discover -s int2_opt/tests -v
python int2_opt/build.py --host --out artifacts/int2_opt/host
python int2_opt/run_host.py --firmware artifacts/int2_opt/host --out artifacts/int2_opt/host-results
python int2_opt/build.py --out D:/i2opt/reproduce-fw
python int2_opt/campaign.py --firmware D:/i2opt/reproduce-fw --out D:/i2opt/reproduce-campaign
python int2_opt/publish.py --firmware D:/i2opt/reproduce-fw --host-build artifacts/int2_opt/host --host-results artifacts/int2_opt/host-results --campaign D:/i2opt/reproduce-campaign --out artifacts/int2_opt/reproduce-packet
D:/feval/plot-env/Scripts/python.exe int2_opt/plot.py --packet artifacts/int2_opt/reproduce-packet
python int2_opt/seal.py --packet artifacts/int2_opt/reproduce-packet
python int2_opt/audit.py --packet artifacts/int2_opt/reproduce-packet
```

Windows RTL 使用短路径。环境变量继承 `VIVADO_BIN`、`FYP_L2_WORK`、`RISCV_GCC_PREFIX`。目录须新建；campaign 仅在源、ROM 和捕获身份通过验证时续跑。普通 CSV 展开：`python int2_opt/export_csv.py --out artifacts/int2_opt/csv-expanded`。

CI 运行主机语义、单元测试及发布证据重算，不运行 Vivado。PNG/SVG 生成另需 NumPy/Matplotlib；查看器离线运行，不请求网络。
