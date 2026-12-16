function [k1, k2] = pll_kazanc(bn_t, zeta)
%PLL_KAZANC  2. derece PLL döngü kazançları (normalize gürültü bant genişliği Bn*T, sönüm zeta).
if nargin < 1, bn_t = 0.005; end
if nargin < 2, zeta = 0.707; end
th = bn_t / (zeta + 1/(4*zeta));
den = 1 + 2*zeta*th + th^2;
k1 = 4*zeta*th/den;
k2 = 4*th^2/den;
end
