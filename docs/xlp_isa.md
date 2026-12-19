# L0 软硬件接口契约（以现有工程为准）

ABI: `DATE2020-local-v1`。目标配置为 RV32IMC + Zicsr、ILP32、COREV_PULP=1、COREV_XPULPNN=1、COREV_CLUSTER=0、FPU=0、ZFINX=0。此文记录已有实现，不修改硬件协议。

## 编码与数值规则

32 位 R 型：`funct6[31:26] | 0[25] | rs2 | rs1 | funct3 | rd | 0x7b`。`funct3=0/1/4/5` 分别对应 `.n/.c/.sc.n/.sc.c`。`.n` 每字 8 个 INT4 lane，`.c` 每字 16 个 INT2 lane，最低有效位是元素 0。广播只复制 rs2 的最低 lane。

所有 packed ALU 结果逐 lane 截断；avg 先按 lane 截断再算术右移 1，avgu 先截断再逻辑右移。abs 的最小负数按 lane 回绕。移位量只使用 lane 的低 log2(width) 位。dotup 是 U×U，dotusp 是 U(rs1)×S(rs2)，dotsp 是 S×S；sdot 加旧 rd，最终模 2^32。普通 dot 初值为 0。源/目的别名及 x0 遵循原 core 规则。

qnt 的 rs1 是低/高各一个 signed16；rs2 指向 64 字节对齐的双通道阈值表，第二个通道在 +64 字节处。每通道 2^Q-1 个非降序阈值，每个占一个符号扩展到 int32 的字。rank 为 threshold <= activation 的数量；结果为 rank-2^(Q-1) 的 Q 位补码，两个通道紧密存于最低 2Q 位。表需可访问且 rs2 <= 0xffffff80。

非法编码、扩展关闭、qnt 无效基址的精确异常和接口时序详见既有 `docs/superpowers/specs/2026-10-20-xpulpnn-cv32e40p-design.md`。本次 C 正常路径测试不能代替这些 RTL 异常/总线压力测试。

## 已冻结的新指令形式

| 形式 | funct7 | funct3 | 固定位 value | mask |
|---|---:|---:|---|---|
| `add.n` | 60 | 0 | `0x7800007b` | `0xfe00707f` |
| `add.sc.n` | 60 | 4 | `0x7800407b` | `0xfe00707f` |
| `add.c` | 60 | 1 | `0x7800107b` | `0xfe00707f` |
| `add.sc.c` | 60 | 5 | `0x7800507b` | `0xfe00707f` |
| `sub.n` | 62 | 0 | `0x7c00007b` | `0xfe00707f` |
| `sub.sc.n` | 62 | 4 | `0x7c00407b` | `0xfe00707f` |
| `sub.c` | 62 | 1 | `0x7c00107b` | `0xfe00707f` |
| `sub.sc.c` | 62 | 5 | `0x7c00507b` | `0xfe00707f` |
| `avg.n` | 66 | 0 | `0x8400007b` | `0xfe00707f` |
| `avg.sc.n` | 66 | 4 | `0x8400407b` | `0xfe00707f` |
| `avg.c` | 66 | 1 | `0x8400107b` | `0xfe00707f` |
| `avg.sc.c` | 66 | 5 | `0x8400507b` | `0xfe00707f` |
| `avgu.n` | 70 | 0 | `0x8c00007b` | `0xfe00707f` |
| `avgu.sc.n` | 70 | 4 | `0x8c00407b` | `0xfe00707f` |
| `avgu.c` | 70 | 1 | `0x8c00107b` | `0xfe00707f` |
| `avgu.sc.c` | 70 | 5 | `0x8c00507b` | `0xfe00707f` |
| `min.n` | 74 | 0 | `0x9400007b` | `0xfe00707f` |
| `min.sc.n` | 74 | 4 | `0x9400407b` | `0xfe00707f` |
| `min.c` | 74 | 1 | `0x9400107b` | `0xfe00707f` |
| `min.sc.c` | 74 | 5 | `0x9400507b` | `0xfe00707f` |
| `minu.n` | 78 | 0 | `0x9c00007b` | `0xfe00707f` |
| `minu.sc.n` | 78 | 4 | `0x9c00407b` | `0xfe00707f` |
| `minu.c` | 78 | 1 | `0x9c00107b` | `0xfe00707f` |
| `minu.sc.c` | 78 | 5 | `0x9c00507b` | `0xfe00707f` |
| `max.n` | 82 | 0 | `0xa400007b` | `0xfe00707f` |
| `max.sc.n` | 82 | 4 | `0xa400407b` | `0xfe00707f` |
| `max.c` | 82 | 1 | `0xa400107b` | `0xfe00707f` |
| `max.sc.c` | 82 | 5 | `0xa400507b` | `0xfe00707f` |
| `maxu.n` | 86 | 0 | `0xac00007b` | `0xfe00707f` |
| `maxu.sc.n` | 86 | 4 | `0xac00407b` | `0xfe00707f` |
| `maxu.c` | 86 | 1 | `0xac00107b` | `0xfe00707f` |
| `maxu.sc.c` | 86 | 5 | `0xac00507b` | `0xfe00707f` |
| `srl.n` | 88 | 0 | `0xb000007b` | `0xfe00707f` |
| `srl.sc.n` | 88 | 4 | `0xb000407b` | `0xfe00707f` |
| `srl.c` | 88 | 1 | `0xb000107b` | `0xfe00707f` |
| `srl.sc.c` | 88 | 5 | `0xb000507b` | `0xfe00707f` |
| `sra.n` | 90 | 0 | `0xb400007b` | `0xfe00707f` |
| `sra.sc.n` | 90 | 4 | `0xb400407b` | `0xfe00707f` |
| `sra.c` | 90 | 1 | `0xb400107b` | `0xfe00707f` |
| `sra.sc.c` | 90 | 5 | `0xb400507b` | `0xfe00707f` |
| `sll.n` | 94 | 0 | `0xbc00007b` | `0xfe00707f` |
| `sll.sc.n` | 94 | 4 | `0xbc00407b` | `0xfe00707f` |
| `sll.c` | 94 | 1 | `0xbc00107b` | `0xfe00707f` |
| `sll.sc.c` | 94 | 5 | `0xbc00507b` | `0xfe00707f` |
| `abs.n` | 98 | 0 | `0xc400007b` | `0xfff0707f` |
| `abs.c` | 98 | 1 | `0xc400107b` | `0xfff0707f` |
| `dotup.n` | 102 | 0 | `0xcc00007b` | `0xfe00707f` |
| `dotup.sc.n` | 102 | 4 | `0xcc00407b` | `0xfe00707f` |
| `dotup.c` | 102 | 1 | `0xcc00107b` | `0xfe00707f` |
| `dotup.sc.c` | 102 | 5 | `0xcc00507b` | `0xfe00707f` |
| `dotusp.n` | 106 | 0 | `0xd400007b` | `0xfe00707f` |
| `dotusp.sc.n` | 106 | 4 | `0xd400407b` | `0xfe00707f` |
| `dotusp.c` | 106 | 1 | `0xd400107b` | `0xfe00707f` |
| `dotusp.sc.c` | 106 | 5 | `0xd400507b` | `0xfe00707f` |
| `dotsp.n` | 110 | 0 | `0xdc00007b` | `0xfe00707f` |
| `dotsp.sc.n` | 110 | 4 | `0xdc00407b` | `0xfe00707f` |
| `dotsp.c` | 110 | 1 | `0xdc00107b` | `0xfe00707f` |
| `dotsp.sc.c` | 110 | 5 | `0xdc00507b` | `0xfe00707f` |
| `sdotup.n` | 114 | 0 | `0xe400007b` | `0xfe00707f` |
| `sdotup.sc.n` | 114 | 4 | `0xe400407b` | `0xfe00707f` |
| `sdotup.c` | 114 | 1 | `0xe400107b` | `0xfe00707f` |
| `sdotup.sc.c` | 114 | 5 | `0xe400507b` | `0xfe00707f` |
| `sdotusp.n` | 116 | 0 | `0xe800007b` | `0xfe00707f` |
| `sdotusp.sc.n` | 116 | 4 | `0xe800407b` | `0xfe00707f` |
| `sdotusp.c` | 116 | 1 | `0xe800107b` | `0xfe00707f` |
| `sdotusp.sc.c` | 116 | 5 | `0xe800507b` | `0xfe00707f` |
| `sdotsp.n` | 118 | 0 | `0xec00007b` | `0xfe00707f` |
| `sdotsp.sc.n` | 118 | 4 | `0xec00407b` | `0xfe00707f` |
| `sdotsp.c` | 118 | 1 | `0xec00107b` | `0xfe00707f` |
| `sdotsp.sc.c` | 118 | 5 | `0xec00507b` | `0xfe00707f` |
| `qnt.n` | 122 | 0 | `0xf400007b` | `0xfe00707f` |
| `qnt.c` | 122 | 1 | `0xf400107b` | `0xfe00707f` |

## INT8 对照与平台

既有 XPULP `cv.dotsp.b`/`cv.sdotsp.b`：opcode=0x7b、funct3=1、funct7=72/84，value=0x9000107b/0xa800107b，mask=0xfe00707f。每字 4 个 signed INT8；后者读取旧 rd 累加。INT8 不属于新增 72 种形式。

IMEM 为 0..0xffff，复位启动入口 0x200；DMEM 为 0x10000000..0x1000ffff；内部结果 MMIO 基址为 0x20000000。沿用 verification/sw/common 下的 crt0.S、vectors.S、link.ld。无操作系统、动态分配和 UART 依赖。结果经内部扫描流、capture RAM、JTAG/VIO 回到 Windows。

ALU/dot 沿用 EX/写回路径；qnt 是多周期排空、阈值读请求与最终 done 写回。C 接口只依赖最终架构结果，不假设 qnt 固定延迟。周期计数器由启动代码清除 mcountinhibit 后读取 cycle/cycleh。完整测试使用479个签名字，板级RAM容量512字。

对应实现和可复现命令见 `l0/full/README.md`。
