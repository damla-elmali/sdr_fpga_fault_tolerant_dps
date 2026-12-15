"""
params.py -- Projenin TEK parametre kaynağı (single source of truth).

Bu dosyadaki her sayı bir tasarım kararıdır. Gerekçeleri:
    docs/faz2/01_parametre_secimi.md  (ve python/01_parametre_calismasi.py çıktıları)

Python modeli, VHDL katsayı paketi (python/02_katsayi_uret.py ile üretilir),
test vektörleri ve PYNQ sürücüsü bu değerleri buradan okur. Bir parametreyi
değiştirirseniz 02_katsayi_uret.py ve 05_hdl_test_vektorleri.py'yi yeniden
çalıştırmanız gerekir.
"""

# ---------------------------------------------------------------- RF / SDR
FS = 1_000_000          # SDR örnekleme hızı [örnek/s]  (1 MS/s)
SPS = 4                 # sembol başına örnek
RS = FS // SPS          # sembol hızı [sembol/s] = 250 kbaud (BPSK: 250 kbit/s)
FC_DEFAULT = 2.45e9     # varsayılan merkez frekansı [Hz] (ISM). 433.92e6 da olabilir.

# ---------------------------------------------------------------- RRC filtre
ALPHA = 0.35            # roll-off
SPAN = 8                # filtre açıklığı [sembol]
N_TAPS = SPAN * SPS + 1 # = 33 katsayı

# ---------------------------------------------------------------- sabit nokta
W_DATA = 16             # giriş örneği genişliği (Q1.15, işaretli)
W_COEF = 16             # katsayı genişliği (Q1.15, işaretli)
W_PROD = W_DATA + W_COEF            # 32 bit çarpım
W_ACC = W_PROD + 6                  # 38 bit toplam: 33 terim için ceil(log2(33)) = 6 koruma biti
SHIFT = 15              # çıkış ölçekleme: Q2.30 -> Q1.15 (15 bit sağa kaydır, yuvarla)
W_OUT = 16              # çıkış genişliği (Q1.15, doymalı)

# ---------------------------------------------------------------- donanım mimarisi
N_CH = 2                # kanal-aralanmış (interleaved) giriş: I0,Q0,I1,Q1,...
L_DELAY = N_CH * (N_TAPS - 1) + 1   # gecikme hattı yazmaç sayısı = 65
TREE_LEVELS = 6         # 33 girişli ikili toplama ağacı: 33-17-9-5-3-2-1
PIPE_LAT = 1 + 1 + TREE_LEVELS      # x -> r0 -> p -> 6 ağaç seviyesi ... (bkz. fixed_fir.py)
# Akış (AXI-Stream) gecikmesi: çıkış kelimesi, girişten STREAM_DELAY örnek sonra gelir
STREAM_DELAY = PIPE_LAT + 1         # = 9 (bkz. fixed_fir.FixedFir.stream)

# ---------------------------------------------------------------- hata enjeksiyonu
TARGETS = {"delay": 0, "coef": 1, "prod": 2, "out": 3}
TARGET_NAMES = {v: k for k, v in TARGETS.items()}
TARGET_WIDTH = {"delay": W_DATA, "coef": W_COEF, "prod": W_PROD, "out": W_OUT}
TARGET_COUNT = {"delay": L_DELAY, "coef": N_TAPS, "prod": N_TAPS, "out": 1}
SCHED_DEPTH = 256       # modül başına donanım hata çizelgesi derinliği
MODULES = ("A", "B", "C")

# ---------------------------------------------------------------- çerçeve (paket)
PREAMBLE_LEN = 64       # +1,-1,+1,... önsöz (zamanlama ve faz kestirimi)
ASM = 0x1ACFFC1D        # CCSDS Attached Sync Marker (32 bit)
PAYLOAD_BYTES = 64
HEADER_BITS = 16        # 16 bit paket sıra numarası
CRC_BITS = 16           # CRC-16-CCITT
GAP_SAMPLES = 256       # paketler arası boşluk (sıfır örnek)
BLOCK_SAMPLES = 65536   # PC -> FPGA blok boyu (I/Q aralanmış KELİME; = 32768 karmaşık örnek)

# ---------------------------------------------------------------- PYNQ bağlantısı
PYNQ_DEFAULT_IP = "192.168.2.99"
PYNQ_PORT = 5555
