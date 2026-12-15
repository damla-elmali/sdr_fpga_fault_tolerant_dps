# 04 — TMR'nin Anlamı ve Hata Enjeksiyonu Stratejisi

> **Bu dosya ne için?** "İşleme modülünün tamamını mı üçleyeceğiz? TMR'nin tam anlamı ne?",
> "a) mı b) mi?" ve "gerçek, doğal bir olayı en iyi nasıl simüle ederiz?" sorularınıza cevap verir;
> projenin asıl katkısı olan **analitik hata modelini** türetir.
>
> **Önce:** [03_bpsk_ve_fir_ayrimi.md](03_bpsk_ve_fir_ayrimi.md) · **Sonra:** [05_onerilen_mimari.md](05_onerilen_mimari.md)

---

## 1. TMR'nin tam anlamı

**Üçlü Modüler Yedeklilik (TMR):** Korunmak istenen bir donanım bloğunu **üç kez** gerçeklemek,
üçüne aynı girişi vermek ve çıkışlarını bir **çoğunluk oylayıcıdan** geçirmek. Bit başına oylayıcı:

```
Y = (A ∧ B) ∨ (A ∧ C) ∨ (B ∧ C)
```

Herhangi bir anda **en fazla bir** kopya hatalıysa çıkış doğrudur. TMR hatayı **düzeltmez**,
**maskeler**: hatalı kopya hâlâ hatalıdır, sadece çıkışa yansımaz.

### 1.1 "Tamamını mı üçleyeceğiz?" — Hayır. TMR'nin üç ayrıntı düzeyi var

| Düzey | Ne üçlenir | Oylayıcı nerede | Artı | Eksi |
|---|---|---|---|---|
| **Blok düzeyi (coarse-grain)** | Bütün FIR çekirdeği ×3 | Sadece çıkışta, 1 tane | Basit, anlaşılır, ölçmesi kolay | Bir kopyadaki hata o kopyada **birikirse** ikinci bir hata TMR'yi yener |
| **İnce taneli (fine-grain / distributed)** | Her yazmaç ×3 | Her yazmaçtan sonra | Hatalar her çevrimde temizlenir, birikme yok | Çok fazla oylayıcı, büyük alan ve zamanlama maliyeti |
| **Tam TMR (full)** | Saat, reset, G/Ç, oylayıcılar dahil her şey | Üçlü oylayıcılar | En güçlü | Pratikte araç desteği (ör. TMR araçları) gerekir, lisans projesi kapsamını aşar |

Ayrıca **kısmi TMR (partial TMR)**: tasarımın sadece kritik bloklarını üçlemek. Ara raporda
kaynak gösterdiğiniz Keller & Wirthlin [6] tam olarak budur.

**Bu projedeki karar (ara raporla aynı):** **Blok düzeyinde, kısmi TMR** → yalnızca FIR çekirdeği
üçlenir. DMA, PS (ARM), Ethernet, SDR **üçlenmez**. Gerekçe:

1. Laboratuvarda PS/DMA/PC, gerçek uydudaki elemanlar değil, **deney altyapısıdır**.
2. Kaynak maliyetini net ölçmek için korunan bloğun sınırının net olması gerekir.
3. **FIR ileri beslemelidir (geri besleme yok).** Gecikme hattındaki bir hata en fazla N örnek sonra
   kendiliğinden hattan çıkar. Yani blok düzeyi TMR'nin büyük zayıflığı olan "hata birikmesi"
   **gecikme hattı için oluşmaz**. Bu, FIR'ın blok düzeyi TMR için neden iyi bir seçim olduğunun
   teknik cevabıdır (jüri sorusu!).
4. **İstisna: katsayı yazmaçları.** Katsayılar yeniden yazılmadığı sürece SEU orada **kalır**.
   Blok TMR bu hatayı maskeler ama o kopya artık **sürekli hatalıdır**; sistem "bir hata daha
   olursa çöker" durumuna düşer. Çözüm: uyuşmazlık dedektörü hatalı kopyayı bildirir → PS katsayıları
   yeniden yükler (**onarım / scrubbing benzeri**). Bunu deneyde göstermek, ince taneli TMR'ye
   gerek kalmadan birikme sorununu nasıl çözdüğünüzü kanıtlar.

### 1.2 TMR'nin korumadığı yerler (ortak mod noktaları)

```
            ┌─────────┐
 giriş ──►──┤ giriş   ├──┬──► FIR_A ──┐
 (DMA)      │ yazmacı │  ├──► FIR_B ──┼──► OYLAYICI ──► çıkış
            └─────────┘  └──► FIR_C ──┘
     ▲ ortak mod ▲     ▲ bölünme noktası              ▲ tek nokta
```

- **Bölünme noktasından önceki her şey** (giriş yazmacı, DMA, PC, RF): Hata üç kopyaya **aynı**
  girer → üç kopya aynı yanlışı üretir → oylayıcı "yanlışı" seçer. Bu yüzden her kopyanın **kendi
  giriş yazmacı** olmalı ve bölünme olabildiğince erken yapılmalı.
- **Oylayıcının kendisi:** Tek oylayıcı, tek hata noktasıdır. Küçük olduğu için hata olasılığı
  düşüktür; ama ilkesel olarak korumasızdır (çözüm: üçlü oylayıcı, kapsam dışı).
- **Saat ve reset ağları:** Ortaktır; kapsam dışı.
- **Yapılandırma belleği:** SRAM-FPGA'da en büyük SEU kesiti aslında buradadır (kullanıcı FF'lerinden
  çok daha fazla bit). Bizim modelimiz kullanıcı durumunu (FF) modelliyor; yapılandırma belleği
  hataları için gerçek dünyada **scrubbing** (Xilinx SEM IP gibi) kullanılır. Jüri sorarsa dürüstçe
  söyleyin; ara raporunuz da bunu kapsam dışı bırakmış.

### 1.3 Vivado'nun kopyaları birleştirmesini engellemek

Aynı girişi alan üç özdeş modül sentezde **tek modüle indirgenebilir**. Önlemler:

- Her kopyaya `KEEP_HIERARCHY = "yes"` ve `DONT_TOUCH = "true"` öznitelikleri.
- Her kopyanın **ayrı hata enjeksiyonu portu** olması (kopyalar artık özdeş değil; birleştirme
  imkânsızlaşır — hoş bir yan etki).
- Doğrulama: `report_utilization -hierarchical` çıktısında FIR_A, FIR_B, FIR_C'nin **ayrı ayrı ve
  eşit** kaynak kullandığını göstermek. Bu ekran görüntüsü sonuç raporuna girmeli.

---

## 2. SEU'yu "doğal" modellemek: fiziksel gerçeklik ne?

- SEU, bir **bellek elemanındaki** (FF, BRAM hücresi, yapılandırma hücresi) bitin ters dönmesidir.
- Bir FF'deki SEU, o FF **yeniden yazılana kadar** sürer. Her saat çevriminde güncellenen bir yazmaçta
  bu bir çevrimdir; ama gecikme hattında bozuk değer **bir sonraki yazmaca taşınır**; katsayı yazmacında
  ise **süresiz** kalır.
- SEU'lar zamanda **rastgele ve birbirinden bağımsızdır** → **Poisson süreci** ile modellenir:
  her bit için birim zamanda sabit bir oran λ.
- Hangi kopyanın vurulacağı **seçilmez**; her bit eşit risk altındadır. Üç kopyanın aynı anda
  etkilenmesi "zorlanmaz", bağımsız olaylar sonucu **kendiliğinden ve düşük olasılıkla** ortaya çıkar.
- Gerçek yörünge oranları bit başına çok düşüktür; bu nedenle laboratuvarda oran **yapay olarak
  binlerce/milyonlarca kat hızlandırılır**. Bu, parçacık hızlandırıcıda yapılan ışınlama testlerinin
  de mantığıdır (hızlandırılmış test).
- **Çoklu bit bozulması (MBU):** Tek parçacık fiziksel olarak komşu birkaç hücreyi aynı anda
  çevirebilir. İsteğe bağlı genişletme olarak eklenebilir (aynı yazmaçta komşu 2 bit).

---

## 3. Sizin seçenekleriniz: a) ve b)

### a) "Üç koldan rastgele birinde, belli bir yüzdeyle bit çevirme"

**İyi yanı:** Basit, TMR'nin tek hata maskelemesini doğrular, yüzdesel oran ayarlanabilir.

**Sorunu:** "Rastgele **bir** kol" demek, **aynı anda yalnızca bir kopyanın bozulmasını zorlamak**
demektir. Bu durumda TMR'nin %100 maskeleme vermesi **tanım gereği** garantidir; deney bir şey
ölçmez, sadece oylayıcının doğru yazıldığını gösterir. Doğada ise hangi kopyanın vurulacağına kimse
karar vermez.

**İyileştirilmiş hâli (önerimiz):** Her kopyadaki her bit için **bağımsız** Poisson olayları
(oran λ). O zaman:
- Düşük λ'da olayların neredeyse hepsi tek kopyada → TMR maskeler.
- λ arttıkça iki kopyanın **aynı çıkış örneğini, aynı bit konumunda** bozma olasılığı ∝ λ² büyür →
  TMR bazen başarısız olur.
- Korumasız tasarımda çıkış hata oranı ∝ λ, TMR'li tasarımda ∝ λ². **Log-log grafikte eğim 1'e
  karşı eğim 2** — bu, TMR'nin klasik güvenilirlik sonucudur ve sizin ölçümünüzle doğrulanabilir.
  Jüriye gösterilecek en güçlü grafik budur.

### b) "İki veya üç kolda aynı anda hata; baharda ek yöntemler"

**Doğru gözlem:** Bunlar gerçek. Ama ikisini ayırmak lazım:

1. **Bağımsız olayların çakışması** (iki kopyada ayrı SEU'lar aynı zamana denk gelir): a)'nın
   iyileştirilmiş hâlinde **kendiliğinden** ölçülür; ayrıca zorlamaya gerek yok.
2. **Ortak nedenli hatalar** (aynı olay birden fazla kopyayı etkiler: oylayıcıdan önceki ortak giriş
   yazmacı, saat/reset aksaklığı, fiziksel olarak yan yana yerleşmiş kopyalarda MBU): Bunlar
   **kasıtlı sınır deneyleri** olarak yapılmalı ve TMR'nin neden yetmediği gösterilmeli.

**İnce ama önemli bir ayrıntı — bit başına oylama:** Oylayıcı her biti ayrı oyladığı için,
A kopyası 3. bitte, B kopyası 7. bitte hatalıysa **çıkış yine doğrudur**. Yani "iki kopya aynı anda
hatalı = TMR başarısız" her zaman doğru değil; **aynı bit konumunda** çakışma gerekir. FIR'da
aritmetik taşmalar (carry) hatayı birçok çıkış bitine yaydığı için çakışma olasılığı yine de
yüksektir. Bunu ölçmek orijinal ve ilginç bir sonuçtur.

**"Veri üçe bölünmeden önce hata olursa ne kullanılır?"** — doğru soru. Tamamlayıcı yöntemler:

| Sorun | Yöntem | Kısaca |
|---|---|---|
| Ortak giriş tamponunda/BRAM'de SEU | **EDAC / ECC** (Hamming SEC-DED) | Tek bit hatayı düzeltir, çift bit hatayı tespit eder |
| Paket düzeyinde bozulma (RF + giriş) | **CRC + yeniden iletim**, ileri hata düzeltme (FEC) | Haberleşme katmanında korunma |
| Hatalı kopyada birikme (katsayı) | **Onarım / yeniden senkronizasyon** (scrubbing benzeri) | Uyuşmazlık bayrağı → katsayı yeniden yükleme |
| Yapılandırma belleği SEU'su | **Yapılandırma scrubbing** (ör. Xilinx SEM IP) | Kapsam dışı; gelecek çalışma |
| Daha ucuz koruma | **DWC** (çiftleme + karşılaştırma + tekrar), **ABFT** (FIR'a özgü sağlama: ör. katsayı toplamı ile kontrol), **azaltılmış hassasiyetli yedeklilik (RPR)** | TMR'ye göre daha az alan; literatürde FIR'a özgü yöntemler var |

**Önerimiz:** b)'yi bahara bırakmanız doğru. Sunumda şöyle ifade edin: *"Bu dönem tek hatalı ve
bağımsız rastgele hata senaryolarında TMR'nin maskeleme başarısını ve maliyetini ölçtük. Bahar
döneminde TMR'nin sınırlarını (ortak giriş hatası, çoklu kopya hatası) deneysel olarak gösterip,
bu sınırlar için bir tamamlayıcı yöntem (onarım mekanizması veya giriş tamponunda SEC-DED)
uygulayacağız."* Bu cümle hem dürüst hem de bahar dönemi için güçlü bir yol haritasıdır.

---

## 4. Analitik hata modeli (projenin asıl katkısı)

Doğrudan biçim (direct-form) FIR, N tap, B bitlik ikiye tümleyen giriş:

```
y[n] = Σ_{k=0}^{N-1} h[k] · x_k[n] ,     x_k[n] = x[n−k]  (k. gecikme yazmacının içeriği)
```

### 4.1 Gecikme hattı yazmacında SEU (kendiliğinden temizlenen)

n₀ anında k. yazmacın b. biti ters dönerse içerik Δ kadar değişir:

```
Δ = (1 − 2β) · 2^b          b < B−1   (β: bitin eski değeri, 0 veya 1)
Δ = −(1 − 2β) · 2^(B−1)     b = B−1   (işaret biti)
```

Bozuk değer her saat çevriminde bir sonraki yazmaca kayar; m adım sonra (k+m). yazmaçtadır:

```
e[n₀+m] = Δ · h[k+m] ,  0 ≤ m ≤ N−1−k
e[n]    = 0          ,  diğer n
```

Sonuçlar:
- **Süre:** Tam olarak N−k örnek. Son tapa yakın yazmaçtaki hata kısa sürer.
- **Biçim:** Hata dizisi, katsayı vektörünün kuyruk kısmının ölçeklenmiş kopyasıdır.
- **Enerji:** E = Δ² · Σ_{j=k}^{N-1} h[j]². Yüksek anlamlı bitler 4^b ile büyür.
- **Çıkış ölçekleme:** Çıkış S bit sağa kaydırılıp yuvarlanıyorsa gözlenen hata ≈ round(Δ·h[k+m]/2^S);
  küçük Δ'lar **yuvarlama tarafından tamamen yutulabilir** (mantıksal maskeleme). Bit-exact Python
  modeli bunu tam olarak hesaplar.

### 4.2 Katsayı yazmacında SEU (süreğen)

h[j]'nin b. biti n₀ anında dönerse (Δ_h benzer şekilde tanımlı):

```
e[n] = Δ_h · x[n−j] ,   n ≥ n₀ (yeniden yüklemeye kadar)
```

Hata **girdi sinyaliyle orantılıdır ve süreklidir**. Bu en tehlikeli sınıftır.

### 4.3 Çıkış (veya akümülatör) yazmacında SEU (geçici)

```
e[n₀] = Δ_out ,  diğer n'lerde 0
```

Tek örneklik hata. (Geri besleme olmadığı için yayılmaz.)

### 4.4 Sistem düzeyine (BPSK kararına) bağlama

Eşleşmiş filtre çıkışı sembol anlarında (her 4 örnekte bir) örneklenir. Sembol genliği A ve gürültü
σ ise, bir hata ancak karar anına denk gelip |e| ≳ A − |gürültü| olduğunda bit hatası yapar. Böylece
her (yazmaç, bit) çifti için **"kritiklik" haritası** çıkarılabilir: hangi SEU'lar zararsız, hangileri
sembol çevirir. Bu, ara raporda kaynak gösterdiğiniz "SEU'ların hepsi başarımı aynı bozmaz" iddiasının
**sizin sisteminizde nicel karşılığıdır**.

### 4.5 Dört katmanlı doğrulama zinciri

| Katman | Araç | Ne üretir |
|---|---|---|
| 1. Analitik | Yukarıdaki formüller | Beklenen e[n] |
| 2. Bit-true model | Python (numpy int64) | Örnek örnek y_ref, y_hatalı |
| 3. RTL simülasyonu | VHDL testbench (GHDL/xsim) | Aynı hata çizelgesiyle donanım çıkışı |
| 4. Donanım | PYNQ-Z1 | Aynı hata çizelgesiyle kart çıkışı |

**Başarı ölçütü:** Dört katman **bit-exact** aynı sonucu verir. (Analitik katman yuvarlama öncesi
için tam, yuvarlama sonrası için ±1 LSB.)

---

## 5. Önerilen hata enjeksiyonu altyapısı

### 5.1 Hata çizelgesi (fault schedule) yaklaşımı

Donanımda rastgele sayı üretmek yerine (LFSR), **hataları PC/Python'da üretip bir çizelge olarak
FPGA'ya yüklemeyi** öneriyoruz:

```
fault_schedule.csv
sample_index, module(A/B/C), target(delay/coef/acc/out/input), reg_index, bit
     1520   ,       A      ,     delay                      ,    7     ,  14
     1520   ,       B      ,     out                        ,    0     ,   3
     ...
```

**Neden?**
- **Tekrarlanabilirlik:** Aynı çizelge Python modeline, VHDL testbench'e ve karta verilir → dört
  katman aynı deneyi yapar. LFSR ile bu çok zordur.
- **İstatistik serbestliği:** Poisson, tek-hata taraması, MBU, ortak-mod… hepsi Python'da birkaç
  satırla üretilir; donanım değişmez.
- **Kayıt:** Ara raporun istediği "hangi modül, hangi bit, hangi an" kaydı zaten çizelgenin kendisidir.

Donanımda: çizelge küçük bir BRAM/FIFO'ya yazılır, örnek sayacı çizelgedeki indekse ulaşınca hedef
bitte XOR maskesi bir çevrim için uygulanır. Bu, fiziksel SEU'nun tam karşılığıdır (yazmacın içeriği
bir kez değişir, sonra normal davranış devam eder).

### 5.2 Hata hedefleri

| Hedef | Sınıf | Ara raporda | Öncelik |
|---|---|---|---|
| Gecikme hattı yazmaçları | Kendiliğinden temizlenen | ✅ var | Bu dönem |
| Çıkış yazmacı | Geçici | ✅ var | Bu dönem |
| Katsayı yazmaçları | Süreğen | Şekil 3.3'te var | Bu dönem/Ocak |
| Akümülatör/boru hattı yazmaçları | Geçici | "ara işlem yazmaçları" | Ocak |
| Ortak giriş yazmacı (bölünmeden önce) | Ortak mod | Kapsam dışı ilan edilmiş | Bahar (sınır deneyi) |
| Oylayıcı çıkışı | Tek nokta | Kapsam dışı | Bahar (sınır deneyi) |

> **Donanım notu:** DSP48 bloğunun **içine** absorbe edilmiş yazmaçlara (MREG/PREG) kullanıcı
> mantığından XOR uygulanamaz. Bu yüzden enjeksiyon hedefi olan yazmaçlar FF olarak (DSP dışında)
> tutulmalı; akümülatör hedefleniyorsa ilgili yazmaç DSP'ye alınmamalı. Gecikme hattına XOR eklemek,
> Vivado'nun onu SRL'ye (shift register LUT) dönüştürmesini de engeller — böylece her bit gerçekten
> ayrı bir FF olur. Bunlar Faz 2'de VHDL'de açıklanacak.

### 5.3 Deney kampanyası (sıralı)

| # | Deney | Amaç | Ana çıktı |
|---|---|---|---|
| D1 | Hatasız, TMR kapalı/açık | Fonksiyonel doğruluk | FPGA = Python bit-exact |
| D2 | Tekil, deterministik enjeksiyon (seçilen yazmaç/bit/an) | Analitik modeli doğrulamak | e[n] grafiği: analitik vs model vs RTL vs kart |
| D3 | Tam tarama: her yazmaç × her bit, tek kopyada | Kritiklik haritası, M (%100 beklenir) | Isı haritası (yazmaç × bit → hata enerjisi / bit hatası) |
| D4 | Bağımsız Poisson, oran taraması λ | TMR'nin güvenilirlik kazancı | Log-log: çıkış hata oranı vs λ (eğim 1 vs 2) |
| D5 | Katsayı SEU + onarım | Süreğen hata ve onarım | Uyuşmazlık sayacı, onarım öncesi/sonrası |
| D6 | Sistem düzeyi: SDR'den gelen gerçek IQ ile D3/D4 | Uçtan uca etki | BER / paket hatası: korumasız vs TMR |
| D7 (bahar) | Ortak mod, iki kopya aynı bit, oylayıcı | TMR'nin sınırları | "TMR neden yetmez" bölümü |

**Bir deneyden iki sonuç:** TMR'li tasarımda A kopyasına enjekte edilen hata için A'nın **ham çıkışı**
= korumasız tasarımın çıkışı, oylayıcı çıkışı = korumalı tasarımın çıkışı. Yani aynı koşu, aynı girdi
ve aynı hata ile iki tasarımı aynı anda karşılaştırırsınız. (Kaynak/Fmax karşılaştırması için ise
TMR'siz tasarım ayrıca sentezlenir.)
