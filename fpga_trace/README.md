# 真实逐周期采集与 A1 → B → G1 → check 对比

本阶段基于已接受的 `fpga_opt`，新增目录实现，不修改之前发布的算法、核 RTL、评估代码或证据。使用一个包含 scalar C、原有 INT8 点积和低精度 NN 的共同 ELF。工作分支为 `codex/fpga-chronological-trace`。

## 校验先行

旧 `ROL32(h,5) XOR value` 对 64 个输出重复四轮会抵消，错误输出也可能得到 0。本阶段不再将其作为正确性依据。

1. Python 用原始 INT8 数组、普通整数乘加独立计算每个输出，按 uint32 模 2³² 保留溢出语义。
2. 参考结果放在只读区；每轮 G 完成后，C 程序逐元素比较所有输出，累加不匹配数。
3. 每轮记录带 case/round/index 的非密码学诊断 checksum，并导出完整结果向量。在下一轮覆盖输出前完成。
4. 外部 Python 与 RTL testbench 再逐字核对每轮向量、不匹配数、checksum 和最终状态。
5. 主机测试覆盖全部 105 个原有数学场景，540 次运行。INT2 指定场景额外覆盖每轮相同错误、仅末轮错误、仅首轮错误。RTL 中也执行这三类错误注入，要求失败标志和错误数量正确，测试本身才算 PASS。

校验与导出属于 `check`，同样包含在两方计时中。注入错误的运行只用于负面验证，不能进入性能比较。

## 公平边界

计时起点：源 INT8 A/B 已存在片上 TCM，bias 已建立。计时终点：最后一轮逐元素校验、checksum 和结果记录结束。包括 A 准备、B 准备、GEMM、输出写入、调用/循环及内部等待。排除伪随机输入生成、配置读取、加载 ELF、主机传输和离线画图；这些边界对所有实现一致。这里不包含 DDR、DMA 或磁盘读取。

- Scalar C 直接读取原始 A/B；GEMM 不需要压缩或转置，A/B 阶段仅有很小的分派/调用成本。Conv 的 im2col 在 A 阶段计时。
- INT8 baseline 使用原有 `fpga_opt` 的 SWAR INT8 准备及四输出 tile 内核，执行 `xpulpnn.sdotsp.b`；没有为了使 NN 更快而改用较弱 baseline。
- NN 使用相同的准备和 tile 算法，在相应位宽执行 `xpulpnn.sdotsp.n/c`，包括 INT4/INT2 范围检查及压缩。
- B 只准备一次，每轮 A 都重新准备。首轮显示 A1 → B → G1 → check；后续为 A2 → G2 → check 等，完整数据保存在 CSV，主图只画首轮。
- 保留原算法的对齐处理、尾部零填充、bias、输出数量、输入值和溢出语义。没有引入融合新算法或额外优化。
- 相同 ELF 在 baseline/NN/control 核运行；指定场景还在三种核上运行同一 INT8 后端，并在 baseline/NN 上运行同一 scalar 后端，验证计数一致。
- 默认 BRAM/TCM、额外 data grant gap=3 两种内存配置分别比较，不能交叉配对。RTL 时钟固定 100 MHz。μs = cycles / 100；不得当成 KV260 板上实测。
- 首轮加速比和完整 reuse 加速比独立计算。新的强校验改变了计时内容，不能沿用之前的 1.25×。

## 被动采集和计数对账

`rtl/tb_trace.sv` 在核实际门控时钟上升沿、NBA 更新前采样，条件直接使用 CSR 模块的 `mhpmcounter_write_increment[0]`，并受本次测量 MMIO gate 限定。不是按较宽的 MMIO gate 猜测 CSR 计时范围。

每一条 raw CSV 对应一次真实 mcycle 增量。必须从 0 连续到 cycles−1；`minstret_inc` 之和必须与读出的 minstret 一致。testbench 按核心 HPM 的一周期延迟同步保存事件 PC。`pc_ex` 在此核不是一般指令 EX PC，因此只以 `lsu_pc_ex` 名称保留其原始值，不拿它冒充每条执行指令的 PC。

采集 IF/ID PC、ID 解压指令、发射事件、延迟事件 PC、minstret 增量、load/store/branch 事件、load-use/JR/fetch 等待、访存握手和地址、ID/EX/WB valid、LSU ready。`instruction_id` 已解压，不能直接和 ELF 中 16 位压缩编码作字值比较；PC/反汇编是指令名依据。

每次运行后：检查完成状态 → 逐字流式比较 → 独立 capture RAM 读回 → 检查重复 start 不触发执行 → 不重新装载 RAM、复位换 nonce 重跑 → 再次核对全部向量和逐周期记录。两个 epoch 的周期数、指令数、各阶段和统计必须一致。

仿真 monitor 不参与 grant、rvalid，不插入阶段 MMIO 指令，不改核。阶段以四个 `noinline` 函数的真实发射入口 PC 切换；调用者进入首个 A 前的共同开销归 A1，阶段间返回/调用开销归前一阶段，最后的测量收尾归末轮 check。函数分隔是测量 harness 的一部分，所有后端共用；这组数不应与旧 ELF 逐数替换。

## 三种颜色的准确含义

流水线可重叠，不能从退休指令占比推导单位耗时，也不能把 load、EX 和 WB 同时占用的一个周期算三遍。

使用明确可复算的 `issue-slot-carry-v1` 独占归属：

- 真实发射 load/store 的周期归内存 IO；G 阶段的点积/乘法归点积；准备和 check 中的位运算、比较、checksum 乘法归准备逻辑。
- 地址/控制/调用指令沿用当前内部操作的颜色，G 中地址/累加支持也保留所属操作；不另设第四类。G 阶段入口以点积为默认归属，其他阶段以准备为默认归属。
- 未发射周期沿用上一个操作的类别，用浅色表示；其真实 HPM/总线等待信号另有原始列。未发射不一定等于 load-use stall。
- 深色为主体，中色为内部支持，浅色为未发射。某个类别可以多次出现。只合并相邻相同块，不排序、不把所有 IO 移到一起。

**颜色是以发射槽为基准的周期归属，不是独立硬件单元忙碌时间，也不是某条指令的隔离延迟或因果瓶颈证明。** 流水线重叠信息保存在原始信号中。指令条数占比和归属周期占比分列，不能混用。主图因像素分辨率会自然混合密集细条，展开窗口保留逐周期顺序。

旧平台总线计数由 MMIO gate 包围，范围比 CSR 计时略宽，可能多计入口/出口取指。例如 trace 内 fetch 和旧式 `fetch` 计数可相差 1；不伪造对齐。原始记录与计数寄存器都保留。

## 样例选择

随机种子 `20261219`；先固定 #101，再对 dot/GEMM/Conv × INT2/INT4 六个分层分别抽取一个非空 K 样例。选中 `[101,82,52,98,60,104,67]`，抽取候选池和选择写在 `plan.json`。在测量前冻结，不删除较慢场景。

30 个 RTL 运行包括 21 个主要样例对比、3 个核配置隔离对照、3 个额外内存等待场景、3 个负面注入。每个运行包含一次复位重放，共 60 次执行。RTL 没有声称覆盖全部 105 个场景；全量 105 场景是主机语义测试范围。

## 结果文件

默认发布到仓库根 `fpga_trace_results/`。

| 文件 | 内容 |
|---|---|
| `viewer.html` | 离线交互查看器；选择场景、INT8/scalar baseline、A1/B/G1/check、局部周期窗口 |
| `figures/case101-overview.png/svg` | 指定场景首轮总览，统一时间比例，阶段粗竖线 |
| `figures/case101-expanded.png/svg` | 四阶段展开，每阶段中两方共用刻度，阶段间分别缩放 |
| `comparisons.csv` | 首轮、完整 reuse 和额外访存等待的公平加速比 |
| `records.csv` | 每次运行的全部八组 64 位计数 |
| `phases.csv` | 每轮每阶段周期、μs、三类分配、指令、等待和访存 |
| `runs/<run>/raw_cycles.csv.gz` | 两个 epoch 的全部原始逐周期信号；无损 gzip |
| `runs/<run>/actual.hex,replay.hex` | 每轮完整结果、逐元素校验状态、checksum、计数器 |
| `analysis/<run>/cycles.csv.gz` | epoch 0 的完整逐周期归属、owner PC/指令、等待和访存事件 |
| `analysis/<run>/intervals.csv.gz` | 相邻相同类别/细节的严格时序区间，[start,end) |
| `analysis/<run>/first_round_cycles.csv` | #101 三种主要实现及对照的首轮普通 CSV，可直接在 Excel 打开 |
| `analysis/<run>/instructions.csv` | 每个 PC 的退休指令计数与占比 |
| `analysis/<run>/instruction_types.csv` | 每类助记符条数/占比、独占归属周期/μs/占比；非单条指令隔离延迟 |
| `analysis/<run>/operations.csv` | round/phase/类别/内部操作的周期分配汇总 |
| `host/` | 540 个主机捕获及其 SHA256 |
| `firmware/` | 共同 ELF、ROM、反汇编、符号、独立 gold 和构建收据 |
| `files.json,release.json` | 全部发布文件哈希、来源、执行范围 |

可以无损展开所有 gzip CSV：

```powershell
python fpga_trace/export_csv.py --out artifacts/fpga_trace/csv-expanded
```

## 重现

从仓库根运行。支持环境变量 `VIVADO_BIN`、`FYP_L2_WORK`、`RISCV_GCC_PREFIX`。RTL 构建需要已接受的 L2 定制 Clang 及 Vivado/XSim；Windows 使用短目录避免工具路径限制。目录必须尚不存在；campaign 可以在身份验证通过时继续已完成项。

```powershell
python -m unittest discover -s fpga_trace/tests -v
python fpga_trace/build.py --host --out artifacts/fpga_trace/host
python fpga_trace/run_host.py --firmware artifacts/fpga_trace/host --out artifacts/fpga_trace/host-results
python fpga_trace/build.py --out D:/ftrace/reproduce-fw
python fpga_trace/campaign.py --firmware D:/ftrace/reproduce-fw --out D:/ftrace/reproduce-campaign
python fpga_trace/publish.py --firmware D:/ftrace/reproduce-fw --host-build artifacts/fpga_trace/host --host-results artifacts/fpga_trace/host-results --campaign D:/ftrace/reproduce-campaign --out artifacts/fpga_trace/reproduce-packet
# 画图环境需安装 NumPy、Matplotlib（结果是普通 PNG/SVG，无需浏览器库）
D:/feval/plot-env/Scripts/python.exe fpga_trace/plot.py --packet artifacts/fpga_trace/reproduce-packet
```

发布完成后生成 `files.json`，每个其他文件都用 SHA256 登记，再执行 `python fpga_trace/audit.py --packet <packet>`。审计和主机语义测试只依赖标准 Python/C 编译器，可在 Linux CI 执行；CI 不运行 Vivado，不声称板上测试。

图表的所有数字来自真实 CSV；已批准的旧预览仅是布局参考，未作为测量输入。没有新 bitstream 或物理功耗数据。
