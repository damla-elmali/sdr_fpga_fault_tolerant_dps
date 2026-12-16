function P = sdr_param()
%SDR_PARAM  Projenin SDR/BPSK parametreleri (MATLAB tarafı).
%
%   P = sdr_param()
%
%   Bu değerler python/sdrtmr/params.py ile BİREBİR AYNIDIR. Tek doğruluk kaynağı
%   params.py'dir; orada bir şey değişirse burası da elle güncellenmelidir.
%   Gerekçeler: docs/faz2/01_parametre_secimi.md
%
%   Neden aynı olmak zorunda?  MATLAB'da gönderilen dalga, Python alıcısında ve
%   FPGA'daki (VHDL) eşleşmiş filtrede çözülür. Örnekleme hızı, sembol başına
%   örnek, RRC roll-off'u ve çerçeve yapısı iki tarafta farklı olursa hiçbir
%   çerçeve bulunamaz.

% ------------------------------------------------------------ RF / SDR
P.FS    = 1e6;          % örnekleme hızı [örnek/s] (1 MS/s)
P.SPS   = 4;            % sembol başına örnek
P.RS    = P.FS / P.SPS; % sembol hızı = 250 kbaud (BPSK: 250 kbit/s)
P.FC    = 2.45e9;       % varsayılan merkez frekansı [Hz] (ISM bandı)

% USRP-2900 (B200 sınıfı) saat ayarı: 16 MHz / 16 = 1 MHz -> tam sayı ondalama/aradeğerleme
P.MASTER_CLOCK = 16e6;
P.ORAN         = P.MASTER_CLOCK / P.FS;    % DecimationFactor = InterpolationFactor = 16

% ------------------------------------------------------------ RRC
P.ALPHA  = 0.35;        % roll-off
P.SPAN   = 8;           % açıklık [sembol]
P.N_TAPS = P.SPAN * P.SPS + 1;   % 33 katsayı

% ------------------------------------------------------------ sabit nokta (FPGA ile aynı)
P.SHIFT  = 15;          % Q2.30 -> Q1.15
P.W_OUT  = 16;

% ------------------------------------------------------------ çerçeve
P.PREAMBLE_LEN  = 64;           % 0101... önsöz
P.ASM_HEX       = '1ACFFC1D';   % CCSDS Attached Sync Marker
P.PAYLOAD_BYTES = 64;
P.HEADER_BITS   = 16;           % sıra numarası
P.CRC_BITS      = 16;           % CRC-16-CCITT
P.GAP_SAMPLES   = 256;          % çerçeveler arası boşluk (sıfır örnek)
P.AMPLITUDE     = 0.7;          % TX tepe genliği (DAC tam ölçeği = 1.0)

% Türetilmiş sabitler
P.PREAMBLE_BITS = mod(0:P.PREAMBLE_LEN-1, 2);                 % 0 1 0 1 ...
P.ASM_BITS      = hex_bit(P.ASM_HEX);                          % 32 bit
P.SYNC_BITS     = [P.PREAMBLE_BITS, P.ASM_BITS];               % 96 bilinen bit
P.NK            = numel(P.SYNC_BITS);                          % 96
P.BODY_BITS     = P.HEADER_BITS + 8*P.PAYLOAD_BYTES + P.CRC_BITS;   % 544
P.NF            = P.NK + P.BODY_BITS;                          % 640 bit = 640 sembol
P.KNOWN         = 1 - 2*P.SYNC_BITS;                           % bilinen semboller (+1/-1)
P.RAND          = ccsds_rastgele(P.BODY_BITS);                 % rastgeleleştirici dizisi
end

function b = hex_bit(h)
b = reshape((dec2bin(hex2dec(h(:)), 4) - '0').', 1, []);
end
