# 编译器工程

- [L1 汇编器与反汇编器](l1/README.md)：固定版本 LLVM、项目指令定义、构建脚本和与 L0 的编码对照。
- L0 基线提交：`1e091f049a839c4e560528f5f795863c0d6aba50`，交付记录在 [`compiler_test/l0/02_full`](../compiler_test/l0/02_full/README.md)。
- 当前开发分支：`codex/l1-assembler-support`，从 L0 基线承接。阶段分支与推送约定见根目录 [`AGENTS.md`](../AGENTS.md)。

大型上游源码和构建缓存放在项目外的工作目录，不把整个 llvm-project 或工具安装包加入本仓库。L2 的 Clang builtin/LLVM intrinsic 与 L3 自动映射在后续阶段进行。
