# L0 KV260 test image

This directory contains the tested L0 board image for `l0_sdot`.

| File | Purpose |
| --- | --- |
| `board.bit` | FPGA configuration, including the L0 program in initialized PL memory |
| `board.ltx` | Vivado VIO probe definitions used to start the test and read results |

Build ID: `00dea285`. Target PL clock: 50 MHz. The final implementation had WNS `+1.613 ns`, WHS `+0.010 ns`, and zero DRC errors. The expected captured words are `65` and `0x50415353` (`PASS`). This image has passed XSim and implementation checks; a physical board run has not yet been recorded.

SHA-256:

```text
board.bit  9994cbf89bef31755532d1417447307593ca878e72cda7e5844dabaa0874b5d9
board.ltx  159b53d3f73e9b66b5bf2fafc33db646e4224a665680f48461493c512c04b1f3
```

`git pull` on the KV260 only downloads these files. The current board design uses JTAG and Vivado Hardware Manager to program `board.bit`; `l0/run_board_l0.tcl` uses VIO to release reset, start the RISC-V core, and read the signature. Run those commands on the computer connected to the KV260 JTAG port, with `BUILD_DIR` set to this directory and build ID `00dea285`. The capture JSON is written on that computer. The current PL design has no Linux AXI control/readback interface, so the board's Linux cannot start this test or read its result through a repository pull alone.

For future builds, generate and verify the image using the commands in `l0/README.md`, then copy the final `board.bit` and `board.ltx` into this directory and update the build ID and hashes here before committing.
