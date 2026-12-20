"""Helpers and frozen tracing infrastructure for the INT2 optimization stage."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
for p in (ROOT,ROOT/'fpga_eval',ROOT/'fpga_trace'):
    if str(p) not in sys.path:sys.path.append(str(p))
from common import (save,read,sha,sources,verify_sources,write,fresh,invoke,
                    LLVM,GCC,VIVADO,elf_module,CONFIGS)
BASE='78b13db2dbdcf13abbc179799f87bbf5e504ef8d'
