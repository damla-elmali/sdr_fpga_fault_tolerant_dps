function s = json_oku(dosya)
%JSON_OKU  JSON dosyasını yapıya (struct) çevirir.
f = fopen(dosya, 'r');
b = fread(f, inf, 'uint8=>uint8').';
fclose(f);
s = jsondecode(native2unicode(b, 'UTF-8'));
end
