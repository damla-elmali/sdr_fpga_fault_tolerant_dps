function k = proje_kok()
%PROJE_KOK  Depo kök klasörü (matlab/sdr/lib'in üç üstü). kayitlar/ ve results/ buradadır.
k = fileparts(fileparts(fileparts(fileparts(mfilename('fullpath')))));
end
