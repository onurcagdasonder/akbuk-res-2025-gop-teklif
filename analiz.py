import csv
import math
import os
from datetime import datetime

klasor = os.path.dirname(os.path.abspath(__file__))
GIRIS_DOSYASI = os.path.join(klasor, "akbuk_2025_birlesik.csv")

R_KURU = 287.05
RHO_0 = 1.225
KNOTLAR = (2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 12.0)
CEZA_ORANLARI = (0.00, 0.03, 0.06)
ANA_CEZA = 0.03


def veri_yukle(yol):
    satirlar = []
    with open(yol, "r", encoding="utf-8", newline="") as f:
        okuyucu = csv.DictReader(f)
        for s in okuyucu:
            dt = datetime.strptime(s["tarih_saat"], "%Y-%m-%d %H:%M")
            ws100 = float(s["wind_speed_100m_ms"])
            ws10 = float(s["wind_speed_10m_ms"])
            wd100 = float(s["wind_direction_100m_deg"])
            gust10 = float(s["wind_gusts_10m_ms"])
            temp_c = float(s["temperature_2m_c"])
            pres_hpa = float(s["surface_pressure_hpa"])

            rho = (pres_hpa * 100.0) / (R_KURU * (temp_c + 273.15))
            v_eff = ws100 * ((rho / RHO_0) ** (1.0 / 3.0))

            satirlar.append({
                "dt": dt,
                "tarih_saat": s["tarih_saat"],
                "ay": dt.month,
                "saat": dt.hour,
                "uretim": float(s["uretim_mwh"]),
                "kgup": float(s["kgup_mwh"]),
                "ptf": float(s["ptf_tl_mwh"]),
                "smf": float(s["smf_tl_mwh"]),
                "ws100": ws100,
                "ws10": ws10,
                "wd100": wd100,
                "wd_rad": math.radians(wd100),
                "gust10": gust10,
                "temp_c": temp_c,
                "pres_hpa": pres_hpa,
                "rho": rho,
                "v_eff": v_eff,
                "shear": ws100 - ws10,
                "gust_fark": gust10 - ws10,
            })
    return satirlar


def egri_egit(egitim, anahtar, bin_genislik=0.5, min_ornek=3):
    kutular = {}
    for r in egitim:
        b = int(r[anahtar] / bin_genislik)
        if b not in kutular:
            kutular[b] = [0.0, 0]
        kutular[b][0] += r["uretim"]
        kutular[b][1] += 1

    noktalar = []
    for b in sorted(kutular):
        toplam, adet = kutular[b]
        if adet >= min_ornek:
            noktalar.append(((b + 0.5) * bin_genislik, toplam / adet))
    if not noktalar:
        for b in sorted(kutular):
            toplam, adet = kutular[b]
            noktalar.append(((b + 0.5) * bin_genislik, toplam / adet))
    return noktalar


def egri_tahmin(noktalar, v, ust_sinir):
    if v <= noktalar[0][0]:
        val = noktalar[0][1]
    elif v >= noktalar[-1][0]:
        val = noktalar[-1][1]
    else:
        val = noktalar[-1][1]
        for i in range(len(noktalar) - 1):
            x0, y0 = noktalar[i]
            x1, y1 = noktalar[i + 1]
            if x0 <= v <= x1:
                oran = (v - x0) / (x1 - x0)
                val = y0 + oran * (y1 - y0)
                break
    return max(0.0, min(ust_sinir, val))


def yon_egit_tahmin(egitim, test, ust_sinir, bin_genislik=0.5, sektor_sayisi=8, m_yumusatma=12.0):
    genel_noktalar = egri_egit(egitim, "v_eff", bin_genislik)
    sektor_kutu = {}
    genislik_aci = 360.0 / sektor_sayisi
    yarim_aci = genislik_aci / 2.0

    for r in egitim:
        sek = int(((r["wd100"] + yarim_aci) % 360.0) // genislik_aci) % sektor_sayisi
        b = int(r["v_eff"] / bin_genislik)
        k = (sek, b)
        if k not in sektor_kutu:
            sektor_kutu[k] = [0.0, 0]
        sektor_kutu[k][0] += r["uretim"]
        sektor_kutu[k][1] += 1

    tahminler = []
    for r in test:
        g_val = egri_tahmin(genel_noktalar, r["v_eff"], ust_sinir)
        sek = int(((r["wd100"] + yarim_aci) % 360.0) // genislik_aci) % sektor_sayisi
        b = int(r["v_eff"] / bin_genislik)
        toplam, adet = sektor_kutu.get((sek, b), (0.0, 0))
        val = (toplam + m_yumusatma * g_val) / (adet + m_yumusatma)
        tahminler.append(max(0.0, min(ust_sinir, val)))
    return tahminler


def ozellik_vektoru(r):
    ve = r["v_eff"]
    wd = r["wd_rad"]
    s1, c1 = math.sin(wd), math.cos(wd)
    s2, c2 = math.sin(2.0 * wd), math.cos(2.0 * wd)
    saat_rad = 2.0 * math.pi * r["saat"] / 24.0
    vec = [1.0, ve]
    for knot in KNOTLAR:
        vec.append(ve - knot if ve > knot else 0.0)
    vec.extend([
        r["ws10"],
        r["shear"],
        r["gust_fark"],
        r["rho"] - RHO_0,
        s1, c1, s2, c2,
        ve * s1, ve * c1,
        math.sin(saat_rad), math.cos(saat_rad),
    ])
    return vec


def gauss_coz(A, b):
    n = len(b)
    M = [satir[:] + [b[i]] for i, satir in enumerate(A)]
    for i in range(n):
        pivot_satir = max(range(i, n), key=lambda r: abs(M[r][i]))
        if abs(M[pivot_satir][i]) < 1e-12:
            raise ValueError("Matris tekil, cozum bulunamadi.")
        M[i], M[pivot_satir] = M[pivot_satir], M[i]
        pivot = M[i][i]
        for k in range(i, n + 1):
            M[i][k] /= pivot
        for r in range(n):
            if r != i:
                carpan = M[r][i]
                if carpan != 0.0:
                    for k in range(i, n + 1):
                        M[r][k] -= carpan * M[i][k]
    return [M[i][n] for i in range(n)]


def ridge_egit_tahmin(egitim, test, ust_sinir, lam=5.0):
    X_tr = [ozellik_vektoru(r) for r in egitim]
    y_tr = [r["uretim"] for r in egitim]
    n = len(X_tr)
    p = len(X_tr[0])

    ort = [0.0] * p
    std = [1.0] * p
    for j in range(1, p):
        mu = sum(row[j] for row in X_tr) / n
        var = sum((row[j] - mu) ** 2 for row in X_tr) / n
        s = math.sqrt(var)
        ort[j] = mu
        std[j] = s if s > 1e-9 else 1.0

    for row in X_tr:
        for j in range(1, p):
            row[j] = (row[j] - ort[j]) / std[j]

    ATA = [[0.0] * p for _ in range(p)]
    ATy = [0.0] * p
    for row, y in zip(X_tr, y_tr):
        for i in range(p):
            xi = row[i]
            ATy[i] += xi * y
            ai = ATA[i]
            for j in range(i, p):
                ai[j] += xi * row[j]

    for i in range(p):
        for j in range(i + 1, p):
            ATA[j][i] = ATA[i][j]
        if i >= 1:
            ATA[i][i] += lam

    w = gauss_coz(ATA, ATy)

    tahminler = []
    for r in test:
        vec = ozellik_vektoru(r)
        toplam = w[0]
        for j in range(1, p):
            toplam += w[j] * ((vec[j] - ort[j]) / std[j])
        tahminler.append(max(0.0, min(ust_sinir, toplam)))
    return tahminler


def metrikler(gercek, tahmin, ust_sinir):
    n = len(gercek)
    hatalar = [p - g for g, p in zip(gercek, tahmin)]
    abs_top = sum(abs(e) for e in hatalar)
    kare_top = sum(e * e for e in hatalar)
    mae = abs_top / n
    rmse = math.sqrt(kare_top / n)
    bias = sum(hatalar) / n
    top_g = sum(gercek)
    ort_g = top_g / n
    sst = sum((g - ort_g) ** 2 for g in gercek)
    r2 = 1.0 - (kare_top / sst) if sst > 0.0 else 0.0
    wape = (abs_top / top_g * 100.0) if top_g > 0.0 else 0.0
    return {
        "mae": mae,
        "rmse": rmse,
        "nmae": mae / ust_sinir * 100.0,
        "nrmse": rmse / ust_sinir * 100.0,
        "wape": wape,
        "r2": r2,
        "bias": bias,
        "toplam": sum(tahmin),
    }


def saatlik_gelir(g, p, pr, sr, k):
    gop = p * pr
    ideal = g * pr
    fark = g - p
    if fark > 0.0:
        deng = fark * min(pr, sr) * (1.0 - k)
    elif fark < 0.0:
        deng = fark * max(pr, sr) * (1.0 + k)
    else:
        deng = 0.0
    net = gop + deng
    return gop, deng, net, ideal


def finansal_ozet(gercek, plan, ptf, smf, k):
    gop_top = deng_top = net_top = ideal_top = 0.0
    for g, p, pr, sr in zip(gercek, plan, ptf, smf):
        gop, deng, net, ideal = saatlik_gelir(g, p, pr, sr, k)
        gop_top += gop
        deng_top += deng
        net_top += net
        ideal_top += ideal
    top_g = sum(gercek)
    return {
        "gop": gop_top,
        "deng": deng_top,
        "net": net_top,
        "ideal": ideal_top,
        "kayip": ideal_top - net_top,
        "birim": net_top / top_g if top_g > 0.0 else 0.0,
    }


print("=" * 72)
print("AKBUK RES 2025 - TAHMIN MODELLERI, HATA VE GELIR ANALIZI")
print("=" * 72)

veri = veri_yukle(GIRIS_DOSYASI)
n = len(veri)
ust_sinir = max(r["kgup"] for r in veri)
gercek_tum = [r["uretim"] for r in veri]
kgup_tum = [r["kgup"] for r in veri]
ptf_tum = [r["ptf"] for r in veri]
smf_tum = [r["smf"] for r in veri]

print(f"Yuklenen saat sayisi     : {n}")
print(f"Referans ust sinir (KGUP): {ust_sinir:.2f} MWh/saat")
print("12-aylik capraz dogrulama hesaplaniyor (birkac saniye surebilir)...")

tah_m1 = [0.0] * n
tah_m2 = [0.0] * n
tah_m3 = [0.0] * n

for ay in range(1, 13):
    egitim = [r for r in veri if r["ay"] != ay]
    test_idx = [i for i, r in enumerate(veri) if r["ay"] == ay]
    test = [veri[i] for i in test_idx]

    nokta_m1 = egri_egit(egitim, "ws100")
    p1 = [egri_tahmin(nokta_m1, r["ws100"], ust_sinir) for r in test]
    p2 = yon_egit_tahmin(egitim, test, ust_sinir)
    p3 = ridge_egit_tahmin(egitim, test, ust_sinir)

    for idx, v1, v2, v3 in zip(test_idx, p1, p2, p3):
        tah_m1[idx] = v1
        tah_m2[idx] = v2
        tah_m3[idx] = v3

modeller = [
    ("KGUP (Gercek Plan)", kgup_tum),
    ("M1: Guc Egrisi (100m)", tah_m1),
    ("M2: Yogunluk + Yon", tah_m2),
    ("M3: Ridge Regresyon", tah_m3),
]

print("\n[1] 2025 YILLIK KARSILASTIRMA (12-Katli LOMO CV - 8.760 saat)")
print("-" * 72)
print(f"{'Model':23s} | {'MAE':>5s} | {'RMSE':>5s} | {'nMAE%':>5s} | {'WAPE%':>5s} | {'R2':>6s} | {'Bias':>6s}")
print("-" * 72)

sonuc_metrik = {}
for ad, tahmin in modeller:
    m = metrikler(gercek_tum, tahmin, ust_sinir)
    sonuc_metrik[ad] = m
    print(
        f"{ad:23s} | {m['mae']:5.2f} | {m['rmse']:5.2f} | {m['nmae']:5.2f} | "
        f"{m['wape']:5.1f} | {m['r2']:6.3f} | {m['bias']:+6.2f}"
    )

en_iyi_ad, en_iyi_tahmin = min(modeller[1:], key=lambda x: sonuc_metrik[x[0]]["rmse"])
print("-" * 72)
print(f"En dusuk RMSE veren tahmin modeli: {en_iyi_ad}")
print(f"Toplam Uretim: {sum(gercek_tum):,.2f} MWh | KGUP: {sum(kgup_tum):,.2f} MWh | {en_iyi_ad}: {sum(en_iyi_tahmin):,.2f} MWh")

# Q4 kronolojik kontrol (Ocak-Eylul egitim, Ekim-Aralik test)
q_egitim = [r for r in veri if r["ay"] <= 9]
q_test = [r for r in veri if r["ay"] >= 10]
q_gercek = [r["uretim"] for r in q_test]
q_kgup = [r["kgup"] for r in q_test]
q_m1_nokta = egri_egit(q_egitim, "ws100")
q_m1 = [egri_tahmin(q_m1_nokta, r["ws100"], ust_sinir) for r in q_test]
q_m2 = yon_egit_tahmin(q_egitim, q_test, ust_sinir)
q_m3 = ridge_egit_tahmin(q_egitim, q_test, ust_sinir)

print("\n[2] KRONOLOJIK KONTROL (Ocak-Eylul Egitim -> Ekim-Aralik Test, 2.208 saat)")
print("-" * 72)
print(f"{'Model':23s} | {'MAE':>5s} | {'RMSE':>5s} | {'nMAE%':>5s} | {'WAPE%':>5s} | {'R2':>6s} | {'Bias':>6s}")
print("-" * 72)
for ad, tah in [
    ("KGUP (Q4 Gercek Plan)", q_kgup),
    ("M1: Guc Egrisi (Q4)", q_m1),
    ("M2: Yogunluk + Yon (Q4)", q_m2),
    ("M3: Ridge Regresyon(Q4)", q_m3),
]:
    m = metrikler(q_gercek, tah, ust_sinir)
    print(
        f"{ad:23s} | {m['mae']:5.2f} | {m['rmse']:5.2f} | {m['nmae']:5.2f} | "
        f"{m['wape']:5.1f} | {m['r2']:6.3f} | {m['bias']:+6.2f}"
    )

# Finansal analiz
print("\n[3] GELIR VE DENGESIZLIK ANALIZI (Milyon TL - DUY Tarzi Formul)")
print("NOT: Ceza katsayisi (k) parametre olarak degistirilebilir (varsayilan %3).")
for k in CEZA_ORANLARI:
    print("-" * 72)
    print(f"Ceza katsayisi k = %{k*100:.0f}:")
    fk = finansal_ozet(gercek_tum, kgup_tum, ptf_tum, smf_tum, k)
    fm = finansal_ozet(gercek_tum, en_iyi_tahmin, ptf_tum, smf_tum, k)
    print(f"  Ideal (sifir hata)   : {fk['ideal']/1e6:7.2f} M TL")
    print(
        f"  KGUP (gercek plan)   : Net {fk['net']/1e6:7.2f} M TL | "
        f"Kayip {fk['kayip']/1e6:5.2f} M TL | Birim {fk['birim']:,.1f} TL/MWh"
    )
    print(
        f"  {en_iyi_ad:21s}: Net {fm['net']/1e6:7.2f} M TL | "
        f"Kayip {fm['kayip']/1e6:5.2f} M TL | Birim {fm['birim']:,.1f} TL/MWh"
    )
    print(f"  Fark (Model - KGUP)  : {(fm['net'] - fk['net'])/1e6:+7.2f} M TL")

# 1) Saatlik sonuclar CSV
sonuc_yolu = os.path.join(klasor, "akbuk_2025_sonuclar.csv")
with open(sonuc_yolu, "w", encoding="utf-8", newline="") as f:
    y = csv.writer(f)
    y.writerow([
        "tarih_saat", "uretim_mwh", "kgup_mwh",
        "tahmin_m1_egri", "tahmin_m2_yon", "tahmin_m3_ridge",
        "hata_kgup", "hata_en_iyi", "ptf_tl_mwh", "smf_tl_mwh",
        "wind_speed_100m_ms", "wind_direction_100m_deg", "hava_yogunlugu_kg_m3",
        "kgup_net_gelir_k03", "model_net_gelir_k03", "ideal_gelir_tl",
    ])
    for r, m1, m2, m3, best in zip(veri, tah_m1, tah_m2, tah_m3, en_iyi_tahmin):
        _, _, net_k, ideal = saatlik_gelir(r["uretim"], r["kgup"], r["ptf"], r["smf"], ANA_CEZA)
        _, _, net_m, _ = saatlik_gelir(r["uretim"], best, r["ptf"], r["smf"], ANA_CEZA)
        y.writerow([
            r["tarih_saat"],
            f"{r['uretim']:.4f}", f"{r['kgup']:.4f}",
            f"{m1:.4f}", f"{m2:.4f}", f"{m3:.4f}",
            f"{r['kgup'] - r['uretim']:.4f}", f"{best - r['uretim']:.4f}",
            f"{r['ptf']:.2f}", f"{r['smf']:.2f}",
            f"{r['ws100']:.2f}", f"{r['wd100']:.1f}", f"{r['rho']:.4f}",
            f"{net_k:.2f}", f"{net_m:.2f}", f"{ideal:.2f}",
        ])

# 2) Aylik ozet CSV
aylik_yolu = os.path.join(klasor, "akbuk_2025_aylik_ozet.csv")
with open(aylik_yolu, "w", encoding="utf-8", newline="") as f:
    y = csv.writer(f)
    y.writerow([
        "ay", "saat", "uretim_mwh", "kgup_mwh", "tahmin_mwh",
        "ort_ruzgar_100m", "ort_ptf", "ort_smf",
        "kgup_mae", "model_mae",
        "kgup_gelir_k03", "model_gelir_k03", "ideal_gelir",
    ])
    for ay in range(1, 13):
        ind = [i for i, r in enumerate(veri) if r["ay"] == ay]
        g_ay = [gercek_tum[i] for i in ind]
        k_ay = [kgup_tum[i] for i in ind]
        m_ay = [en_iyi_tahmin[i] for i in ind]
        p_ay = [ptf_tum[i] for i in ind]
        s_ay = [smf_tum[i] for i in ind]
        ws_ay = [veri[i]["ws100"] for i in ind]
        fk = finansal_ozet(g_ay, k_ay, p_ay, s_ay, ANA_CEZA)
        fm = finansal_ozet(g_ay, m_ay, p_ay, s_ay, ANA_CEZA)
        k_mae = sum(abs(a - b) for a, b in zip(k_ay, g_ay)) / len(ind)
        m_mae = sum(abs(a - b) for a, b in zip(m_ay, g_ay)) / len(ind)
        y.writerow([
            ay, len(ind),
            f"{sum(g_ay):.2f}", f"{sum(k_ay):.2f}", f"{sum(m_ay):.2f}",
            f"{sum(ws_ay)/len(ind):.2f}",
            f"{sum(p_ay)/len(ind):.2f}", f"{sum(s_ay)/len(ind):.2f}",
            f"{k_mae:.2f}", f"{m_mae:.2f}",
            f"{fk['net']:.2f}", f"{fm['net']:.2f}", f"{fk['ideal']:.2f}",
        ])

# 3) Gozlemlenen guc egrisi CSV (0.5 m/s araliklarla)
egri_yolu = os.path.join(klasor, "akbuk_2025_guc_egrisi.csv")
kutular = {}
for r in veri:
    b = int(r["ws100"] / 0.5)
    kutular.setdefault(b, []).append(r["uretim"])

with open(egri_yolu, "w", encoding="utf-8", newline="") as f:
    y = csv.writer(f)
    y.writerow(["ws100_merkez_ms", "saat_sayisi", "ort_uretim_mwh", "min_uretim_mwh", "max_uretim_mwh"])
    for b in sorted(kutular):
        deger = kutular[b]
        y.writerow([
            f"{(b + 0.5) * 0.5:.2f}",
            len(deger),
            f"{sum(deger)/len(deger):.3f}",
            f"{min(deger):.3f}",
            f"{max(deger):.3f}",
        ])

print("\n" + "=" * 72)
print("KAYDEDILEN CIKTI DOSYALARI:")
print("  1. akbuk_2025_sonuclar.csv   (8.760 saat)")
print("  2. akbuk_2025_aylik_ozet.csv (12 ay)")
print("  3. akbuk_2025_guc_egrisi.csv (0.5 m/s ruzgar-uretim egrisi)")
print("=" * 72)
print("AKADEMIK NOT: Open-Meteo Historical Weather API gerceklesen hava")
print("(reananaliz) verisidir; gun oncesi hava tahmini degildir. Raporda")
print("bu farki belirtmek sonuclarin bilimsel guvenirligini artirir.")
print("ANALIZ TAMAMLANDI!")
