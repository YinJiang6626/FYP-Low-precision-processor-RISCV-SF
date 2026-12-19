# FPGA 测试平台验收与结果解读

本阶段从已接受的 L2 分支建立独立工程，比较 frozen baseline、关闭 NN 的 overlay 控制组、启用 NN 的设计。三者运行相同 ELF、IMEM 和 DMEM，历史 L0/L1/L2 证据保持不变。

## 已经实际完成的验证

- 主机功能检查：277 个用例、两种能力模式，140 次分页运行、7,104 条记录全部通过独立 Python gold。这里没有性能测量。
- RTL：101 次分页运行通过，共 2128 条记录，覆盖 173/277 个用例。74 种原生指令形式均有依赖链和四路独立流测试。每次运行还验证一次完整软复位重放。
- 九个已实现 HPM 选择器均有重放记录，四种访存授予间隔配置均已检查；4096 字捕获 RAM 的全量回读、溢出、复位及非顺序输入检查通过。
- baseline 和 NN 完成 50 MHz 全板布局布线，setup/hold 及 DRC error 检查通过。资源范围包括相同的 PS、VIO、存储器和监控电路。
- 相同测试平台下，NN 的 LUT primitive 数量相对 baseline 增加 11.95%，FF primitive 增加 3.72%；BRAM 和 DSP 数量相同。这里不是只统计处理器核的面积。

## 如何解读性能数据

下表仅汇总本次已经完成、通过校验、memory_profile=0、event=0 的 RTL 配对，不能外推为所有模型或全部用例的结果。比值 = baseline 周期 / NN 周期，大于 1 才表示 NN 更快。多数用例只有一个计时样本，尚不足以评估硬件运行波动。

| 比较口径 | 配对数 | 最小比值 | 中位比值 | 最大比值 |
|---|---:|---:|---:|---:|
| 预打包：NN / 软件 packed | 21 | 1.061x | 1.665x | 9.920x |
| 含准备：NN / 软件 packed | 21 | 1.028x | 1.111x | 1.537x |
| 含准备：NN / 未打包 scalar C | 21 | 0.162x | 0.189x | 0.762x |
| 同一 scalar C：NN 核 / baseline 核 | 25 | 1.000x | 1.000x | 1.000x |

当前数据说明：原生 packed 路径的收益需要与打包、转置、im2col 和调度开销一起分析。与未打包 scalar C 比较时，当前含准备路径可能更慢，报告和图中保留这些结果。不能只选择预打包加速比写入论文。

INT8 dot 硬件在原 baseline 中已经存在。legacy 路径是通用转换/重打包实现，即使 INT8 也可能产生额外软件开销，不是手工优化的 INT8 基准。INT8 kernel 的路径比值不能直接解释为新增硬件加速。

micro 测量窗口包含 32 条原生指令及调用/返回等固定开销，不等于单条指令的精确延迟。总线计数采用稍大的 MMIO 门控窗口，不应直接从 CSR 周期中相减。

## 尚未执行或需要后续设备接入

- 本测试平台没有检测到可用 JTAG 目标，因此新的实板烧录及性能采集为 NOT_RUN。仓库原有的历史实板记录属于早先固定 benchmark，不替代本次矩阵。
- 功耗、能量、温度实测为 NOT_RUN；Vivado vectorless power 仅作估计。详细设备、接线、同步和测试步骤见 [功耗指南](../fpga_eval/POWER_GUIDE_zh.md)。
- GPIO 功耗触发和秒级批量固件尚未实现，需要按具体仪器接入；现有 CSV/遥测/能量分析接口会拒绝不匹配或采样不足的短窗口。
- control 组布局布线、更高/更低频率完整实现以及 Fmax 扫描尚未执行。一个通过的 50 MHz 频点不证明 Fmax。
- 全矩阵计划和断点续跑入口已经提供；本次 RTL 为有界验收子集，不宣称所有 277 用例都已上板或全矩阵测完。

## 使用结果文件

- [report/report.json](report/report.json)：覆盖范围、原始样本、统计、HPM 和全部缺失配对。
- [report/records.csv](report/records.csv)：每条记录的 cycles、instructions、CPI、访存计数、吞吐率等。
- [report/comparisons.csv](report/comparisons.csv)：逐用例配对，包含慢于 baseline 的数据。
- [implementation.json](implementation.json)：布局布线资源/时序及公共 ELF 的段和函数符号尺寸。
- `runs/`：原始十六进制回读、请求身份、仿真日志及重新解码的结果。
- `boards/`：50 MHz 的完整时序、资源、DRC、时钟及估计功耗报告。bit/DCP 留在本机原构建目录，哈希已记录。

在仓库根目录运行 `python fpga_eval/audit.py`，即可不依赖 Vivado 复核所有公开证据和汇总。复核不会重新执行仿真或实板测试。
