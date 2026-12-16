function y = kubik_ara(z, pos)
%KUBIK_ARA  4 noktalı Lagrange kübik ara değer (Farrow yapısının yazılım karşılığı).
%   y = kubik_ara(z, pos)   pos: 0 TABANLI kesirli örnek konumları (Python ile aynı kural).
%   Dizi dışına taşan komşular 0 kabul edilir.
z = z(:);
pos = pos(:);
i = floor(pos);
mu = pos - i;
zp = [0; z; 0; 0];
xm1 = zp(i + 1); x0 = zp(i + 2); x1 = zp(i + 3); x2 = zp(i + 4);
y = x0 + mu .* (-xm1/3 - x0/2 + x1 - x2/6) ...
       + mu.^2 .* (xm1/2 - x0 + x1/2) ...
       + mu.^3 .* (-xm1/6 + x0/2 - x1/2 + x2/6);
end
