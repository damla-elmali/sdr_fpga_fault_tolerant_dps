function sekil_kaydet(fig, dosya)
%SEKIL_KAYDET  Şekli PNG olarak kaydeder ve kapatır (MATLAB ve Octave'da çalışır).
set(findall(fig, 'type', 'axes'), 'Box', 'off', 'XGrid', 'on', 'YGrid', 'on');
print(fig, dosya, '-dpng', '-r150');
close(fig);
fprintf('  yazıldı: %s\n', strrep(dosya, [proje_kok(), filesep], ''));
end
