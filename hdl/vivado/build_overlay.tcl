# =============================================================================
# build_overlay.tcl -- PYNQ-Z1 için blok tasarım (Zynq PS + AXI DMA + fir_tmr_axi)
#                      oluşturur, bitstream üretir ve PYNQ'nun ihtiyaç duyduğu
#                      .bit + .hwh dosyalarını pynq/overlay/ altına kopyalar.
#
# Kullanım (depo kökünden):
#     vivado -mode batch -source hdl/vivado/build_overlay.tcl
# Süre: ~15-30 dk.
# Gereksinim: PYNQ-Z1 board dosyaları Vivado'ya kurulu olmalı
#   (https://github.com/Xilinx/PYNQ  ->  boards/Pynq-Z1  veya Digilent "vivado-boards").
#   Kurulu değilse betik sadece parça numarasıyla devam eder ve PS ayarlarını
#   (DDR, MIO) elle uygulaması gerekir -- bkz. docs/faz2/06_kaynak_ve_vivado.md.
#
# Blok tasarım:
#   PS7 M_AXI_GP0 ──► AXI interconnect ──► axi_dma_0/S_AXI_LITE  (DMA kontrolü)
#                                     └──► fir_tmr_axi_0/s_axi    (bizim yazmaçlarımız)
#   axi_dma_0/M_AXIS_MM2S (32 bit) ──► fir_tmr_axi_0/s_axis
#   fir_tmr_axi_0/m_axis (64 bit)  ──► axi_dma_0/S_AXIS_S2MM
#   axi_dma_0/M_AXI_MM2S, M_AXI_S2MM ──► PS7 S_AXI_HP0 (DDR erişimi)
#   Saat: FCLK_CLK0 = 100 MHz
# =============================================================================
set root  [file normalize [file join [file dirname [info script]] .. ..]]
set pdir  [file join $root hdl vivado out overlay_proj]
set part  xc7z020clg400-1
set bd    fir_tmr_bd

create_project fir_tmr_overlay $pdir -part $part -force
set boards [get_board_parts -quiet *pynq-z1*]
if {[llength $boards] > 0} {
    set_property board_part [lindex $boards end] [current_project]
    set has_board 1
    puts "== Board: [lindex $boards end]"
} else {
    set has_board 0
    puts "!! PYNQ-Z1 board dosyası bulunamadı. PS ayarları elle yapılmalı (bkz. doküman)."
}

foreach f {fir_pkg majority_voter sched_ram fir_core fir_tmr fir_tmr_axi} {
    add_files -norecurse [file join $root hdl src $f.vhd]
}
set_property file_type VHDL [get_files *.vhd]
update_compile_order -fileset sources_1

create_bd_design $bd

# ---- Zynq PS
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7 processing_system7_0]
if {$has_board} {
    apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
        -config {make_external "FIXED_IO, DDR" apply_board_preset "1" Master "Disable" Slave "Disable"} $ps
} else {
    apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
        -config {make_external "FIXED_IO, DDR" apply_board_preset "0" Master "Disable" Slave "Disable"} $ps
}
set_property -dict [list CONFIG.PCW_USE_S_AXI_HP0 {1} CONFIG.PCW_USE_M_AXI_GP0 {1} \
                         CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ {100}] $ps

# ---- AXI DMA (basit mod, SG yok)
set dma [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_dma axi_dma_0]
set_property -dict [list CONFIG.c_include_sg {0} CONFIG.c_sg_length_width {26} \
    CONFIG.c_m_axis_mm2s_tdata_width {32} CONFIG.c_m_axi_mm2s_data_width {32} \
    CONFIG.c_s_axis_s2mm_tdata_width {64} CONFIG.c_m_axi_s2mm_data_width {64} \
    CONFIG.c_mm2s_burst_size {16} CONFIG.c_s2mm_burst_size {16}] $dma

# ---- bizim modülümüz (RTL module reference)
set fir [create_bd_cell -type module -reference fir_tmr_axi fir_tmr_axi_0]

# ---- akış bağlantıları
connect_bd_intf_net [get_bd_intf_pins axi_dma_0/M_AXIS_MM2S] [get_bd_intf_pins fir_tmr_axi_0/s_axis]
connect_bd_intf_net [get_bd_intf_pins fir_tmr_axi_0/m_axis]  [get_bd_intf_pins axi_dma_0/S_AXIS_S2MM]

# ---- AXI-Lite (kontrol) ve HP0 (bellek) bağlantıları: Vivado otomasyonu
set clk "/processing_system7_0/FCLK_CLK0 (100 MHz)"
apply_bd_automation -rule xilinx.com:bd_rule:axi4 \
    -config [list Clk_master $clk Clk_slave $clk Clk_xbar $clk Master /processing_system7_0/M_AXI_GP0 \
             Slave /axi_dma_0/S_AXI_LITE intc_ip {New AXI Interconnect} master_apm 0] \
    [get_bd_intf_pins axi_dma_0/S_AXI_LITE]
apply_bd_automation -rule xilinx.com:bd_rule:axi4 \
    -config [list Clk_master $clk Clk_slave $clk Clk_xbar $clk Master /processing_system7_0/M_AXI_GP0 \
             Slave /fir_tmr_axi_0/s_axi intc_ip {Auto} master_apm 0] \
    [get_bd_intf_pins fir_tmr_axi_0/s_axi]
apply_bd_automation -rule xilinx.com:bd_rule:axi4 \
    -config [list Clk_master $clk Clk_slave $clk Clk_xbar $clk Master /axi_dma_0/M_AXI_MM2S \
             Slave /processing_system7_0/S_AXI_HP0 intc_ip {Auto} master_apm 0] \
    [get_bd_intf_pins processing_system7_0/S_AXI_HP0]
apply_bd_automation -rule xilinx.com:bd_rule:axi4 \
    -config [list Clk_master $clk Clk_slave $clk Clk_xbar $clk Master /axi_dma_0/M_AXI_S2MM \
             Slave /processing_system7_0/S_AXI_HP0 intc_ip {Auto} master_apm 0] \
    [get_bd_intf_pins axi_dma_0/M_AXI_S2MM]
# saat/reset otomasyonun bağlamadığı pinler kaldıysa
foreach p {fir_tmr_axi_0/aclk axi_dma_0/m_axi_mm2s_aclk axi_dma_0/m_axi_s2mm_aclk} {
    if {[llength [get_bd_nets -quiet -of_objects [get_bd_pins $p]]] == 0} {
        connect_bd_net [get_bd_pins processing_system7_0/FCLK_CLK0] [get_bd_pins $p]
    }
}
if {[llength [get_bd_nets -quiet -of_objects [get_bd_pins fir_tmr_axi_0/aresetn]]] == 0} {
    connect_bd_net [get_bd_pins [lindex [get_bd_cells -filter {VLNV =~ *proc_sys_reset*}] 0]/peripheral_aresetn] \
                   [get_bd_pins fir_tmr_axi_0/aresetn]
}

assign_bd_address
validate_bd_design
save_bd_design

# ---- HDL sarmalayıcı, sentez, uygulama, bitstream
set bdfile [get_files $bd.bd]
set wrapper [make_wrapper -files $bdfile -top]
add_files -norecurse $wrapper
set_property top ${bd}_wrapper [current_fileset]
update_compile_order -fileset sources_1
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1

open_run impl_1
set rep [file join $root hdl vivado out overlay_rapor]
file mkdir $rep
report_utilization -hierarchical -file [file join $rep util_hier.rpt]
report_timing_summary -file [file join $rep timing.rpt]

# ---- PYNQ dosyaları: .bit ve .hwh AYNI temel adla aynı klasörde olmalı
set ov [file join $root pynq overlay]
file mkdir $ov
file copy -force [file join $pdir fir_tmr_overlay.runs impl_1 ${bd}_wrapper.bit] [file join $ov fir_tmr.bit]
set hwh [glob -nocomplain [file join $pdir fir_tmr_overlay.gen sources_1 bd $bd hw_handoff $bd.hwh]]
if {$hwh eq ""} { set hwh [glob [file join $pdir * sources_1 bd $bd hw_handoff $bd.hwh]] }
file copy -force [lindex $hwh 0] [file join $ov fir_tmr.hwh]
puts "== Bitti: pynq/overlay/fir_tmr.bit ve fir_tmr.hwh hazır. Bunları PYNQ kartına kopyalayın."
