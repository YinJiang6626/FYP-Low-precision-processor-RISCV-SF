"""Isolated INT32 -> INT8 stage; reuse accepted passive tracing infrastructure."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
for p in (ROOT,ROOT/'fpga_eval',ROOT/'fpga_trace'):
    if str(p) not in sys.path:sys.path.append(str(p))
from common import (save,read,sha,sources,verify_sources,write,fresh,invoke,
                    LLVM,GCC,VIVADO,elf_module,CONFIGS)
BASE='6ddb88bd1a75664df1ebdac3db233858f4836a9d'
