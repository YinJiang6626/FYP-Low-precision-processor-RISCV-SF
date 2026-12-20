# INT32 → INT8：数值量化与完整准备开销

这次新增真正的整数重量化测试，保留旧 INT2 工程及证据不变。旧案例的原始数组是 `int8_t`，但数值已经位于 INT2 的 −2～1 范围；把它们放进 2-bit lane 是无损存储打包，不能称作任意 INT8 数值到 INT2 的量化，也不能据此推导模型精度。

INT8 推理通常使用 INT8 输入/权重、INT32 累加，再缩放回 INT8；模型量化还可能从浮点模型开始。因此，“通常 INT32→INT8”适用于整数累加结果的重量化，不代表所有模型输入最初都是 INT32。参考 [TensorFlow Lite INT8 规范](https://github.com/tensorflow/tensorflow/blob/master/tensorflow/lite/g3doc/performance/quantization_spec.md) 和 [Jacob et al., CVPR 2018](https://openaccess.thecvf.com/content_cvpr_2018/papers/Jacob_Quantization_and_Training_CVPR_2018_paper.pdf)。INT2 是更激进的精度选择，是否可用需要具体模型精度验证，本工程的合成整数测试不回答模型精度问题。

## 数值与工作负载合同

所有版本：`q = clamp(round_away_ties(x / 256), -128, 127)`，zero point=0、multiplier=1、shift=8。输入 `int32_t`，输出每个值 8 bit，点积输出 INT32（无符号累加明确按模 2^32）。这是明确固定比例的合成 INT8 量化基准，并非完整 TFLite 实现；固定比例优化不能推广为任意 multiplier/shift 的实测收益。

主案例 #0：8×8 GEMM，K=65，reuse=4。输入 A/B 真正包含 INT8 范围以外的 INT32 数、INT32 极值、舍入中点及饱和边界。A 每轮重新量化；B 第一轮量化、转置和打包一次，供四轮复用。这是展示准备成本的运行时量化场景；实际部署的固定权重 B 经常可以事先量化，其开销应另行摊销。

三个可比较的软件路径均编译进同一个 ELF，在 baseline 和 NN 上分别运行：

|编号|C 写法|编译方式|量化/指令能力|
|---|---|---|---|
|1|调用现有 `fyp_nn_requantize(x,1,8,-128,127,&q)`，再打包|跨编译单元常规调用，O2，无 LTO|通用 signed 64-bit 乘积/舍入/裁剪，普通 RV32 指令和 libgcc 辅助|
|2|固定比例等价 32-bit 实现 `q8_call(x)`，再打包|跨编译单元常规调用，O2，无 LTO|同样的数值结果；比例特化属于软件优化|
|3|同一固定比例算法内联进打包循环|`always_inline`，O2，无 LTO|减少函数调用；仍是普通标量量化指令|
|0，补充参照|固定比例量化后写入字节数组，普通 C GEMM|O2|不调用点积 intrinsic；结果与其他版本相同|

1/2/3 都在 A 中把四个 INT32 量化为四个 INT8，再拼成一个 `uint32_t`；B 在相同逻辑中按列访问源 B，直接产生转置 packed B；K 尾部补零。各版本没有重复输入范围验证；饱和裁剪是量化算法的必要部分，不是可随意删除的冗余范围检查。32-bit 特化用 unsigned magnitude 处理 INT32_MIN，避免有符号取负溢出。

G 阶段全部使用既有 `opt_gemm(...,8,1,...)` 及 `fyp_nn_sdotsp_b`，baseline 的 PULP INT8 点积已经支持该指令；它不是本毕设新增的 INT2/INT4 指令。CPU 使用同一份 ELF、同一编译器、相同 RAM/时钟参数，唯一硬件区别是 NN overlay。不能把 1→3 的软件优化归为新硬件收益。没有新增 INT32→INT8 量化指令，已有 `qnt` 也不是这一数值规则。当前 Clang 通过显式 intrinsic 使用点积指令，没有从普通 GEMM C 自动识别并替换整个循环。

## A1 首块

选取 #0 第一行前四个输入：`[-32769, -384, 384, 40000]`。

1. 四次 32-bit 源读取：16 bytes，分别用 `lw` 取值。
2. 缩放、就近舍入且中点远离零：`[-128, -2, 2, 156]`。
3. 饱和到 INT8：`[-128, -2, 2, 127]`。
4. byte 掩码/移位/或：`0x80 | (0xFE<<8) | (0x02<<16) | (0x7F<<24)`。
5. 一次 `sw` 写 `0x7F02FE80`，小端字节顺序 `80 FE 02 7F`。

这次四个 INT8 正好占满一个 32-bit word；与旧 INT2 的十六个值占一个 word 不同。真实优化后的汇编可能调整上述执行顺序，精确 PC、机器码、指令与周期见结果中的 `figures/a1-first4-machine-code.csv`。不将 C 表达式假定为逐条对应的机器指令。

首块图含两个视图：计时开始至首次 packed 输出写事务被接受的前缀；第一条源 `lw` 发射至同一写事务的局部区间。用实际源数据 grant 的 LSU PC 向前定位该 `lw`，源 grant 周期也单独导出。后者剔除入口，便于比较四值工作，但包括相关调用、栈 IO、控制和流水线等待。二者均从完整 GEMM 实测中截取，不是独立 K=4 测试；不包含整行收尾或返回，不能乘以块数估计整个 A1。数值示例/expected_packed_hex 来自独立数学预期与 C 单测，逐周期原始 CSV 记录总线地址/握手，未采集 data_wdata。

## 采集与校验

复用已接受的被动 RTL 监视器，按 A1 → B → G1 → check 和后续轮次记录；不插入计时 phase MMIO。100 MHz、BRAM；另测数据端口 grant gap=3（memory=768）。每次运行均 reset 更换 nonce，不重装 RAM 再执行一次，逐周期数据与 CSR `mcycle/minstret` 对齐；重放结果必须一致。issue-slot-carry-v1 颜色归属保留原顺序，未发射继承前项归属并变浅，不能直接当作单条指令或硬件单元独占时长。

八个案例覆盖 K=0/1/3/4/5/17/64/65、非四倍数 M/N、尾零、稀疏、无饱和和饱和输入。固定主案例加随机种子 20261219 抽取两个案例绘图；选择在测量前完成。每个输出、每一轮均对独立 Python 整数 oracle 比较，导出完整向量，并保留每轮 digest。故障注入分别破坏每轮、只末轮、只首轮输出，必须全部检出。主机模拟全部 8×4×2 组合和主案例三种故障，共 88 次；原生 C 单测额外检查舍入/饱和边界、10,000 个全 INT32 域随机值及 packed A/B 尾部和写入守卫。

重现（仓库根目录；本地 LLVM/Vivado 路径配置复用已接受平台）：

```powershell
python -m unittest discover -s quant8_eval/tests -v
python quant8_eval/build.py --host --out artifacts/quant8_eval/host-firmware
python quant8_eval/run_host.py --firmware artifacts/quant8_eval/host-firmware --out artifacts/quant8_eval/host
python quant8_eval/build.py --out artifacts/quant8_eval/firmware
python quant8_eval/campaign.py --firmware artifacts/quant8_eval/firmware --out D:/q8eval/rtl
python quant8_eval/publish.py --firmware artifacts/quant8_eval/firmware --host-build artifacts/quant8_eval/host-firmware --host-results artifacts/quant8_eval/host --campaign D:/q8eval/rtl --out quant8_eval_results
D:/feval/plot-env/Scripts/python.exe quant8_eval/plot.py --packet quant8_eval_results
python quant8_eval/seal.py
python quant8_eval/audit.py
```

输出目录需不存在，campaign 仅允许校验通过的续跑。`seal.py` 在图与说明完成后封存。CSV 压缩是无损 gzip；可用 `export_csv.py` 解压。新固件上板、功耗与新布局布线均未运行，不以此前硬件验证代替。
