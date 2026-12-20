# 真实周期证据与图表

本包已经完成 105 场景、540 次主机语义运行，以及 30 个 RTL 测试及各自复位重跑。所有正常运行逐轮逐元素匹配独立参考结果，负面注入均被检出。每个测量窗口的逐周期条数与 mcycle 相等，minstret 事件合计与指令计数相等。默认 RTL 时钟为 100 MHz；板上执行和功耗为 **NOT_RUN**。

先打开 [离线交互查看器](viewer.html)：默认展示 INT2 8×8、K=65、reuse=4 的首轮，可切换 7 个典型场景、INT8/scalar baseline 和四个展开阶段，也可查看局部 64–1024 周期的操作顺序。所有图都保持真实顺序，以粗竖线分隔 A1、B、G1、check。

- [指定场景总览 PNG](figures/case101-overview.png) / [SVG](figures/case101-overview.svg)
- [四阶段展开 PNG](figures/case101-expanded.png) / [SVG](figures/case101-expanded.svg)
- [全部公平对比 CSV](comparisons.csv)
- [每次运行计数 CSV](records.csv) / [每轮每阶段统计 CSV](phases.csv)
- [详细方法与复现步骤](../fpga_trace/README.md)
- [结果解读](分析与结果_zh.md)

INT2 指定场景新口径（含强校验和每轮结果记录）：

| 范围 | INT8 baseline | NN | 加速比 |
|---|---:|---:|---:|
| 首轮 A1 → B → G1 → check | 15,964 cycles / 159.64 μs | 14,379 cycles / 143.79 μs | 1.110× |
| 完整 reuse=4 | 49,094 cycles / 490.94 μs | 40,450 cycles / 404.50 μs | 1.214× |

首轮细分：A1 **2,637 → 4,362**，B **4,897 → 5,665**，G1 **6,572 → 2,494**，check **1,858 → 1,858** cycles。点积内核缩短，但 INT2 准备工作较多，限制总体收益。

颜色代表数据准备逻辑、内存 IO、点积三个主要类型，可以按顺序反复出现。深浅代表主体、内部支持与未发射等待。流水线重叠活动保留在 raw CSV；颜色采用明示的独占归属规则，不表示硬件单元独立耗时。指令条数比例与周期分配比例分开保存。

所有原始与派生逐周期数据均为 CSV，无损 gzip 以控制仓库体积。指定场景的 `first_round_cycles.csv` 已提供普通 CSV。需要其他原始普通 CSV，可执行：

```powershell
python fpga_trace/export_csv.py --out artifacts/fpga_trace/csv-expanded
python fpga_trace/audit.py
```

证据本身通过 `files.json` 注册全部文件哈希，`release.json` 固定采集/分析来源。图表完全来自本包 CSV，未使用之前示意图的虚构分段。

