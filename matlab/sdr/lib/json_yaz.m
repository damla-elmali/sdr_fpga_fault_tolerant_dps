function json_yaz(dosya, s)
%JSON_YAZ  Bir yapıyı (struct) okunaklı JSON olarak UTF-8 yazar (MATLAB R2021a+ / Octave 7+).
if exist('OCTAVE_VERSION', 'builtin')
    t = jsonencode(s);                      % Octave: tek satır (yine geçerli JSON)
else
    try
        t = jsonencode(s, 'PrettyPrint', true);
    catch
        t = jsonencode(s);                  % R2021a öncesi MATLAB: tek satır
    end
end
f = fopen(dosya, 'w', 'n', 'UTF-8');
fwrite(f, unicode2native(t, 'UTF-8'), 'uint8');
fclose(f);
end
