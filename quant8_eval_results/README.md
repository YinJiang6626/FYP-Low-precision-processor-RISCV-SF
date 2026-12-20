# INT32 → INT8 量化：真实逐周期结果

本结果包使用新的输入/数值规则，不能与旧 INT2 图直接做周期相除。旧 INT2 A/B 是合法低位数的存储打包；这里是包含缩放、舍入和饱和的数值量化。详细 C 写法、编译器调用方式和公平性说明见 [方法](../quant8_eval/README.md)。

## 主案例 #0：8×8，K=65，reuse=4

统一规则：`clamp(round(x/256), −128, 127)`，中点向远离零方向舍入，zero point=0。A 每轮从 INT32 重新量化、打包；B 第一轮量化并生成转置 packed B；G 使用 INT8 点积、INT32 累加；check 逐元素比较并导出每一轮完整结果。输入生成在计时外；A/B 的量化、数据 IO、地址/控制/调用/等待都在计时内。

100 MHz RTL，以下每一行的软件都在 baseline 和 NN 上运行。两种 CPU 对应周期完全相同：

|软件路径|A1|B|G1|check|首轮总计|完整四轮|
|---|---:|---:|---:|---:|---:|---:|
|通用 64-bit 量化 / 常规调用|51,143|51,119|6,571|1,920|110,753|289,587|
|定比例 32-bit 量化 / 常规调用|16,379|16,356|6,571|1,920|41,226|115,768|
|定比例 32-bit 量化 / 内联|12,073|12,113|6,571|1,920|32,677|94,301|
|补充：普通 C，字节数组 + scalar GEMM|12,473|11,834|42,944|1,920|69,171|241,114|

单位为周期；除以 100 得 μs。通用函数运行时支持 multiplier/shift/边界参数，本例全部固定为相同参数，仍支付通用 signed 64-bit 实现与调用成本。定比例特化与内联版严格保持同一量化数值结果，优化也同样应用于 baseline。因此完整 289,587 → 94,301 周期是软件路径改善，不是新 NN 硬件获得 3.071× 加速。

**本 INT8 路径的 NN 硬件加速比为 1.000×。** G 使用 baseline 已有的 PULP INT8 点积。新增低位扩展服务 INT4/INT2；这里没有新增 INT32→INT8 量化电路/指令，也没有自动从普通 GEMM C 识别整个低精度循环。相对普通 scalar C 的收益包含继承的 INT8 点积和数据布局，不能归功于新增 NN 指令。

内联版首轮的 A1+B 占 24,186 / 32,677 = 74.0%，所以量化和准备仍是主要成本；G 约 20.1%，check 约 5.9%。图中保留 check 边界；若只关心工作负载本身，可独立读取 A/B/G 的合计，不应把 check 混进计算性能解释。

![主案例总览](figures/case0-overview.png)

[四阶段展开 PNG](figures/case0-expanded.png) · [总览 SVG](figures/case0-overview.svg) · [展开 SVG](figures/case0-expanded.svg)

## A1：第一块数据如何被准备

`[-32769, −384, 384, 40000]` → 缩放/舍入 → `[-128, −2, 2, 156]` → 饱和 → `[-128, −2, 2, 127]` → `0x7F02FE80`。源是四个 INT32，16 bytes；目标是四个 INT8，4 bytes、一个 32-bit word。不是四个 INT2。

|实现，baseline 与 NN 相同|含入口前缀|第一条源 lw 发射→首个 packed 输出写入被接受|
|---|---:|---:|
|通用 64-bit / 调用|479 cyc|388 cyc / 3.88 μs|
|定比例 32-bit / 调用|207 cyc|119 cyc / 1.19 μs|
|定比例 32-bit / 内联|171 cyc|89 cyc / 0.89 μs|

![A1 首四值真实周期](figures/a1-first4.png)

顶图含公共入口，竖线标第一条源读取指令的发射。底图统一剔除入口，从完整 GEMM 轨迹截取，并不额外运行一个 K=4 微基准。操作间仍保留栈访问、分支和等待；区间止于写事务被接受，不含整行收尾、函数返回或整套 check。不要用局部周期乘块数推算整段 A1。

[首块区间与边界 CSV](figures/a1-first4-summary.csv) · [实际 PC、机器码、指令序列 CSV](figures/a1-first4-machine-code.csv) · [内联版逐周期首块 CSV](figures/a1-first4-nn-b3.csv)

packed 数值来自独立 oracle 和 C 单测；原始总线轨迹采集地址、握手与控制，没有采集写数据字段。CSV 中使用 `expected_packed_hex` 明确区分预期数值与实测时间。

## 全部数据与复核

- [records.csv](records.csv)：每次运行总周期、指令、总线和等待计数；[phases.csv](phases.csv)：每轮各阶段时间及三类归属。
- [comparisons.csv](comparisons.csv)：相同软件在 baseline / NN 的配对结果；[summaries.json](summaries.json)：完整结构化统计。
- `runs/<run>/raw_cycles.csv.gz`：无损原始逐周期轨迹，epoch 0/1 分别为首次与重置重放。
- `analysis/<run>/cycles.csv.gz`、`intervals.csv.gz`、`instructions.csv`、`instruction_types.csv`、`operations.csv`：逐周期、连续区间、PC/指令类型与占比统计。
- 例如 [内联版阶段 CSV](analysis/nn-c0-b3-m0-f0/phases.csv)、[指令类型占比 CSV](analysis/nn-c0-b3-m0-f0/instruction_types.csv)、[首轮未压缩 CSV](analysis/nn-c0-b3-m0-f0/first_round_cycles.csv)。解压工具见 [export_csv.py](../quant8_eval/export_csv.py)。
- 预先固定主案例后，以 seed=20261219 随机选择 #7 和 #5；附图 [#7 总览](figures/case7-overview.png)、[#7 展开](figures/case7-expanded.png)、[#5 总览](figures/case5-overview.png)、[#5 展开](figures/case5-expanded.png)。没有按加速比挑案例。

全部 8 个案例、4 个软件路径、两种 CPU 配置通过主机 oracle 对比，连同三类故障共 88 次。RTL 测 3 个选定案例的全部 24 组合、两次 memory=768 配对、三类故障，共 29 次，每次另有一次 reset 重放，共 58 次执行。每个输出、每轮逐元素核对；每次周期/指令计数与原始轨迹对齐。独立 C 单测覆盖舍入、饱和、10,000 个全 INT32 域随机值以及 A/B 打包的尾部、转置和写入守卫。

三大颜色为数据准备逻辑、内存 IO、点积运算，可以按真实顺序反复出现；内部支持/等待用浅色。采用 `issue-slot-carry-v1` 独占显示约定，流水线实际可能重叠，因此颜色面积不是独立功能单元的实测忙碌时间。总览中四阶段用粗竖线分隔；展开图阶段之间分别缩放，同一阶段的六条共用刻度。

物理 FPGA 执行、功耗及新固件的布局布线均为 **NOT_RUN**。本包不包含神经网络模型精度评价，也不是完整 TFLite 逐 bit 兼容性认证。[release.json](release.json) 记录状态，[files.json](files.json) 封存所有文件 SHA-256；`python quant8_eval/audit.py` 可独立重算。
