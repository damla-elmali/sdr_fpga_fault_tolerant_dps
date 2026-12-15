# 10 · Gelişmiş deneyler

Minimum sistem (09) tamamlandıktan sonra yapılan deneyler. Şu an biri hazır ve çalıştırıldı (D4/D6, λ taraması). Diğerleri altyapı hazır olduğu için kısa betiklerle eklenebilir.

## D4 / D6 · λ taraması: TMR ve katsayı onarımı (`python/10_lambda_taramasi.py`)

```bash
cd python
python 10_lambda_taramasi.py                       # ~1.5 dk, sahte kart
python 10_lambda_taramasi.py --fpga tcp:192.168.2.99
```
Üretir: `results/10_lambda/tarama.csv`, `kelime_hatasi.png`, `per.png`.

**Deney:** 100 sensör paketi (Eb/N0 10 dB, CFO 6 kHz, SCO 2 ppm), λ = 3.2·10⁻¹⁰ … 10⁻⁷ (6 nokta), onarım "her blok" ve "yok". Her noktada çıkışın temizden |Δ| ≥ 256 LSB farklı kelime oranı ve alıcıdaki PER ölçülür. Düşük λ'da istatistik için tekrar yapılır (en fazla 40).

**Neden tekrar sayısı "yüksek bitli katsayı hatası" sayısına göre?** Korumasız yolun hatasını, sayıca az ama süreğen ve büyük olan katsayı hataları belirler (bit ≥ 11, olayların ~%6'sı). İlk denemede tekrar sayısı bütün olaylara göre seçilmişti. Sonuç bu nadir olayların sayısına bağlı kaldı ve eğri monoton çıkmadı. Bu da raporlanabilecek bir **istatistik dersi**dir.

| λ | A, onarımlı | V (TMR), onarımlı | A, onarımsız | V, onarımsız |
|---|---|---|---|---|
| 3.2e-10 | 8.5e-4 | 0 | 1.4e-2 | 0 |
| 1.0e-9 | 4.2e-3 | 0 | 1.2e-2 | 8.9e-6 |
| 3.2e-9 | 1.2e-2 | 6.8e-4 | 9.0e-2 | 2.7e-2 |
| 1.0e-8 | 4.1e-2 | 2.8e-3 | 1.9e-1 | 1.7e-1 |
| 3.2e-8 | 1.3e-1 | 3.5e-2 | 5.3e-1 | 4.7e-1 |
| 1.0e-7 | 2.3e-1 | 2.6e-1 | 8.7e-1 | 8.3e-1 |
(|Δ| ≥ 256 LSB kelime oranı)

**Yorum:**
1. **Korumasız + onarımlı:** λ ile yaklaşık doğrusal artış (log-log eğim ≈ 1). Teori: tek olay yeter.
2. **TMR + onarımlı:** λ ≤ 10⁻⁹'da ölçülen hata **sıfır**. Sonra korumasızdan çok daha hızlı artar (eğim ≈ 2). Teori: aynı onarım aralığında iki modül (03, bölüm 6).
3. **TMR'nin kazancı λ küçüldükçe büyür:** 10⁻⁸'de 15 kat, 3·10⁻⁹'da 17 kat, 10⁻⁹'da ölçülemeyecek kadar büyük. Gerçek yörüngedeki λ (~10⁻¹⁸) bu eğrinin çok solundadır.
4. **λ = 10⁻⁷'de TMR korumasızla aynı:** Her blokta her modülde ~17 olay var. Üç modülün ikisinin aynı anda hatasız olma olasılığı düşük. TMR'nin çalışma bölgesinin dışı.
5. **Onarımsız:** TMR yalnızca en düşük λ'da korur. Birkaç blok sonra süreğen hatalar birikir ve TMR çöker.

**Sonuç raporuna girecek cümle:** "Blok düzeyinde TMR, katsayı onarımıyla birlikte kullanıldığında, hata oranını λ'nın karesiyle ölçekleyerek korumasız tasarıma göre bir ila iki kat büyüklük mertebesi azaltmıştır. Onarım olmadan süreğen katsayı hataları birikir ve TMR'nin kazancı kaybolur."

## Diğer deneyler (altyapı hazır, sırada)

| Kod | Deney | Nasıl yapılır | Beklenen bulgu |
|---|---|---|---|
| D3 | **Kritiklik haritası:** her durum biti için sistem düzeyinde etki (paket kaybı) | `faults.all_single_faults(t0)` × 3 farklı t0, her biri için `fpga.run` + `rx.receive` (2640 × 3 koşu, ~30 dk) | katsayıların yüksek bitleri ve çarpımın işaret biti kritik; gecikme hattının düşük bitleri zararsız (03'teki haritanın sistem düzeyi karşılığı) |
| D5 | **Onarım aralığı taraması:** blok boyu 4k…64k kelime | `08`'de `BLOCK_SAMPLES` yerine parametre | TMR hatası onarım aralığıyla doğru orantılı azalır |
| D7 | **Ortak mod hatası (K17):** aynı hata A ve B'ye aynı anda | çizelgede A ve B'ye aynı satırı yazmak | TMR'nin temel varsayımının (bağımsızlık) bozulduğu durum. Oylayıcı yanılır, "gösterilen sınır" olarak raporlanır |
| D8 | **Uyuşmazlık tabanlı onarım (K18):** mm sayacı artınca yalnız o modülü onar | `COEF_ADDR`'in modül maskesi ile seçici yeniden yükleme | sürekli onarımla aynı koruma, çok daha az onarım |

## Jüri soruları
- **"TMR her zaman işe yarar mı?"** Hayır: λ × onarım aralığı küçük olduğu sürece. Grafikte TMR'nin işe yaramadığı bölge (λ ≥ 10⁻⁷) ve onarımsız durumda çöküşü gösteriliyor.
- **"Eğim 2 ne demek?"** λ 10 kat artarsa TMR'nin hata oranı ~100 kat artar. Tersine, λ 10 kat azalırsa 100 kat azalır. Korumasızda yalnızca 10 kat.
