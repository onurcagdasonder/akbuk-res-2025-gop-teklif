import csv
import math
import os

klasor = os.path.dirname(os.path.abspath(__file__))
AYLIK_CSV = os.path.join(klasor, "akbuk_2025_aylik_ozet.csv")
EGRI_CSV = os.path.join(klasor, "akbuk_2025_guc_egrisi.csv")
SONUC_CSV = os.path.join(klasor, "akbuk_2025_sonuclar.csv")
AY_ADLARI = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def esc(metin):
    return (
        str(metin)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def svg_baslat(w, h, baslik, alt_baslik):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '<style>text { font-family: Arial, Helvetica, sans-serif; fill: #1e293b; }</style>',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff" rx="8"/>',
        f'<text x="70" y="32" font-size="18" font-weight="bold">{esc(baslik)}</text>',
        f'<text x="70" y="51" font-size="12" fill="#64748b">{esc(alt_baslik)}</text>',
    ]


def svg_kaydet(dosya_adi, satirlar):
    satirlar.append("</svg>")
    yol = os.path.join(klasor, dosya_adi)
    with open(yol, "w", encoding="utf-8") as f:
        f.write("\n".join(satirlar))
    return yol


# 1) Verileri oku
with open(AYLIK_CSV, "r", encoding="utf-8") as f:
    aylik = list(csv.DictReader(f))

with open(EGRI_CSV, "r", encoding="utf-8") as f:
    egri = [
        {
            "ws": float(r["ws100_merkez_ms"]),
            "n": int(r["saat_sayisi"]),
            "ort": float(r["ort_uretim_mwh"]),
            "mn": float(r["min_uretim_mwh"]),
            "mx": float(r["max_uretim_mwh"]),
        }
        for r in csv.DictReader(f)
    ]

with open(SONUC_CSV, "r", encoding="utf-8") as f:
    sonuc = list(csv.DictReader(f))


# 2) GRAFIK 1: Ruzgar Hizi (100m) - Uretim Guc Egrisi
pts = [r for r in egri if r["n"] >= 5] or egri
W, H = 820, 470
pl, pr, pt, pb = 70, 30, 82, 65
cw, ch = W - pl - pr, H - pt - pb
x_max = max(16.0, float(math.ceil(max(r["ws"] for r in pts))))
y_max = max(30.0, float(math.ceil(max(r["mx"] for r in pts) / 5.0) * 5))


def sx1(x):
    return pl + (x / x_max) * cw


def sy1(y):
    return pt + ch - (y / y_max) * ch


s1 = svg_baslat(
    W, H,
    "Akbük RES (2025) - Gözlemlenen Güç Eğrisi",
    "100 m rüzgar hızı (0,5 m/s aralıklar, n >= 5 saat) ile saatlik üretim aralığı",
)
# Y eksen izgarasi
for i in range(7):
    yv = y_max * i / 6.0
    yy = sy1(yv)
    s1.append(f'<line x1="{pl}" y1="{yy:.1f}" x2="{pl+cw}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
    s1.append(f'<text x="{pl-10}" y="{yy+4:.1f}" font-size="11" text-anchor="end">{yv:.0f}</text>')
# X eksen izgarasi
xv = 0.0
while xv <= x_max + 1e-6:
    xx = sx1(xv)
    s1.append(f'<line x1="{xx:.1f}" y1="{pt}" x2="{xx:.1f}" y2="{pt+ch}" stroke="#f1f5f9" stroke-width="1"/>')
    s1.append(f'<text x="{xx:.1f}" y="{pt+ch+20}" font-size="11" text-anchor="middle">{xv:.0f}</text>')
    xv += 2.0

# Min-Max bandi
poly_pts = [f"{sx1(r['ws']):.1f},{sy1(r['mx']):.1f}" for r in pts]
poly_pts += [f"{sx1(r['ws']):.1f},{sy1(r['mn']):.1f}" for r in reversed(pts)]
s1.append(f'<polygon points="{" ".join(poly_pts)}" fill="#93c5fd" opacity="0.45"/>')

# Ortalama egri
line_pts = " ".join(f"{sx1(r['ws']):.1f},{sy1(r['ort']):.1f}" for r in pts)
s1.append(f'<polyline points="{line_pts}" fill="none" stroke="#1d4ed8" stroke-width="3"/>')
for r in pts:
    s1.append(f'<circle cx="{sx1(r["ws"]):.1f}" cy="{sy1(r["ort"]):.1f}" r="3.2" fill="#1e3a8a"/>')

# Eksenler ve etiketler
s1.append(f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt+ch}" stroke="#334155" stroke-width="1.2"/>')
s1.append(f'<line x1="{pl}" y1="{pt+ch}" x2="{pl+cw}" y2="{pt+ch}" stroke="#334155" stroke-width="1.2"/>')
s1.append(f'<text x="{pl+cw/2:.1f}" y="{H-18}" font-size="12" font-weight="bold" text-anchor="middle">Rüzgar Hızı 100 m (m/s)</text>')
s1.append(f'<text x="20" y="{pt+ch/2:.1f}" font-size="12" font-weight="bold" text-anchor="middle" transform="rotate(-90 20 {pt+ch/2:.1f})">Saatlik Üretim (MWh)</text>')
# Gosterge
s1.append('<rect x="525" y="61" width="16" height="10" fill="#93c5fd" opacity="0.7"/>')
s1.append('<text x="546" y="70" font-size="11">Min–Max aralığı</text>')
s1.append('<line x1="650" y1="66" x2="672" y2="66" stroke="#1d4ed8" stroke-width="3"/>')
s1.append('<text x="678" y="70" font-size="11">Ortalama üretim</text>')
svg_kaydet("grafik_1_guc_egrisi.svg", s1)


# 3) GRAFIK 2: Aylik Uretim vs KGUP vs M3 Tahmin
W2, H2 = 880, 480
pl2, pr2, pt2, pb2 = 75, 25, 86, 60
cw2, ch2 = W2 - pl2 - pr2, H2 - pt2 - pb2
max_u = max(
    max(float(r["uretim_mwh"]), float(r["kgup_mwh"]), float(r["tahmin_mwh"]))
    for r in aylik
)
y_max2 = max(2000.0, float(math.ceil(max_u / 2000.0) * 2000))

s2 = svg_baslat(
    W2, H2,
    "Akbük RES (2025) - Aylık Üretim, KGÜP ve M3 Tahmin",
    "Toplam aylık enerji değerleri (MWh)",
)
for i in range(6):
    yv = y_max2 * i / 5.0
    yy = pt2 + ch2 - (yv / y_max2) * ch2
    s2.append(f'<line x1="{pl2}" y1="{yy:.1f}" x2="{pl2+cw2}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
    s2.append(f'<text x="{pl2-10}" y="{yy+4:.1f}" font-size="11" text-anchor="end">{yv:,.0f}</text>')

gw = cw2 / 12.0
bw = gw * 0.24
bg = gw * 0.04
renk2 = [("#1d4ed8", "uretim_mwh"), ("#16a34a", "kgup_mwh"), ("#ea580c", "tahmin_mwh")]
for idx, r in enumerate(aylik):
    gx = pl2 + idx * gw
    for k, (renk, alan) in enumerate(renk2):
        val = float(r[alan])
        bh = (val / y_max2) * ch2
        bx = gx + gw * 0.10 + k * (bw + bg)
        by = pt2 + ch2 - bh
        s2.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{renk}" rx="1"/>')
    s2.append(f'<text x="{gx+gw/2:.1f}" y="{pt2+ch2+20}" font-size="11" text-anchor="middle">{AY_ADLARI[idx]}</text>')

s2.append(f'<line x1="{pl2}" y1="{pt2}" x2="{pl2}" y2="{pt2+ch2}" stroke="#334155" stroke-width="1.2"/>')
s2.append(f'<line x1="{pl2}" y1="{pt2+ch2}" x2="{pl2+cw2}" y2="{pt2+ch2}" stroke="#334155" stroke-width="1.2"/>')
s2.append(f'<text x="20" y="{pt2+ch2/2:.1f}" font-size="12" font-weight="bold" text-anchor="middle" transform="rotate(-90 20 {pt2+ch2/2:.1f})">Enerji (MWh)</text>')
# Gosterge
for x_leg, renk, ad in [
    (490, "#1d4ed8", "Gerçek Üretim"),
    (610, "#16a34a", "KGÜP Planı"),
    (715, "#ea580c", "M3: Ridge Tahmin"),
]:
    s2.append(f'<rect x="{x_leg}" y="62" width="13" height="10" fill="{renk}"/>')
    s2.append(f'<text x="{x_leg+18}" y="71" font-size="11">{esc(ad)}</text>')
svg_kaydet("grafik_2_aylik_uretim.svg", s2)


# 4) GRAFIK 3: Aylik Gelir (Ideal vs KGUP vs M3, k=%3)
max_g = max(
    max(float(r["ideal_gelir"]), float(r["kgup_gelir_k03"]), float(r["model_gelir_k03"])) / 1e6
    for r in aylik
)
y_max3 = max(5.0, float(math.ceil(max_g / 5.0) * 5))

s3 = svg_baslat(
    W2, H2,
    "Akbük RES (2025) - Aylık Gelir Karşılaştırması (k = %3)",
    "İdeal (sıfır hata), KGÜP ve M3 Ridge net gelirleri (Milyon TL)",
)
for i in range(6):
    yv = y_max3 * i / 5.0
    yy = pt2 + ch2 - (yv / y_max3) * ch2
    s3.append(f'<line x1="{pl2}" y1="{yy:.1f}" x2="{pl2+cw2}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
    s3.append(f'<text x="{pl2-10}" y="{yy+4:.1f}" font-size="11" text-anchor="end">{yv:.0f}</text>')

renk3 = [("#64748b", "ideal_gelir"), ("#16a34a", "kgup_gelir_k03"), ("#ea580c", "model_gelir_k03")]
for idx, r in enumerate(aylik):
    gx = pl2 + idx * gw
    for k, (renk, alan) in enumerate(renk3):
        val = float(r[alan]) / 1e6
        bh = (val / y_max3) * ch2
        bx = gx + gw * 0.10 + k * (bw + bg)
        by = pt2 + ch2 - bh
        s3.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{renk}" rx="1"/>')
    s3.append(f'<text x="{gx+gw/2:.1f}" y="{pt2+ch2+20}" font-size="11" text-anchor="middle">{AY_ADLARI[idx]}</text>')

s3.append(f'<line x1="{pl2}" y1="{pt2}" x2="{pl2}" y2="{pt2+ch2}" stroke="#334155" stroke-width="1.2"/>')
s3.append(f'<line x1="{pl2}" y1="{pt2+ch2}" x2="{pl2+cw2}" y2="{pt2+ch2}" stroke="#334155" stroke-width="1.2"/>')
s3.append(f'<text x="20" y="{pt2+ch2/2:.1f}" font-size="12" font-weight="bold" text-anchor="middle" transform="rotate(-90 20 {pt2+ch2/2:.1f})">Gelir (Milyon TL)</text>')
for x_leg, renk, ad in [
    (490, "#64748b", "İdeal Gelir"),
    (595, "#16a34a", "KGÜP Net (k=%3)"),
    (715, "#ea580c", "M3 Net (k=%3)"),
]:
    s3.append(f'<rect x="{x_leg}" y="62" width="13" height="10" fill="{renk}"/>')
    s3.append(f'<text x="{x_leg+18}" y="71" font-size="11">{esc(ad)}</text>')
svg_kaydet("grafik_3_aylik_gelir.svg", s3)


# 5) GRAFIK 4: Model Hata Karsilastirmasi (MAE ve RMSE)
def hata_hesapla(alan):
    n = len(sonuc)
    abs_top = 0.0
    kare_top = 0.0
    for r in sonuc:
        e = float(r[alan]) - float(r["uretim_mwh"])
        abs_top += abs(e)
        kare_top += e * e
    return abs_top / n, math.sqrt(kare_top / n)


model_list = [
    ("KGÜP (Gerçek Plan)", "kgup_mwh"),
    ("M1: Güç Eğrisi", "tahmin_m1_egri"),
    ("M2: Yoğunluk + Yön", "tahmin_m2_yon"),
    ("M3: Ridge Regresyon", "tahmin_m3_ridge"),
]
err_data = [(ad, *hata_hesapla(alan)) for ad, alan in model_list]
W4, H4 = 820, 460
pl4, pr4, pt4, pb4 = 70, 30, 82, 65
cw4, ch4 = W4 - pl4 - pr4, H4 - pt4 - pb4
y_max4 = max(8.0, float(math.ceil(max(e[2] for e in err_data) + 0.5)))

s4 = svg_baslat(
    W4, H4,
    "Akbük RES (2025) - Tahmin Hata Karşılaştırması",
    "12-katlı çapraz doğrulama (8.760 saat) MAE ve RMSE değerleri (düşük = daha iyi)",
)
for i in range(int(y_max4) + 1):
    yy = pt4 + ch4 - (i / y_max4) * ch4
    s4.append(f'<line x1="{pl4}" y1="{yy:.1f}" x2="{pl4+cw4}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
    s4.append(f'<text x="{pl4-10}" y="{yy+4:.1f}" font-size="11" text-anchor="end">{i}</text>')

gw4 = cw4 / len(err_data)
bw4 = gw4 * 0.28
for idx, (ad, mae, rmse) in enumerate(err_data):
    gx = pl4 + idx * gw4
    x_mae = gx + gw4 * 0.19
    x_rmse = x_mae + bw4 + gw4 * 0.06
    h_mae = (mae / y_max4) * ch4
    h_rmse = (rmse / y_max4) * ch4
    y_mae = pt4 + ch4 - h_mae
    y_rmse = pt4 + ch4 - h_rmse
    s4.append(f'<rect x="{x_mae:.1f}" y="{y_mae:.1f}" width="{bw4:.1f}" height="{h_mae:.1f}" fill="#2563eb" rx="2"/>')
    s4.append(f'<text x="{x_mae+bw4/2:.1f}" y="{y_mae-6:.1f}" font-size="11" font-weight="bold" text-anchor="middle">{mae:.2f}</text>')
    s4.append(f'<rect x="{x_rmse:.1f}" y="{y_rmse:.1f}" width="{bw4:.1f}" height="{h_rmse:.1f}" fill="#dc2626" rx="2"/>')
    s4.append(f'<text x="{x_rmse+bw4/2:.1f}" y="{y_rmse-6:.1f}" font-size="11" font-weight="bold" text-anchor="middle">{rmse:.2f}</text>')
    s4.append(f'<text x="{gx+gw4/2:.1f}" y="{pt4+ch4+22}" font-size="11" font-weight="bold" text-anchor="middle">{esc(ad)}</text>')

s4.append(f'<line x1="{pl4}" y1="{pt4}" x2="{pl4}" y2="{pt4+ch4}" stroke="#334155" stroke-width="1.2"/>')
s4.append(f'<line x1="{pl4}" y1="{pt4+ch4}" x2="{pl4+cw4}" y2="{pt4+ch4}" stroke="#334155" stroke-width="1.2"/>')
s4.append(f'<text x="20" y="{pt4+ch4/2:.1f}" font-size="12" font-weight="bold" text-anchor="middle" transform="rotate(-90 20 {pt4+ch4/2:.1f})">Hata (MWh)</text>')
s4.append('<rect x="595" y="61" width="13" height="10" fill="#2563eb"/>')
s4.append('<text x="613" y="70" font-size="11">MAE (MWh)</text>')
s4.append('<rect x="690" y="61" width="13" height="10" fill="#dc2626"/>')
s4.append('<text x="708" y="70" font-size="11">RMSE (MWh)</text>')
svg_kaydet("grafik_4_model_hatalari.svg", s4)


# 6) Konsola aylik ozet tablosu ve en buyuk sapmalari yazdir
print("=" * 78)
print("AKBUK RES 2025 - AYLIK OZET VE SAPMA TABLOSU")
print("=" * 78)
print(f"{'Ay':>3s} | {'Uretim':>8s} | {'KGUP':>8s} | {'M3 Tah':>8s} | {'Ruzg':>4s} | {'PTF':>6s} | {'K_MAE':>5s} | {'M_MAE':>5s} | {'K_Bias':>6s}")
print("-" * 78)
for idx, r in enumerate(aylik):
    saat = int(r["saat"])
    u = float(r["uretim_mwh"])
    k = float(r["kgup_mwh"])
    m = float(r["tahmin_mwh"])
    k_bias = (k - u) / saat
    print(
        f"{AY_ADLARI[idx]:>3s} | {u:8.1f} | {k:8.1f} | {m:8.1f} | "
        f"{float(r['ort_ruzgar_100m']):4.2f} | {float(r['ort_ptf']):6.1f} | "
        f"{float(r['kgup_mae']):5.2f} | {float(r['model_mae']):5.2f} | {k_bias:+6.2f}"
    )

print("\n[En Yuksek Mutlak Sapma - KGUP (Ilk 5 Saat)]")
sirali_k = sorted(sonuc, key=lambda r: abs(float(r["hata_kgup"])), reverse=True)[:5]
for r in sirali_k:
    print(
        f"  {r['tarih_saat']} | Uretim {float(r['uretim_mwh']):5.2f} | "
        f"KGUP {float(r['kgup_mwh']):5.2f} | Fark {float(r['hata_kgup']):+6.2f} | "
        f"Ruzgar {float(r['wind_speed_100m_ms']):5.2f} m/s"
    )

print("\n[En Yuksek Mutlak Sapma - M3 Ridge (Ilk 5 Saat)]")
sirali_m = sorted(sonuc, key=lambda r: abs(float(r["hata_en_iyi"])), reverse=True)[:5]
for r in sirali_m:
    print(
        f"  {r['tarih_saat']} | Uretim {float(r['uretim_mwh']):5.2f} | "
        f"M3 {float(r['tahmin_m3_ridge']):5.2f} | Fark {float(r['hata_en_iyi']):+6.2f} | "
        f"Ruzgar {float(r['wind_speed_100m_ms']):5.2f} m/s"
    )

print("\n" + "=" * 78)
print("OLUSTURULAN 4 VEKTOR GRAFIK (tarayiciya cift tiklayip acabilirsin):")
print("  1. grafik_1_guc_egrisi.svg")
print("  2. grafik_2_aylik_uretim.svg")
print("  3. grafik_3_aylik_gelir.svg")
print("  4. grafik_4_model_hatalari.svg")
print("=" * 78)
