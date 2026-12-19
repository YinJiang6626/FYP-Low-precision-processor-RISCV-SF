# 完整 L0 验收记录

日期：2026-12-19。完整实现与操作命令见 [`l0/full/README.md`](../../../l0/full/README.md)，实际接口见 [`docs/xlp_isa.md`](../../../docs/xlp_isa.md)。本目录与 `01_test` 单个 INT4 样例分开记录。

## 已验证的结果

| 项目 | 范围 | 结果 |
|---|---|---|
| 独立标量 C 参考 | ALU、dot/sdot、双通道量化与 Python golden 对照 | PASS |
| packing | INT8/INT4/INT2 每个 lane 全值穷举、往返、哨兵、拒绝错误输入 | 1,226 项通过 |
| 指令向量 | 72 种新增形式 + 2 种既有 INT8 点积形式 | 3,070 条通过 |
| kernel | 3 种位宽 × 15 种长度 × 3 种累加初值；污染尾字的无效位 | 135 个用例通过 |
| 实际机器码 | RV32 ELF 和 O0/O2/O3 wrapper 对象反汇编 | 74 种编码均匹配 |
| 整核 XSim | 完整 FPGA wrapper、真实 CV32E40P 和 qnt/LSU 路径 | 479 字全部匹配，零误差 |
| 软件回归 | 原工程 32 项 + 完整 L0 的 8 项 + 含空格路径的 2 项 | 全部通过 |
| KV260 完整镜像 | 20.000 ns / 50 MHz 最终实现 | PASS：WNS +1.517 ns、WHS +0.010 ns，0 DRC 错误 |
| JTAG 调试跨时钟约束 | post-route bus-skew 的 4 个约束 | 全部满足 |
| 本次完整测试的实板执行 | J4/JTAG/VIO | NOT RUN：尚未检测到连接的 J4 设备 |

XSim 的整程序计数是 **7,714,478 cycles**，signature fold 为 `0xB7078711`。它包含启动、C 参考检查、全部指令向量、packing、kernel、计时及结果扫描，不能当成单条指令延迟或 kernel 周期。

原单样例还用新版仿真入口重新回归，仍得到 `65`、`PASS` 和 62 cycles；见 `checks/smoke-regression.json`。这条回归没有被计入上述 3,070 条完整测试向量，也没有被当成新的实板执行。

## 已发布的最终镜像

构建 ID：**`8c8414e7`**。最终 bitstream 与 LTX 已复制至本目录，并通过源码、ROM、时序和文件哈希预检。

```text
board.bit  13e55668a0323b797a69a7757a2055c689ab7a57ae9cdf563918fe344a2da9c4
board.ltx  55dd6e4197cbb667702332ae37e443c11969b9004d88c2baff67c46a07c42af1
```

最终完整板级顶层使用 10,700 LUT、5,146 FF、7 DSP、32.5 BRAM tiles，包含 PS wrapper、VIO 和 debug hub，不是独立低精度执行单元的面积。原始报告为 `utilization_50mhz.rpt`、`timing_50mhz.rpt`、`clocks_50mhz.rpt`、`drc_50mhz.rpt`、`bus_skew_50mhz.rpt`。

[`release.json`](release.json) 汇总了各阶段状态和交付文件哈希；`physical_board=NOT_RUN` 明确保留。最后一次 XSDB 查询能够连接本机服务器，但 JTAG 目标列表为空，见 `checks/jtag-targets.txt`。因此当前状态为：**L0 软件、RTL 验证与镜像已交付；完整实板验收待板卡连接。**

## 最小性能 baseline

下面是 XSim 中同一程序、同一数据、同一核、长度 1025、热身后 3 轮的原始窗口中位数。计时不含结果读回。

| 位宽 | 标量 cycles | 预打包 cycles | 预打包加速比 | 计算中打包 cycles | 含打包加速比 |
|---|---:|---:|---:|---:|---:|
| INT8（既有指令） | 10,278 | 2,773 | 3.706× | 19,559 | 0.525× |
| INT4（新增指令） | 10,278 | 1,490 | 6.898× | 18,152 | 0.566× |
| INT2（新增指令） | 10,278 | 854 | 12.035× | 17,193 | 0.598× |

三条路径的整数输出完全一致。`simulation.json` 保存每轮原始周期、空窗口开销、扣除开销后的周期和中位数。预打包数据已经按 lane 布局保存；含打包路径从 int8 数组读取并在计算循环中打包。当前朴素打包循环的开销超过算术收益，因此此处不能声称端到端加速。后续可研究数据长期保持 packed 格式和跨 kernel 复用；本次如实保留较慢的结果。

这是同一扩展核上的 scalar 与 packed 指令路径对照。未运行 COREV_XPULPNN=0 的新镜像，不把本次数字称作“未扩展硬件 vs 扩展硬件”的完整 RQ2 实验。也未测功耗、完整模型准确率或板级数据传输性能。

## 当前交付物

- [`simulation.json`](simulation.json)：来源和镜像哈希校验后的 XSim 正确性及周期结果。
- `evidence/`：本次编译、native C、机器码审计、固定 CSV、期望与原始仿真输出的紧凑快照。
- [`board.bit`](board.bit)、[`board.ltx`](board.ltx)、`build.json`：已发布的最终 50 MHz 镜像、探针与来源记录。
- `trial1/`、`trial2/`：连接板子后由 `l0/full/run_board.py` 实际生成；没有这些目录的 capture/result 时，完整实板验收仍未完成。

完整构建日志和工程缓存保存在 `artifacts/l0/full*`，不纳入 Git；可用操作手册重建。已有 `compiler/l0/01_test/` 到 `compiler_test/l0/01_test/` 的用户目录调整保持原状，旧单样例证据不能替代本次测试结果。

本次最终 Vivado 工程使用较短路径 `D:/project_in_process/board_builds/l0-full-final-20261219`。专用 L0 Tcl 支持含空格的约束路径；旧历史脚本与 2026-10-29 证据保持原样。

本目录的紧凑证据也能独立复核，不依赖本机 XSim 缓存：

```powershell
python l0/full/check.py --image compiler_test/l0/02_full/evidence --simulation compiler_test/l0/02_full/evidence --out artifacts/l0/evidence-audit.json
```

该命令校验当前源码、原始机器码/ROM/期望值与来源哈希，再从 `actual.hex` 重算逐字比较和性能统计；它复核既有仿真证据，不重新执行 FPGA。

## 完成实板验收

板卡供电、Linux 启动、J4 连接到 Windows，并启动 `hw_server` 后，从仓库根目录运行：

```powershell
python l0/full/run_board.py --image compiler_test/l0/02_full/evidence --board compiler_test/l0/02_full --out compiler_test/l0/02_full/trial1
python l0/full/run_board.py --image compiler_test/l0/02_full/evidence --board compiler_test/l0/02_full --out compiler_test/l0/02_full/trial2
```

脚本在每轮重新配置 FPGA，恢复初始内存，检查镜像身份和时钟心跳，读回 479 个字并核对全部确定性字段。软件不会用 expected 数据生成实板 capture。仅当真实板卡返回的 capture 通过复核，才能把上表实板状态改为 PASS。
