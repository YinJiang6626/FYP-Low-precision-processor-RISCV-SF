# Read-only post-route reports for the finalized full L0 image.
set out [file normalize [lindex $argv 0]]
set_param general.maxThreads 4
open_checkpoint $out/routed_50mhz.dcp
report_utilization -file $out/utilization_50mhz.rpt
report_bus_skew -file $out/bus_skew_50mhz.rpt
close_design
exit
