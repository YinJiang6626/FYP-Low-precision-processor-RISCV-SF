"""Exercise the actual Vivado constraint commands with a space in the path."""
from pathlib import Path
import tempfile
import unittest
try:
    import tkinter
except ImportError:
    tkinter=None

ROOT=Path(__file__).resolve().parents[2]
@unittest.skipIf(tkinter is None,'Tcl runtime unavailable')
class L0Paths(unittest.TestCase):
    def check_commands(self,commands):
        with tempfile.TemporaryDirectory(prefix='L0 constraint path ') as directory:
            interp=tkinter.Tcl()
            interp.setvar('board_out',directory.replace('\\','/'))
            interp.setvar('out',directory.replace('\\','/'))
            interp.eval('''
set board_build_id 1234abcd
set name clk_pl_0
set pins clock_source
set calls 0
proc current_design {} {return design}
proc validate_path {paths} {
  global calls
  if {[llength $paths] != 1 || ![file exists [lindex $paths 0]]} {error "path was split: $paths"}
  incr calls
  return $paths
}
proc add_files {args} {validate_path [lindex $args end]}
proc get_files {paths} {validate_path $paths}
proc set_property {args} {}
''')
            interp.eval(commands)
            self.assertGreaterEqual(int(interp.getvar('calls')),2)

    def test_board_identity_xdc_with_spaces(self):
        source=(ROOT/'l0/build_board_full.tcl').read_text()
        self.check_commands(source[source.index('set fd [open $board_out/identity.xdc'):source.index('launch_runs impl_1')])

    def test_50mhz_xdc_with_spaces(self):
        source=(ROOT/'l0/reimplement_50mhz.tcl').read_text()
        self.check_commands(source[source.index('set fd [open $out/clock_50mhz.xdc'):source.index('close_design')])
