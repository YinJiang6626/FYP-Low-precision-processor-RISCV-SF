# L0 pre-board validation

完整 L0 实现与操作请看 [`full/README.md`](full/README.md)，覆盖全部 72 种
INT4/INT2 helper、INT8 对照、独立 C 参考、packing、固定向量及周期 baseline。
下文保留此前单个 `sdotsp.n` 样例的复现方式。

This directory keeps the student's L0 compiler/bootstrap work separate from the
source-hashed historical board evidence.

The minimal program calls the public `xpulpnn_sdotsp_n()` C helper. Packed Q4
lanes `[1,2,3,4,-1,-2,-3,-4]` encode as `0xCDEF4321`; their signed self-dot is
60, so an initial accumulator of 5 must produce the signature `[65, "PASS"]`.

```powershell
$repo = 'D:\project_in_process\final year project\FYP-Low-precision-processor-RISCV'
$python = 'C:\Users\CEG\AppData\Local\Programs\Python\Python312\python.exe'
$env:RISCV_GCC_PREFIX = 'C:\Users\CEG\AppData\Local\xPacks\riscv-none-elf-gcc\xpack-riscv-none-elf-gcc-15.2.0-1\bin\riscv-none-elf-'
Set-Location $repo

& $python l0/build_l0.py
& $python l0/run_system_l0.py --vivado-bin 'D:\AMD\AMDDesignTools\2026.2\Vivado\bin'
```

Expected outputs are under `artifacts/l0/sdot` and `artifacts/l0/system-sim`.
Use a fresh `--out` directory for each new simulation. The second command must report `"status": "PASS"` before generating a board
bitstream or connecting the KV260.

Build a self-identifying KV260 bitstream (the output directory must not exist):

```powershell
& $python l0/build_board_l0.py --vivado 'D:\AMD\AMDDesignTools\2026.2\Vivado\bin\vivado.bat' --out 'D:\project_in_process\board_builds\l0-sdot'
```

The board build initially uses the PS-generated 20.625 ns clock. For the nominal
50 MHz board clock, rerun implementation under a 20.000 ns constraint and record
the final hashes before programming:

```powershell
$out = 'D:\project_in_process\board_builds\l0-sdot'
& 'D:\AMD\AMDDesignTools\2026.2\Vivado\bin\vivado.bat' -mode batch -notrace -source l0/reimplement_50mhz.tcl -tclargs $out
& $python l0/record_l0_50mhz.py $out
```

After programming it, `l0/run_board_l0.tcl` starts the CPU and verifies the two
result words (`65` and `0x50415353`). It also rejects stale or mismatched
bitstreams.

The verified L0 image for the current 50 MHz build is published at
`compiler/l0/01_test/` in Git (the current workspace also has a pending move to
`compiler_test/l0/01_test/`). After future builds, copy the final `board.bit` and
`board.ltx` there, update its README hashes/build ID, and commit the files.
