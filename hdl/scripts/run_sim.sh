#!/usr/bin/env bash
# =============================================================================
# run_sim.sh -- Bütün VHDL testbench'lerini GHDL ile derler ve çalıştırır.
#
# Kullanım (depo kök klasöründen):
#     python python/05_hdl_test_vektorleri.py     # önce test vektörleri
#     bash hdl/scripts/run_sim.sh                  # sonra simülasyon
# İsteğe bağlı: bash hdl/scripts/run_sim.sh --wave   (tekil durum için GTKWave dalga dosyası)
#              bash hdl/scripts/run_sim.sh --only data/tb/d2_rtl   (yalnız bu klasörü tb_fir_tmr ile)
#
# Gereksinim: GHDL >= 3 (Linux: apt install ghdl; Windows: GHDL release zip veya WSL)
# Her testbench sonunda "SONUC: BASARILI" yazmalıdır. Herhangi biri başarısızsa
# betik 1 koduyla çıkar.
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/../.."
W=build/ghdl
mkdir -p "$W"
GH="ghdl"
OPT="--std=08 --workdir=$W -frelaxed"

echo "== Derleme"
for f in fir_pkg majority_voter sched_ram fir_core fir_tmr fir_tmr_axi; do
    $GH -a $OPT hdl/src/$f.vhd
done
$GH -a $OPT hdl/tb/tb_fir_tmr.vhd hdl/tb/tb_fir_tmr_axi.vhd
$GH -e $OPT tb_fir_tmr
$GH -e $OPT tb_fir_tmr_axi

fail=0
run() {   # $1 = testbench, $2 = durum klasörü, $3.. ek argümanlar (ör. --wave=...)
    local tb=$1 dir=$2; shift 2
    echo "== $tb  ($dir)"
    local log
    log=$($GH -r $OPT "$tb" -gG_DIR="$dir" --ieee-asserts=disable-at-0 "$@" 2>&1 || true)
    echo "$log" | grep -E "SONUC|FARK|sayac|INFO|alici|tb_fir|error" || true
    if ! echo "$log" | grep -q "SONUC: BASARILI"; then
        echo "   !!! BAŞARISIZ: $tb $dir"; fail=1
    fi
}
if [[ "${1:-}" == "--only" ]]; then
    run tb_fir_tmr "$2"
    exit $fail
fi
WAVE=()
if [[ "${1:-}" == "--wave" ]]; then WAVE=(--wave=$W/tekil.ghw); fi
run tb_fir_tmr data/tb/hatasiz
run tb_fir_tmr data/tb/tekil "${WAVE[@]}"
run tb_fir_tmr data/tb/poisson
run tb_fir_tmr_axi data/tb/axi
if [[ $fail -eq 0 ]]; then echo "== TÜM TESTBENCH'LER BAŞARILI"; else echo "== HATA VAR"; exit 1; fi
