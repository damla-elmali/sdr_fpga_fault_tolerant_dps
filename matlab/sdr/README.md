# matlab/sdr: USRP betikleri (iki ayrı NI USRP-2900)

Ayrıntılı anlatım, beklenen çıktılar ve jüri soruları: [docs/faz2/08_sdr_testleri.md](../../docs/faz2/08_sdr_testleri.md).

```
Uydu A PC'si (MATLAB)          USRP-A TX/RX ──[≥30 dB]──► USRP-B RX2          Uydu B PC'si (MATLAB)
uydu_a_verici.m                       veya anten ...... anten                uydu_b_alici.m → kayitlar/<ad>.npy+.json
                                                                              sdr_analiz.m  (veya Python analiz.py --fpga tcp:IP)
```

| Sıra | Komut (MATLAB, `cd matlab/sdr`) | Ne yapar |
|---|---|---|
| 0 | `sdr_oz_test` | Donanımsız: sentetik kayıt üret, çöz, ölçütlerle karşılaştır → `ÖZ-SINAMA GEÇTİ` |
| 1 | `sdr_kurulum_kontrol` | Araç kutusu, destek paketi, bağlı USRP'lerin seri numaraları |
| 2 | `uydu_a_verici('Seri','<A>','Kazanc',50)` | Uydu A: sensör paketlerini BPSK ile sürekli gönderir (Enter ile durur) |
| 2b | `rx_seviye_tara('Seri','<B>')` | Uydu B: RX kazancını 0–70 dB tarar; her kazançta seviye, x² tonu (BPSK var mı), kaba CFO, çözülen çerçeve/CRC → önerilen RX kazancı |
| 3 | `uydu_b_alici('Adim',1,'Seri','<B>','Kazanc',<önerilen>,'Sure',3)` | Uydu B: 3 s ham I/Q kaydı → `kayitlar/adim1_<tarih>.npy/.json` |
| 4 | `sdr_analiz('adim1_<tarih>')` | Spektrum, takımyıldız, göz, CFO, SCO, Eb/N0, BER → `results/08_sdr_matlab/` |

Adımlar: **1** kablo + ≥30 dB zayıflatıcı, **2** her USRP'de bir anten (1–3 m), **3** TX kazancı düşürülerek BER taraması.
`lib/` klasöründeki fonksiyonlar `python/sdrtmr/` kütüphanesinin MATLAB karşılıklarıdır. Parametreler `lib/sdr_param.m` içindedir ve `python/sdrtmr/params.py` ile aynı tutulmalıdır.
Gereken: MATLAB R2021a+, Communications Toolbox, Communications Toolbox Support Package for USRP Radio. Donanımsız kısımlar (sentetik kayıt, analiz, öz-sınama) GNU Octave 7+ ile de çalışır (grafikler için `graphics_toolkit('gnuplot')` gerekebilir).
