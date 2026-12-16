function tau = oerder_meyr(z, sps)
%OERDER_MEYR  İleri beslemeli sembol zamanlama kestirimi.
%   |z[n]|^2 sembol hızında periyodiktir; tepe noktaları en iyi örnekleme anıdır.
%   Bu periyodik bileşenin fazı kesirli zaman kaymasını verir: tau in [0, sps).
%   |z|^2 fazdan bağımsız olduğu için CFO'dan ETKİLENMEZ (CFO'dan önce yapılabilir).
n = (0:numel(z)-1).';
x1 = sum(abs(z(:)).^2 .* exp(-2j*pi*n/sps));
tau = mod(-angle(x1)/(2*pi)*sps, sps);
end
