function sonuc = sdr_analiz(kayitlar, varargin)
%SDR_ANALIZ  Bir veya daha çok SDR kaydını (gerçek veya sentetik) uçtan uca çözer ve ölçer.
%
%   Zincir: ham I/Q (complex64) -> int16'ya ölçekle -> EŞLEŞMİŞ FİLTRE (bit-doğru FPGA modeli)
%           -> zamanlama + CFO + çerçeve yakalama + PLL -> bitler, CRC
%           -> gönderilen bitlerle karşılaştırma (.json'daki tx_cerceveler_hex)
%   Algoritmalar python/sdr/analiz.py ve python/sdrtmr/rx.py ile birebir aynıdır.
%   Eşleşmiş filtreyi GERÇEK FPGA'da çalıştırmak için aynı kaydı Python'da açın:
%     python sdr/analiz.py ../kayitlar/<kayıt> --fpga tcp:192.168.2.99
%
%   >> sdr_analiz('sentetik_m_adim2')
%   >> sdr_analiz('adim1_20270110_141500')
%   >> sdr_analiz('adim3_*')                    % joker: birden çok kayıt -> ortak tablo + BER grafiği
%   >> s = sdr_analiz({'adim2_a', 'adim2_b'}, 'Grafik', false)
%
%   Üretir: results/08_sdr_matlab/<kayıt>/{spektrum,takimyildiz,goz,senkron}.png, ozet.json
%           results/08_sdr_matlab/ozet.csv (her kayıt bir satır; aynı ad tekrar çözülürse güncellenir)
%           results/08_sdr_matlab/ber_olcum.png (en az 2 kayıtta BER ölçülebildiyse)
%
%   Ölçülenler:
%     tepe     : max|x| (1.0 = ADC tam ölçeği). > 0.9 ise doyma -> RX kazancını düşürün.
%     CFO [Hz] : parça başına kaba (kare + FFT) + çerçeve başına ince (bilinen semboller). ppm = CFO/fc.
%     SCO [ppm]: parça başına zamanlama tau'nun zamana göre eğimi.
%     Eb/N0    : CRC'si doğru çerçevelerde Eb/N0 ~ 1 / E|y - d|^2 (üst sınır ~35 dB).
%     BER, PER : bit hatası / toplam bit;  PER = 1 - CRC doğru / gönderilmiş olması gereken çerçeve.
addpath(fullfile(fileparts(mfilename('fullpath')), 'lib'));
P = sdr_param();
a = ayar_oku(struct('Grafik', true), varargin);
if ischar(kayitlar), kayitlar = {kayitlar}; end
yollar = {};
for k = 1:numel(kayitlar)
    p = kayitlar{k};
    if any(p == '*') || any(p == '?')
        [d, ad] = fileparts(p);
        if isempty(d), d = fullfile(proje_kok(), 'kayitlar'); end
        L = dir(fullfile(d, [regexprep(ad, '\.npy$', ''), '.npy']));
        for j = 1:numel(L), yollar{end+1} = fullfile(d, L(j).name); end %#ok<AGROW>
    else
        yollar{end+1} = p; %#ok<AGROW>
    end
end
if isempty(yollar), error('Kayıt bulunamadı: %s', strjoin(kayitlar, ', ')); end
if a.Grafik, set(0, 'DefaultFigureVisible', 'off'); end
sonuc = {};
for k = 1:numel(yollar)
    sonuc{end+1} = analiz_tek(yollar{k}, P, a.Grafik); %#ok<AGROW>
end
tablo_guncelle(sonuc);
if a.Grafik, ber_grafigi(); end
if numel(sonuc) == 1, sonuc = sonuc{1}; end
end

% =====================================================================================
function res = analiz_tek(yol, P, grafik)
[iq, meta, taban] = kayit_yukle(yol);
[~, ad] = fileparts(taban);
od = fullfile(proje_kok(), 'results', '08_sdr_matlab', ad);
if ~exist(od, 'dir'), mkdir(od); end
fs = meta.fs; fc = meta.fc;
fprintf('\n== %s  (adım %s, %s, %.2f s)\n', ad, num2str(alan(meta, 'adim', '?')), ...
        alan(meta, 'kaynak', '?'), numel(iq)/fs);
tepe = max(abs(iq));
if tepe > 0.9, fprintf('  UYARI: tepe genliği %.2f -> ADC doyuyor olabilir, RX kazancını düşürün\n', tepe); end

% 1) Spektrum -----------------------------------------------------------------------
if grafik
    [f, pxx] = welch_psd(iq, fs, 4096);
    fig = figure('Position', [100 100 700 360]);
    plot(f/1e3, 10*log10(pxx/max(pxx)), 'Color', renk('mavi'), 'LineWidth', 1.2); hold on;
    bw = (1 + P.ALPHA) * P.RS / 2;
    plot([-bw -bw]/1e3, [-70 3], '--', 'Color', renk('gri'));
    plot([bw bw]/1e3, [-70 3], '--', 'Color', renk('gri'));
    text(bw/1e3, -5, '  \pm(1+\alpha)Rs/2', 'Color', renk('gri'), 'FontSize', 8);
    ylim([-70 3]); xlabel('Frekans (taban bant) [kHz]'); ylabel('Güç yoğunluğu [dB, tepeye göre]');
    title([ad, ': ham kayıt spektrumu'], 'Interpreter', 'none');
    sekil_kaydet(fig, fullfile(od, 'spektrum.png'));
end

% 2) Eşleşmiş filtre (FPGA'nın bit-doğru modeli) --------------------------------------
[i16, q16] = iq_int16(iq);
[I, Q] = esles_filtre_q15(i16, q16, P);

% 3) Alıcı --------------------------------------------------------------------------
[frames, ch] = alici_parcali(I, Q, P);
[wf, tx_cer] = tx_referans(meta, P);
periyot = numel(wf) / fs;
beklenen = numel(iq)/fs / periyot * size(tx_cer, 1);
res = struct('kayit', ad, 'adim', alan(meta, 'adim', []), 'kaynak', alan(meta, 'kaynak', ''), ...
             'fpga', 'matlab-bitdogru', 'sure_s', numel(iq)/fs, 'tepe', tepe, ...
             'cerceve_beklenen', floor(beklenen));
if isempty(frames)
    fprintf('  ÇERÇEVE BULUNAMADI. Spektrumda sinyal var mı? Kazançları / frekansı kontrol edin.\n');
    res.cerceve_bulunan = 0; res.crc_dogru = 0; res.ber = NaN; res.per = 1;
    json_yaz(fullfile(od, 'ozet.json'), res);
    return;
end
sc = skorla(frames, tx_cer, P);
iyi = frames([frames.crc_ok]);
cfo = median(ch(:, 3)) + median([frames.cfo_fine_hz]);
tau = unwrap(ch(:, 2)*2*pi/P.SPS) * P.SPS/(2*pi);
if size(ch, 1) > 2
    pf = polyfit(ch(:, 1), tau, 1);
    sco = -pf(1) * 1e6;          % sco > 0 <=> RX saati yavaş: sembol tepeleri ERKEN gelir, tau azalır
else
    sco = 0;
end
if ~isempty(iyi)
    y = cell2mat(arrayfun(@(f) f.soft(P.NK+1:end), iyi, 'UniformOutput', false));
    d = 1 - 2*double(cell2mat(arrayfun(@(f) f.bits(P.NK+1:end), iyi, 'UniformOutput', false)));
    ebn0 = 10*log10(1 / mean(abs(y - d).^2));
else
    ebn0 = NaN;
end
ber = sc.bit_errors / max(sc.bits, 1);
ber_th = 0.5*erfc(sqrt(10^(ebn0/10)));
res.cerceve_bulunan = numel(frames); res.crc_dogru = numel(iyi);
res.bit_hatasi = sc.bit_errors; res.bit = sc.bits; res.ber = ber;
res.ber_teorik_kestirilen_ebn0 = ber_th;
res.per = max(0, 1 - numel(iyi)/max(beklenen, 1));
res.cfo_hz = cfo; res.cfo_ppm = cfo/fc*1e6; res.sco_ppm = sco; res.ebn0_db = ebn0;
res.asm_hatasi_ort = mean([frames.asm_errors]);
if isfield(meta, 'gercek'), res.gercek = meta.gercek; end
fprintf('  çerçeve: %d bulundu / ~%d gönderildi, CRC doğru %d;  BER %.2e (teori @%.1f dB: %.2e)\n', ...
        numel(frames), floor(beklenen), numel(iyi), ber, ebn0, ber_th);
fprintf('  CFO %.0f Hz (%.2f ppm), SCO %.2f ppm, Eb/N0 ~ %.1f dB, tepe %.2f\n', ...
        cfo, cfo/fc*1e6, sco, ebn0, tepe);
if isfield(meta, 'gercek')
    g = meta.gercek;
    fprintf('  (sentetik kayıt, gerçek değerler: Eb/N0 %.1f dB, CFO %.0f Hz, SCO %.2f ppm)\n', ...
            g.ebn0_db, g.cfo_hz, g.sco_ppm);
end
json_yaz(fullfile(od, 'ozet.json'), res);
if ~grafik, return; end

% 4) Takımyıldız -----------------------------------------------------------------------
ys = [frames.soft];
ys = ys(1:min(end, 20000));
fig = figure('Position', [100 100 420 420]);
plot(real(ys), imag(ys), '.', 'MarkerSize', 3, 'Color', renk('mavi'));
axis([-2 2 -2 2]); axis square;
xlabel('I (karar sonrası, normalize)'); ylabel('Q');
title(sprintf('Takımyıldız, Eb/N0 ~ %.1f dB', ebn0));
sekil_kaydet(fig, fullfile(od, 'takimyildiz.png'));

% 5) Göz diyagramı: ilk iyi çerçevenin MF çıkışı, CFO ve fazı giderilmiş -----------------
if isempty(iyi), fr = frames(1); else, fr = iyi(1); end
z = I + 1j*Q;
n = (0:P.NF*P.SPS-1).';
seg = kubik_ara(z, fr.sample + n);
seg = seg .* exp(-2j*pi*median(ch(:, 3))/fs*n);
kk = (0:P.NK-1).' * P.SPS;
u = seg(kk + 1) .* P.KNOWN(:);
lag = P.NK/2;
w = angle(sum(u(lag+1:end) .* conj(u(1:end-lag)))) / (lag*P.SPS);
aa = sum(u .* exp(-1j*w*kk));
seg = seg .* exp(-1j*(angle(aa) + w*n)) / (abs(aa)/P.NK);
up = 8;
r = kubik_ara(real(seg), (0:numel(seg)*up-1).'/up);
Lz = 2*P.SPS*up;
tt = ((0:Lz-1)/(P.SPS*up) - 0.5).';
izler = [];
for j = P.NK:(P.NF - 4)                       % yük sembolleri: her iz 2 sembol uzunluğunda
    st = (j*P.SPS - P.SPS/2)*up;
    if st + Lz <= numel(r), izler(:, end+1) = r(st + (1:Lz)); end %#ok<AGROW>
end
acik_mavi = 1 - 0.35*(1 - renk('mavi'));      % saydamlık yerine açık ton (Octave uyumlu)
fig = figure('Position', [100 100 550 360]); hold on;
plot(tt, izler, 'Color', acik_mavi, 'LineWidth', 0.5);
plot([0 0], ylim, '--', 'Color', renk('gri')); plot([1 1], ylim, '--', 'Color', renk('gri'));
xlabel('Zaman [sembol]  (kesikli çizgi = karar anı)'); ylabel('Eşleşmiş filtre çıkışı (I)');
title(sprintf('Göz diyagramı (bir çerçeve), Eb/N0 ~ %.1f dB', ebn0));
sekil_kaydet(fig, fullfile(od, 'goz.png'));

% 6) Senkronizasyon izleri ---------------------------------------------------------------
fig = figure('Position', [100 100 700 440]);
t = ch(:, 1)/fs;
subplot(2, 1, 1);
plot(t, ch(:, 3)/1e3, 'o-', 'MarkerSize', 3, 'Color', renk('turuncu'));
ylabel('Kaba CFO [kHz]');
title(sprintf('Parça başına kestirimler: CFO %.0f Hz, SCO %.2f ppm', cfo, sco));
subplot(2, 1, 2);
plot(t, tau, 'o-', 'MarkerSize', 3, 'Color', renk('aqua'));
ylabel('Zamanlama \tau [örnek]'); xlabel('Kayıt zamanı [s]');
sekil_kaydet(fig, fullfile(od, 'senkron.png'));
end

% =====================================================================================
function v = alan(s, ad, vars)
if isfield(s, ad) && ~isempty(s.(ad)), v = s.(ad); else, v = vars; end
end

function tablo_guncelle(satirlar)
yol = fullfile(proje_kok(), 'results', '08_sdr_matlab', 'ozet.csv');
cols = {'kayit', 'adim', 'kaynak', 'fpga', 'sure_s', 'tepe', 'cerceve_beklenen', 'cerceve_bulunan', ...
        'crc_dogru', 'per', 'bit_hatasi', 'bit', 'ber', 'ebn0_db', 'cfo_hz', 'cfo_ppm', 'sco_ppm'};
eski = struct('ad', {}, 'satir', {});
if exist(yol, 'file')
    L = strsplit(fileread(yol), char(10));
    for k = 2:numel(L)
        if isempty(strtrim(L{k})), continue; end
        v = strsplit(strtrim(L{k}), ',');
        eski(end+1) = struct('ad', v{1}, 'satir', strtrim(L{k})); %#ok<AGROW>
    end
end
for k = 1:numel(satirlar)
    r = satirlar{k};
    h = cell(1, numel(cols));
    for j = 1:numel(cols)
        if ~isfield(r, cols{j}) || isempty(r.(cols{j})), h{j} = '';
        elseif ischar(r.(cols{j})), h{j} = r.(cols{j});
        elseif isnan(r.(cols{j})), h{j} = '';
        elseif r.(cols{j}) == round(r.(cols{j})) && abs(r.(cols{j})) < 1e9, h{j} = sprintf('%d', r.(cols{j}));
        else, h{j} = sprintf('%.4g', r.(cols{j}));
        end
    end
    s = strjoin(h, ',');
    j = find(strcmp({eski.ad}, r.kayit), 1);
    if isempty(j), eski(end+1) = struct('ad', r.kayit, 'satir', s); else, eski(j).satir = s; end %#ok<AGROW>
end
[~, o] = sort({eski.ad});
f = fopen(yol, 'w');
fprintf(f, '%s\n', strjoin(cols, ','));
for k = o, fprintf(f, '%s\n', eski(k).satir); end
fclose(f);
fprintf('  yazıldı: results/08_sdr_matlab/ozet.csv\n');
end

function ber_grafigi()
% ozet.csv'deki BER > 0 ölçülmüş kayıtlar: ölçülen BER - kestirilen Eb/N0, teorik BPSK eğrisiyle.
yol = fullfile(proje_kok(), 'results', '08_sdr_matlab', 'ozet.csv');
L = strsplit(fileread(yol), char(10));
hdr = strsplit(strtrim(L{1}), ',');
ib = find(strcmp(hdr, 'ber')); ie = find(strcmp(hdr, 'ebn0_db')); ik = find(strcmp(hdr, 'kayit'));
ib2 = find(strcmp(hdr, 'bit'));
E = []; B = []; Bn = []; A = {};
for k = 2:numel(L)
    if isempty(strtrim(L{k})), continue; end
    v = strsplit(strtrim(L{k}), ',');
    b = str2double(v{ib}); e = str2double(v{ie}); nb = str2double(v{ib2});
    if ~isnan(b) && ~isnan(e)
        E(end+1) = e; B(end+1) = b; Bn(end+1) = nb; A{end+1} = v{ik}; %#ok<AGROW>
    end
end
if numel(E) < 2, return; end
fig = figure('Position', [100 100 560 400]);
eb = linspace(0, max(14, ceil(max(E)) + 1), 300);
semilogy(eb, 0.5*erfc(sqrt(10.^(eb/10))), '-', 'Color', renk('mavi')); hold on;
Bp = max(B, 1 ./ max(Bn, 1));          % BER = 0 ise "< 1/bit" olarak çiz
sifir = B == 0;
semilogy(E(~sifir), Bp(~sifir), 'o', 'Color', renk('turuncu'), 'MarkerFaceColor', renk('turuncu'));
if any(sifir)
    semilogy(E(sifir), Bp(sifir), 'v', 'Color', renk('turuncu'));
end
xlabel('Kestirilen E_b/N_0 [dB]'); ylabel('BER');
ylim([1e-7 0.5]); xlim([0, max(14, ceil(max(E)) + 1)]);
if any(sifir), lg = {'teori (BPSK, AWGN)', 'ölçülen', 'ölçülen = 0 (üst sınır 1/bit)'};
else, lg = {'teori (BPSK, AWGN)', 'ölçülen'}; end
legend(lg, 'Location', 'southwest');
title('Ölçülen BER - teorik BPSK');
sekil_kaydet(fig, fullfile(proje_kok(), 'results', '08_sdr_matlab', 'ber_olcum.png'));
end
