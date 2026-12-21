# Akbük RES (2025) Rüzgar Üretim Tahmini, GÖP Teklif Sistemi ve Dengesizlik Analizi

Bu proje, **Ayen Enerji A.Ş. — Akbük RES** (`EIC: 40W000000000675P`) santralinin 2025 yılına ait 8.760 saatlik EPİAŞ ve Open-Meteo verilerini kullanarak, harici kütüphane gerektirmeyen **saf Python 3.12** ile tahmin, teklif optimizasyonu (`0,1 MWh` lot adımı) ve finansal dengesizlik analizi gerçekleştirir.

## Veri Kaynakları ve Tekrarlanabilirlik

Üçüncü taraf veri sağlayıcıların (EPİAŞ ve Open-Meteo) lisans ve kullanım şartlarına saygı gereği **ham kaynak CSV dosyaları bu depoda barındırılmamaktadır**. İlgili ham veriler aşağıdaki resmi kaynaklardan ücretsiz/akademik kapsamda indirilerek kodların bulunduğu klasöre eklenebilir:

- **EPİAŞ Şeffaflık Platformu** (`https://seffaflik.epias.com.tr`): Gerçek Zamanlı Üretim (4 çeyrek CSV), KGÜP (4 çeyrek CSV), PTF (CSV) ve SMF (CSV) — `01.01.2025 – 31.12.2025`.
- **Open-Meteo Historical Weather API** (`https://open-meteo.com/en/docs/historical-weather-api`, *Non-Commercial*): İstenen koordinat `37.4636°K, 27.4123°D` (API grid noktası: `37.434093°K, 27.406916°D, 398 m`, `Europe/Istanbul GMT+3`), saatlik rüzgar hızı/yönü (`10 m` ve `100 m`), hamle (`10 m`), sıcaklık (`2 m`) ve yüzey basıncı.

### Depo İçeriği
- **Kodlar:** `kontrol.py`, `birlestir.py`, `analiz.py`, `grafik_ve_ozet.py`, `teklif_sistemi.py`
- **Özet / Çıktı CSV'leri:** `akbuk_2025_birlesik.csv`, `akbuk_2025_sonuclar.csv`, `akbuk_2025_aylik_ozet.csv`, `akbuk_2025_guc_egrisi.csv`, `akbuk_2025_teklif_plani.csv`, `akbuk_2025_teklif_ozet.csv`
- **Grafikler:** `grafik_1_guc_egrisi.svg` ... `grafik_6_ornek_gun_teklif.svg`

### Çalıştırma Sırası (Python 3.12 — ek paket gerekmez)

```bash
python kontrol.py
python birlestir.py
python analiz.py
python grafik_ve_ozet.py
python teklif_sistemi.py
```

## Temel Veri Özeti (2025 — 8.760 Saat, Eksik Veri: 0)

| Değişken | Min | Ortalama | Maksimum | Toplam |
| :--- | :---: | :---: | :---: | :---: |
| Gerçekleşen Üretim (MWh) | 0,00 | 9,01 | 28,98 | 78.910,79 |
| KGÜP (MWh) | 0,00 | 8,30 | 30,00 | 72.672,60 |
| PTF (TL/MWh) | 0,00 | 2.619,81 | 3.400,00 | — |
| SMF (TL/MWh) | 0,00 | 2.525,58 | 3.400,00 | — |
| Rüzgar Hızı 100 m / 10 m (m/s) | 0,05 / 0,00 | 4,66 / 2,70 | 16,72 / 11,44 | — |
| Sıcaklık (°C) / Basınç (hPa) | -3,50 / 954,90 | 17,11 / 968,10 | 42,00 / 982,60 | — |

- `0 MWh` üretim saati: **2.875** | `PTF = 0 TL` saati: **42** | Negatif PTF: **0**

## Tahmin Modelleri Karşılaştırması (12-Katlı LOMO CV — 8.760 Saat)

| Model | MAE (MWh) | RMSE (MWh) | nMAE (%) | WAPE (%) | R² | Bias (MWh) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **KGÜP (Gerçek Plan)** | 3,20 | 4,68 | 10,68 | 35,6 | 0,753 | -0,71 |
| **M1: Güç Eğrisi (100 m)** | 5,11 | 6,77 | 17,03 | 56,7 | 0,482 | -0,01 |
| **M2: Yoğunluk + Yön Sektörü** | 4,49 | 6,11 | 14,97 | 49,9 | 0,578 | +0,17 |
| **M3: Ridge Regresyon** | 4,32 | 5,88 | 14,39 | 47,9 | 0,610 | +0,15 |

*(Kronolojik Q4 kontrolü — Oca–Eyl eğitim → Eki–Ara test, 2.208 saat: KGÜP `MAE 3,11 / RMSE 4,65 / R² 0,739`, M1 `4,63 / 6,19 / 0,539`, M2 `4,52 / 5,95 / 0,573`, M3 `4,50 / 5,96 / 0,572`.)*

## GÖP Teklif Stratejileri ve Gelir Optimizasyonu (k = %3, İdeal Gelir: 206,38 M TL)

- Ortalama eksik teklif maliyeti (`c_alt`): **351,55 TL/MWh** | Ortalama fazla teklif maliyeti (`c_ust`): **271,37 TL/MWh** | Newsvendor kritik oranı (`τ*`): **0,564**
- Ortalama topluluk ağırlıkları: `w_ens` (M3 payı) = **0,778**, `w_hib` (KGÜP payı) = **0,802**

| Strateji | Net Gelir (M TL) | Fırsat Kaybı (M TL) | Birim (TL/MWh) | KGÜP'e Göre (M TL) | MAE | RMSE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **M1 Ham (Güç Eğrisi)** | 192,92 | 13,46 | 2.444,8 | -4,39 | 5,11 | 6,77 |
| **M2 Ham (Yoğunluk + Yön)** | 194,63 | 11,74 | 2.466,5 | -2,68 | 4,49 | 6,11 |
| **M3 Ham (Ridge)** | 194,98 | 11,40 | 2.470,9 | -2,33 | 4,32 | 5,88 |
| **M_Ens Ham (M2 + M3)** | 195,00 | 11,38 | 2.471,1 | -2,32 | 4,32 | 5,86 |
| **M_Ens + S2 Ölçek+Ofset** | 195,12 | 11,25 | 2.472,7 | -2,19 | 4,11 | 5,91 |
| **KGÜP Ham (Gerçek Plan)** | 197,31 | 9,06 | 2.500,5 | 0,00 | 3,20 | 4,68 |
| **KGÜP + S4 Blok Newsvendor** | 197,42 | 8,96 | 2.501,8 | +0,11 | 3,19 | 4,72 |
| **Hibrit Ham** | 197,37 | 9,01 | 2.501,1 | +0,05 | 3,24 | 4,59 |
| **Hibrit + S2 Ölçek+Ofset** | **197,58** | **8,80** | **2.503,9** | **+0,27** | **3,06** | **4,55** |

### Kronolojik Doğrulama ve Ceza Katsayısı Duyarlılığı (Milyon TL)

- **Walk-Forward (Şub–Ara, 8.016 s, İdeal: 192,45 M TL, k=%3):** M3 Ham `181,88` (`-2,47`), M_Ens+S2 `181,86` (`-2,48`), KGÜP Ham `184,34` (`0,00`), KGÜP+S4 `184,09` (`-0,25`), Hibrit+S2 `184,33` (`-0,01`).
- **Q4 Testi (Eki–Ara, 2.208 s, İdeal: 52,62 M TL, k=%3):** M3 Ham `49,66` (`-0,72`), M_Ens+S2 `49,81` (`-0,57`), KGÜP Ham `50,38` (`0,00`), KGÜP+S4 `50,09` (`-0,29`), Hibrit+S2 **`50,40` (`+0,02`)**.
- **Ceza Duyarlılığı (8.760 s LOMO):**
  - `k = %0` (`τ* = 0,601`): M3 `197,88` | M_Ens* `197,84` | KGÜP `199,46` | KGÜP* `199,61` | Hibrit* **`199,67`**
  - `k = %3` (`τ* = 0,564`): M3 `194,98` | M_Ens* `195,12` | KGÜP `197,31` | KGÜP* `197,42` | Hibrit* **`197,58`**
  - `k = %6` (`τ* = 0,543`): M3 `192,08` | M_Ens* `192,44` | KGÜP `195,17` | KGÜP* `195,28` | Hibrit* **`195,58`**

## Grafikler

![Gözlemlenen Güç Eğrisi](grafik_1_guc_egrisi.svg)
![Aylık Üretim Karşılaştırması](grafik_2_aylik_uretim.svg)
![Aylık Gelir Karşılaştırması](grafik_3_aylik_gelir.svg)
![Model Hata Karşılaştırması](grafik_4_model_hatalari.svg)
![Teklif Stratejileri Fırsat Kaybı](grafik_5_teklif_karsilastirma.svg)
![Örnek Gün Teklif Profili](grafik_6_ornek_gun_teklif.svg)

## Sınırlılıklar ve Metodolojik Not

- Open-Meteo Historical Weather API verisi geçmişe dönük **reanaliz** verisidir; gün öncesi piyasasında işletmecinin kullandığı operasyonel hava tahmini değildir.
- Arıza, bakım ve şebeke kısıtı (*curtailment*) kayıtları açık hava verisinde yer almaz.
- Dengesizlik maliyeti, standart DUY tarzı formülasyon üzerinden `%0`, `%3` ve `%6` ceza katsayılarıyla (`k`) senaryo bazlı karşılaştırılmıştır; kesin fatura tutarları değildir.
- Walk-Forward ve Q4 kronolojik testlerinde teklif katmanı yalnızca geçmiş aylardan eğitilirken, baz M2/M3 tahminleri `analiz.py` içindeki 12-katlı LOMO çapraz doğrulamasından gelmektedir.

## Lisans, Kullanım Amacı ve Sorumluluk Reddi

Bu depo yalnızca **ticari olmayan akademik ders ödevi** amacıyla hazırlanmıştır; Ayen Enerji A.Ş., EPİAŞ veya Open-Meteo'nun resmi bir çalışması değildir. Proje kapsamındaki Python betikleri (`*.py`) ve grafikler eğitim ve akademik inceleme amacıyla serbestçe incelenebilir. Üçüncü taraf kaynaklardan türetilen tüm veriler ilgili sağlayıcıların (**EPİAŞ** ve **Open-Meteo**) kullanım şartlarına tabidir; herhangi bir hak sahibi bildirimi hâlinde ilgili dosyalar derhâl kaldırılacaktır.

## Kaynakça ve Yapay Zeka Kullanım Beyanı

- EPİAŞ (2026). *Şeffaflık Platformu — Gerçek Zamanlı Üretim, KGÜP, PTF, SMF (2025, Akbük RES, EIC: 40W000000000675P)*. https://seffaflik.epias.com.tr (Erişim: 21 Aralık 2026).
- Open-Meteo (2026). *Historical Weather API (ERA5 / ERA5-Land / ECMWF IFS, Non-Commercial)*. https://open-meteo.com/en/docs/historical-weather-api (Erişim: 21 Aralık 2026).
- **Yapay Zeka Kullanım Beyanı:** Bu çalışmada veri kontrolü, birleştirme, tahmin/teklif algoritması Python betiklerinin (`kontrol.py` – `teklif_sistemi.py`) yazılması, SVG grafik üretimi, `README.md` dokümantasyonu ve rapor yapısının düzenlenmesi aşamalarında Gemini büyük dil modelinden destek alınmıştır. Veri indirme, yerel ortamda çalıştırma, doğrulama ve nihai yorumlar öğrenci tarafından gerçekleştirilmiştir.
