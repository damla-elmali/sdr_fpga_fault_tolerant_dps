# =============================================================================
# ooc_synth.tcl -- TMR'siz / TMR'li / enjeksiyonlu tasarımları ayrı ayrı sentezler,
#                  yerleştirir, yönlendirir ve kaynak + zamanlama raporlarını yazar.
#
# Kullanım (depo kökünden, Vivado Tcl kabuğu veya komut satırı):
#     vivado -mode batch -source hdl/vivado/ooc_synth.tcl
# Süre: ~10-20 dk.  Çıktı: hdl/vivado/out/ooc/<tasarım>/{util.rpt, util_hier.rpt, timing.rpt}
# Sonra:  python python/07b_vivado_rapor_oku.py   (raporları CSV'ye çevirir, Yosys tahminiyle karşılaştırır)
#
# "Out-of-context" (OOC): modül tek başına, G/Ç tamponları olmadan sentezlenir.
# Böylece sadece FIR/TMR mantığının maliyeti ölçülür (PS, DMA, AXI hariç).
# Saat: 100 MHz (10 ns). WNS > 0 ise zamanlama sağlanmıştır; Fmax ≈ 1 / (10 ns - WNS).
# =============================================================================
set part  xc7z020clg400-1
set root  [file normalize [file join [file dirname [info script]] .. ..]]
set srcs  [list fir_pkg majority_voter sched_ram fir_core fir_tmr fir_tmr_axi]
set outd  [file join $root hdl vivado out ooc]
file mkdir $outd

proc run_variant {name top clkport} {
    global part root srcs outd
    set o [file join $outd $name]
    file mkdir $o
    create_project -in_memory -part $part
    foreach f $srcs { read_vhdl [file join $root hdl src $f.vhd] }
    read_vhdl [file join $root hdl vivado ooc_wrappers.vhd]
    set xdc [file join $o clk.xdc]
    set fh [open $xdc w]
    puts $fh "create_clock -period 10.000 -name clk \[get_ports $clkport\]"
    close $fh
    read_xdc -mode out_of_context $xdc
    synth_design -top $top -part $part -mode out_of_context -flatten_hierarchy rebuilt
    report_utilization -hierarchical -file [file join $o util_hier_synth.rpt]
    opt_design
    place_design
    route_design
    report_utilization -file [file join $o util.rpt]
    report_utilization -hierarchical -file [file join $o util_hier.rpt]
    report_timing_summary -max_paths 5 -file [file join $o timing.rpt]
    close_project
    puts "== $name bitti -> $o"
}

run_variant tmrsiz      w_fir_single  clk
run_variant tmr         w_fir_tmr     clk
run_variant tmr_enj     w_fir_tmr_inj clk
run_variant ust_modul   fir_tmr_axi   aclk
puts "== OOC sentezleri tamamlandı. Sonraki adım: python python/07b_vivado_rapor_oku.py"
