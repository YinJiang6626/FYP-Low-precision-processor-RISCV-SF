# Preparation optimization acceptance packet

[中文原因分析与结果](分析与结果_zh.md)

{'cases': 105, 'observed_cases': 35, 'runs': 47, 'records': 1648, 'unsupported': 182, 'passing_pairs': 423, 'missing_pairs': 3357}

One common ELF/ROM; historical paths and stronger eligible baselines are retained. No new physical/power measurements.

- [Instructions and fairness rules](../fpga_opt/README.md)
- [Per-case result table](report/README.md)
- [Raw records](report/records.csv)
- [Paired comparisons, including missing/slower cases](report/comparisons.csv)
- [Implementation receipts](implementation.json)

Recompute from repository root: `python fpga_opt/audit_opt.py`. This is offline validation, not a simulator/hardware rerun.
ELF/ROM and raw captures are included. Large bit/DCP/XSim binaries stay at the original paths recorded in release.json.
SHA identities detect changes; they do not certify physical measurements. Figures are optional derived exports, sealed with the packet.
