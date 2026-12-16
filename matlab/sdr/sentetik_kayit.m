function sentetik_kayit(varargin)
%SENTETIK_KAYIT  USRP olmadan, uydu_b_alici kayıtlarıyla AYNI BİÇİMDE yapay kayıt üretir.
%
%   Neden?  (1) sdr_analiz'i ve Python/FPGA hattını donanım gelmeden sınamak,
%           (2) "bilinen doğru" bir kayıt elde etmek: CFO, SCO, gecikme ve Eb/N0'ı BİZ seçiyoruz,
%               analiz bunları geri bulmalı.
%
%   >> sentetik_kayit                                   % 3 senaryo -> kayitlar/sentetik_m_adim1..3
%   >> sentetik_kayit('EbN0', 6, 'Cfo', 9000, 'Sco', 3, 'Ad', 'deneme')
%   >> for e = [4 6 8 10]     % adım 3'ün (BER taraması) donanımsız provası
%   >>     sentetik_kayit('EbN0', e, 'Cfo', 5390, 'Sco', 2.2, 'Sure', 2, 'Adim', 3, ...
%   >>                    'Ad', sprintf('sentetik_m_tarama_eb%02d', e));
%   >> end
%   >> sdr_analiz('sentetik_m_tarama_*')          % -> results/08_sdr_matlab/ber_olcum.png
%
%   Senaryolar (iki AYRI USRP; aynı cihaz çifti -> benzer ppm farkı, sıcaklıkla biraz kayar):
%     adım 1: kablo + 30 dB  -> CFO 4.9 kHz (2.0 ppm @ 2.45 GHz), SCO 2.0 ppm, Eb/N0 22 dB
%     adım 2: antenler, 2 m  -> CFO 5.15 kHz (2.1 ppm),          SCO 2.1 ppm, Eb/N0 14 dB
%     adım 3: zayıf bağlantı -> CFO 5.39 kHz (2.2 ppm),          SCO 2.2 ppm, Eb/N0 8 dB
%   (CFO = ppm farkı x fc; SCO aynı referans osilatöründen geldiği için aynı ppm.)
%
%   Ayarlar: EbN0 [] (boşsa 3 senaryo), Cfo 0, Sco 0, Sure 1 [s], NCerceve 16, Tohum 2026,
%            Ad 'sentetik_m', Adim 0 (tek kayıtta .json'a yazılan adım no),
%            RastgeleTohum 7 (kanal gürültüsü için)
addpath(fullfile(fileparts(mfilename('fullpath')), 'lib'));
P = sdr_param();
a = ayar_oku(struct('EbN0', [], 'Cfo', 0, 'Sco', 0, 'Sure', 1, 'NCerceve', 16, 'Tohum', 2026, ...
                    'Ad', 'sentetik_m', 'Adim', 0, 'RastgeleTohum', 7), varargin);
rng(a.RastgeleTohum);                % kanal gürültüsü tekrarlanabilir olsun (MATLAB ve Octave 7+)
if ~isempty(a.EbN0)
    uret(a.Ad, a.Adim, a.EbN0, a.Cfo, a.Sco, a, P);
else
    S = [22, 4900, 2.0; 14, 5145, 2.1; 8, 5390, 2.2];
    for k = 1:3
        uret(sprintf('sentetik_m_adim%d', k), k, S(k, 1), S(k, 2), S(k, 3), a, P);
    end
end
end

function uret(ad, adim, ebn0, cfo, sco, a, P)
[wf, cerceveler] = tx_dalga(a.NCerceve, a.Tohum, P);
wf = double(wf);
N = round(a.Sure * P.FS);
tekrar = ceil(N / numel(wf)) + 1;
surekli = repmat(wf, tekrar, 1);                 % verici sürekli tekrarlıyor
bas = floor(rand * numel(wf));                    % kayıt rastgele bir anda başlar
seg = surekli(bas + (1:N + 64));
n_sym = sum(abs(seg) > 0) / P.SPS;                % Es: yalnız sinyalli örnekler
[i16, q16] = kanal_uygula(seg, ebn0, cfo, 2*pi*rand, 4*rand, sco, n_sym, P);
iq = complex(i16(1:N), q16(1:N)) / 32768 + 0.002*(1 + 1j);   % + küçük DC (LO sızıntısı)
meta = struct('adim', adim, 'kaynak', 'sentetik', 'uretici', 'matlab', 'fs', P.FS, 'fc', P.FC, ...
              'tx_seed', a.Tohum, 'tx_n_frames', a.NCerceve, 'overflow', 0, ...
              'gercek', struct('ebn0_db', ebn0, 'cfo_hz', cfo, 'sco_ppm', sco));
meta.tx_cerceveler_hex = cerceve_hex(cerceveler);
kayit_kaydet(ad, single(iq), meta);
end
