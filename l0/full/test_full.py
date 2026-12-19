"""Regression tests for the L0 evidence boundary and independent known answers."""
from pathlib import Path
import tempfile
import unittest
import tkinter
from generate import generate,fixtures,fold
from check import compare

class FullL0(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.spec=generate(Path(self.temp.name))

    def valid_words(self):
        words=self.spec['signature'].copy()
        for bench in self.spec['benchmarks']:
            words[bench['offset']+6:bench['offset']+10]=[10,1000,100,2000]
        return words

    def test_fixture_identity_and_scope(self):
        forms,vectors=fixtures()
        self.assertEqual(len(forms),74)
        self.assertEqual(len({v['id'] for v in vectors}),len(vectors))
        self.assertEqual(len(self.spec['signature']),479)
        self.assertLessEqual(len(self.spec['signature']),512)
        # A familiar manual check independent of the generated random vectors.
        from packed import dot
        self.assertEqual(dot(4,3,0xcdef4321,0xcdef4321,5),65)
        self.assertEqual(dot(8,3,0xfc03fe01,0xfeff0302),1)

    def test_reproducible_vectors(self):
        before=(Path(self.temp.name)/'vectors.csv').read_bytes()
        generate(Path(self.temp.name))
        self.assertEqual(before,(Path(self.temp.name)/'vectors.csv').read_bytes())

    def test_quant_equality_and_channel_order(self):
        from quant import quantize_pair
        self.assertEqual(quantize_pair(2,-5,15,[-10,0,10],[-10,0,10]),7)
        self.assertEqual(quantize_pair(4,-8,8,list(range(-7,8)),list(range(-7,8))),0x78)
        self.assertEqual(quantize_pair(2,0,0,[0,0,0],[0,0,0]),5)

    def test_cycle_masks_do_not_hide_wrong_answers(self):
        words=self.valid_words();trials,summary=compare(words,self.spec)
        self.assertEqual(len(trials),9)
        self.assertEqual(summary[0]['packed_speedup_median'],10)
        for index in [7,11,self.spec['benchmarks'][0]['offset']+3,len(words)-1]:
            altered=words.copy();altered[index]^=1
            with self.assertRaises(ValueError):compare(altered,self.spec)

    def test_invalid_count_and_non_uint32(self):
        for words in [self.valid_words()[:-1],self.valid_words()+[0]]:
            with self.assertRaises(ValueError):compare(words,self.spec)
        words=self.valid_words();words[0]=-1
        with self.assertRaises(ValueError):compare(words,self.spec)

    def test_zero_or_overhead_only_timings_are_rejected(self):
        for value in [0,10]:
            words=self.valid_words();words[self.spec['benchmarks'][0]['offset']+8]=value
            with self.assertRaises(ValueError):compare(words,self.spec)

    def capture_harness(self,words):
        """Mock VIO only to test Tcl control/validation, never physical evidence."""
        out=Path(self.temp.name);interp=tkinter.Tcl();expected=self.spec['signature']
        (out/'full-expected.tcl').write_text('set expected_words {'+' '.join(map(str,expected))+'}\n'+
            'set expected_masks {'+' '.join(map(str,self.spec['mask']))+'}\n')
        h=0
        for value in words[:356]:h=fold(h,value)
        interp.setvar('argv',(str(out),'1234abcd',str(out/'capture.json')))
        interp.setvar('mock_words',tuple(words));interp.setvar('fold',str(h))
        interp.eval('''
set started 0; set read_addr 0; set heartbeat 0
proc after {args} {}
proc exit {args} {}
foreach name {open_hw_manager connect_hw_server current_hw_target open_hw_target
  current_hw_device refresh_hw_device refresh_hw_vio close_hw_target
  disconnect_hw_server close_hw_manager} {proc $name {args} {}}
proc get_hw_targets {args} {return cable}
proc get_hw_devices {args} {return xck26_0}
proc get_hw_vios {args} {return vio}
proc get_hw_probes {args} {
  set filter [lindex $args end]
  regexp {PROBE_PORT == ([0-9]+)} $filter -> port
  return [expr {[string match *vio_input* $filter] ? "i$port":"o$port"}]
}
proc get_property {property probe} {
  global started read_addr heartbeat mock_words fold
  switch $property {
    REGISTER.USR_ACCESS {return 0x1234abcd}
    PROBE_PORT_BITS {return 0}
    PROBE_PORT_BIT_COUNT {return 32}
    INPUT_VALUE {
      switch $probe {
        i0 {set v [expr {$started ? 19:16}]}
        i1 {set v $fold}
        i2 {set v 999}
        i3 {set v 0x1234abcd}
        i4 {set v [lindex $mock_words $read_addr]}
        i5 {set v [expr {$started ? [llength $mock_words]:0}]}
        i6 {set v [incr heartbeat]}
      }
      return [format %08x $v]
    }
  }
}
proc set_property {property value probe} {
  global read_addr started
  if {$property eq "OUTPUT_VALUE"} {
    scan $value %x number
    if {$probe eq "o2"} {set read_addr $number}
    if {$probe eq "o1" && $number == 1} {set started 1}
  }
}
proc commit_hw_vio {args} {}
''')
        return interp,out/'capture.json'

    def test_tcl_capture_checks_every_word_and_records_real_fields(self):
        words=self.valid_words();interp,path=self.capture_harness(words)
        interp.eval((Path(__file__).parent/'capture.tcl').read_text())
        import json
        capture=json.loads(path.read_text())
        self.assertEqual(capture['words'],words)
        self.assertEqual(capture['count'],479)
        self.assertEqual(capture['status'],19)

    def test_tcl_capture_rejects_bad_computation(self):
        words=self.valid_words();words[11]^=1
        interp,path=self.capture_harness(words)
        with self.assertRaises(tkinter.TclError):
            interp.eval((Path(__file__).parent/'capture.tcl').read_text())
        self.assertFalse(path.exists())

if __name__=='__main__':unittest.main()
