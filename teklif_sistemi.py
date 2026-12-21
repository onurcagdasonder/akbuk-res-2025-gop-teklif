import csv
import math
import os
from datetime import datetime

klasor = os.path.dirname(os.path.abspath(__file__))
GIRIS_DOSYASI = os.path.join(klasor, "akbuk_2025_sonuclar.csv")

CEZA_ORANLARI = (0.00, 0.03, 0.06)
ANA_CEZA = 0.03
LOT_ADIMI = 0.1  # MWh (GOP teklif miktari adimi varsayimi)


def veri_yukle(yol):
    satirlar = []
    with open(yol, "r", encoding="utf-8", newline="") as f:
        for s in csv.DictReader(f):
            dt = datetime.strptime(s["tarih_saat"], "%Y-%m-%d %H:%M")
            satirlar.append({
                "dt": dt,
                "tarih_saat": s["tarih_saat"],
                "tarih": s["tarih_saat"][:10],
                "ay": dt.month,
                "saat": dt.hour,
                "blok": dt.hour // 6,
                "uretim": float(s["uretim_mwh"]),
                "kgup": float(s["kgup_mwh"]),
                "m1": float(s["tahmin_m1_egri"]),
                "m2": float(s["tahmin_m2_yon"]),
                "m3": float(s["tahmin_m3_ridge"]),
                "ptf": float(s["ptf_tl_mwh"]),
                "smf": float(s["smf_tl_mwh"]),
                "ws100": float(s["wind_speed_100m_ms"]),
            })
    return satirlar


def yuvarla_teklif(q, ust_sinir):
    if q <= 0.0:
        return 0.0
    if q >= ust_sinir:
        return ust_sinir
    return round(round(q / LOT_ADIMI) * LOT_ADIMI, 2)


def rejim_bul(val):
    if val < 4.0:
        return 0
    if val < 10.0:
        return 1
    if val < 18.0:
        return 2
    return 3


def kantil(degerler, q):
    if not degerler:
        return 0.0
    s = sorted(degerler)
    pos = (len(s) - 1) * max(0.0, min(1.0, q))
    alt = int(math.floor(pos))
    ust = int(math.ceil(pos))
    if alt == ust:
        return s[alt]
    return s[alt] + (s[ust] - s[alt]) * (pos - alt)


def birim_maliyetler(satirlar, k):
    calt = []
    cust = []
    for r in satirlar:
        pr, sr = r["ptf"], r["smf"]
        calt.append(pr - min(pr, sr) * (1.0 - k))
        cust.append(max(pr, sr) * (1.0 + k) - pr)
    return calt, cust


def kritik_oran(calt, cust):
    n = len(calt)
    if n == 0:
        return 0.0, 0.0, 0.5
    c_ort = sum(calt) / n
    u_ort = sum(cust) / n
    payda = c_ort + u_ort
    tau = (c_ort / payda) if payda > 0.0 else 0.5
    return c_ort, u_ort, tau


def saatlik_gelir(g, q, pr, sr, k):
    gop = q * pr
    ideal = g * pr
    fark = g - q
    if fark > 0.0:
        deng = fark * min(pr, sr) * (1.0 - k)
    elif fark < 0.0:
        deng = fark * max(pr, sr) * (1.0 + k)
    else:
        deng = 0.0
    return gop + deng, ideal


def finansal_ozet(veri, teklifler, k):
    net_top = 0.0
    ideal_top = 0.0
    uretim_top = 0.0
    abs_hata = 0.0
    kare_hata = 0.0
    for r, q in zip(veri, teklifler):
        g = r["uretim"]
        net, ideal = saatlik_gelir(g, q, r["ptf"], r["smf"], k)
        net_top += net
        ideal_top += ideal
        uretim_top += g
        e = q - g
        abs_hata += abs(e)
        kare_hata += e * e
    n = len(veri)
    return {
        "net": net_top,
        "ideal": ideal_top,
        "kayip": ideal_top - net_top,
        "birim": (net_top / uretim_top) if uretim_top > 0.0 else 0.0,
        "mae": abs_hata / n,
        "rmse": math.sqrt(kare_hata / n),
        "teklif_top": sum(teklifler),
    }


def en_iyi_agirlik(g_list, b1_list, b2_list):
    pay = 0.0
    payda = 0.0
    for g, b1, b2 in zip(g_list, b1_list, b2_list):
        d = b1 - b2
        pay += (g - b2) * d
        payda += d * d
    if payda < 1e-9:
        return 0.5
    w = pay / payda
    return max(0.0, min(1.0, w))


def kayip_hesapla_ofset(g_list, b_list, calt, cust, delta, ust_sinir):
    kayip = 0.0
    for g, b, c, u in zip(g_list, b_list, calt, cust):
        q = b + delta
        if q < 0.0:
            q = 0.0
        elif q > ust_sinir:
            q = ust_sinir
        if q < g:
            kayip += (g - q) * c
        elif q > g:
            kayip += (q - g) * u
    return kayip


def kayip_hesapla_afin(g_list, b_list, calt, cust, a, b_ofs, ust_sinir):
    kayip = 0.0
    for g, b, c, u in zip(g_list, b_list, calt, cust):
        q = a * b + b_ofs
        if q < 0.0:
            q = 0.0
        elif q > ust_sinir:
            q = ust_sinir
        if q < g:
            kayip += (g - q) * c
        elif q > g:
            kayip += (q - g) * u
    return kayip


def s1_ofset_egit(g_list, b_list, calt, cust, ust_sinir):
    en_iyi_d = 0.0
    en_iyi_k = float("inf")
    for adim in range(-10, 11):
        d = adim * 0.4
        ky = kayip_hesapla_ofset(g_list, b_list, calt, cust, d, ust_sinir)
        if ky < en_iyi_k:
            en_iyi_k = ky
            en_iyi_d = d
    merkez = en_iyi_d
    for adim in range(-3, 4):
        d = merkez + adim * 0.1
        ky = kayip_hesapla_ofset(g_list, b_list, calt, cust, d, ust_sinir)
        if ky < en_iyi_k:
            en_iyi_k = ky
            en_iyi_d = d
    return en_iyi_d


def s2_afin_egit(g_list, b_list, calt, cust, ust_sinir):
    en_iyi_a = 1.0
    en_iyi_b = 0.0
    en_iyi_k = float("inf")
    for a in (0.80, 0.90, 1.00, 1.10):
        for b_ofs in (-2.0, -1.0, 0.0, 1.0, 2.0):
            ky = kayip_hesapla_afin(g_list, b_list, calt, cust, a, b_ofs, ust_sinir)
            if ky < en_iyi_k:
                en_iyi_k = ky
                en_iyi_a = a
                en_iyi_b = b_ofs
    ma, mb = en_iyi_a, en_iyi_b
    for da in (-0.06, -0.03, 0.0, 0.03, 0.06):
        a = max(0.5, ma + da)
        for db in (-0.6, -0.3, 0.0, 0.3, 0.6):
            b_ofs = mb + db
            ky = kayip_hesapla_afin(g_list, b_list, calt, cust, a, b_ofs, ust_sinir)
            if ky < en_iyi_k:
                en_iyi_k = ky
                en_iyi_a = a
                en_iyi_b = b_ofs
    mb = en_iyi_b
    for db in (-0.2, -0.1, 0.1, 0.2):
        b_ofs = mb + db
        ky = kayip_hesapla_afin(g_list, b_list, calt, cust, en_iyi_a, b_ofs, ust_sinir)
        if ky < en_iyi_k:
            en_iyi_k = ky
            en_iyi_b = b_ofs
    return en_iyi_a, en_iyi_b


def s3_newsvendor_egit(g_list, b_list, calt, cust):
    _, _, tau = kritik_oran(calt, cust)
    genel_hata = [g - b for g, b in zip(g_list, b_list)]
    rejim_hata = {0: [], 1: [], 2: [], 3: []}
    for g, b in zip(g_list, b_list):
        rejim_hata[rejim_bul(b)].append(g - b)
    d_rejim = {}
    for reg in range(4):
        kaynak = rejim_hata[reg] if len(rejim_hata[reg]) >= 30 else genel_hata
        d_rejim[reg] = kantil(kaynak, tau)
    return tau, d_rejim


def s4_blok_newsvendor_egit(egitim, g_list, b_list, calt, cust):
    _, _, tau_g = kritik_oran(calt, cust)
    blok_calt = {0: [], 1: [], 2: [], 3: []}
    blok_cust = {0: [], 1: [], 2: [], 3: []}
    genel_hata = []
    rejim_hata = {0: [], 1: [], 2: [], 3: []}
    for r, g, b, c, u in zip(egitim, g_list, b_list, calt, cust):
        blok_calt[r["blok"]].append(c)
        blok_cust[r["blok"]].append(u)
        e = g - b
        genel_hata.append(e)
        rejim_hata[rejim_bul(b)].append(e)

    tau_blok = {}
    for blk in range(4):
        n_b = len(blok_calt[blk])
        if n_b >= 20:
            _, _, tb = kritik_oran(blok_calt[blk], blok_cust[blk])
            tau_blok[blk] = (n_b * tb + 200.0 * tau_g) / (n_b + 200.0)
        else:
            tau_blok[blk] = tau_g

    d_br = {}
    for blk in range(4):
        for reg in range(4):
            kaynak = rejim_hata[reg] if len(rejim_hata[reg]) >= 30 else genel_hata
            d_br[(blk, reg)] = kantil(kaynak, tau_blok[blk])
    return tau_blok, d_br


def baz_deger(r, tur, w_ens, w_hib):
    if tur == "M3":
        return r["m3"]
    if tur == "M_ENS":
        return w_ens * r["m3"] + (1.0 - w_ens) * r["m2"]
    if tur == "KGUP":
        return r["kgup"]
    if tur == "HIBRIT":
        ens = w_ens * r["m3"] + (1.0 - w_ens) * r["m2"]
        return w_hib * r["kgup"] + (1.0 - w_hib) * ens
    return r["m1"]


def katli_calistir(veri, k, ust_sinir, yontem="LOMO"):
    n = len(veri)
    if yontem == "LOMO":
        bolumler = [
            ([i for i in range(n) if veri[i]["ay"] != ay], [i for i in range(n) if veri[i]["ay"] == ay])
            for ay in range(1, 13)
        ]
    elif yontem == "WF":
        bolumler = [
            ([i for i in range(n) if veri[i]["ay"] < ay], [i for i in range(n) if veri[i]["ay"] == ay])
            for ay in range(2, 13)
        ]
    else:  # Q4
        bolumler = [
            ([i for i in range(n) if veri[i]["ay"] <= 9], [i for i in range(n) if veri[i]["ay"] >= 10])
        ]

    test_tum_idx = [i for _, te in bolumler for i in te]
    anahtarlar = [
        "M1_HAM", "M2_HAM", "M3_HAM",
        "M3_S1", "M3_S2", "M3_S3", "M3_S4",
        "ENS_HAM", "ENS_S1", "ENS_S2", "ENS_S3", "ENS_S4",
        "KGUP_HAM", "KGUP_S1", "KGUP_S2", "KGUP_S3", "KGUP_S4",
        "HIB_HAM", "HIB_S1", "HIB_S2", "HIB_S3", "HIB_S4",
    ]
    teklif = {ad: {} for ad in anahtarlar}
    agirlik_ens = []
    agirlik_hib = []
    tau_list = []

    for tr_idx, te_idx in bolumler:
        egitim = [veri[i] for i in tr_idx]
        test = [veri[i] for i in te_idx]
        g_tr = [r["uretim"] for r in egitim]
        calt, cust = birim_maliyetler(egitim, k)
        _, _, tau_g = kritik_oran(calt, cust)
        tau_list.append(tau_g)

        w_ens = en_iyi_agirlik(g_tr, [r["m3"] for r in egitim], [r["m2"] for r in egitim])
        ens_tr = [w_ens * r["m3"] + (1.0 - w_ens) * r["m2"] for r in egitim]
        w_hib = en_iyi_agirlik(g_tr, [r["kgup"] for r in egitim], ens_tr)
        agirlik_ens.append(w_ens)
        agirlik_hib.append(w_hib)

        # Ham tahminler (lot adimina yuvarlanmis)
        for i, r in zip(te_idx, test):
            teklif["M1_HAM"][i] = yuvarla_teklif(r["m1"], ust_sinir)
            teklif["M2_HAM"][i] = yuvarla_teklif(r["m2"], ust_sinir)
            teklif["M3_HAM"][i] = yuvarla_teklif(r["m3"], ust_sinir)
            teklif["ENS_HAM"][i] = yuvarla_teklif(baz_deger(r, "M_ENS", w_ens, w_hib), ust_sinir)
            teklif["KGUP_HAM"][i] = yuvarla_teklif(r["kgup"], ust_sinir)
            teklif["HIB_HAM"][i] = yuvarla_teklif(baz_deger(r, "HIBRIT", w_ens, w_hib), ust_sinir)

        for kod, tur in (("M3", "M3"), ("ENS", "M_ENS"), ("KGUP", "KGUP"), ("HIB", "HIBRIT")):
            b_tr = [baz_deger(r, tur, w_ens, w_hib) for r in egitim]
            d1 = s1_ofset_egit(g_tr, b_tr, calt, cust, ust_sinir)
            a2, b2 = s2_afin_egit(g_tr, b_tr, calt, cust, ust_sinir)
            _, d3 = s3_newsvendor_egit(g_tr, b_tr, calt, cust)
            _, d4 = s4_blok_newsvendor_egit(egitim, g_tr, b_tr, calt, cust)

            for i, r in zip(te_idx, test):
                bv = baz_deger(r, tur, w_ens, w_hib)
                reg = rejim_bul(bv)
                teklif[f"{kod}_S1"][i] = yuvarla_teklif(bv + d1, ust_sinir)
                teklif[f"{kod}_S2"][i] = yuvarla_teklif(a2 * bv + b2, ust_sinir)
                teklif[f"{kod}_S3"][i] = yuvarla_teklif(bv + d3[reg], ust_sinir)
                teklif[f"{kod}_S4"][i] = yuvarla_teklif(bv + d4[(r["blok"], reg)], ust_sinir)

    test_tum_idx.sort()
    veri_test = [veri[i] for i in test_tum_idx]
    ozet = {}
    diziler = {}
    for ad in anahtarlar:
        dizi = [teklif[ad][i] for i in test_tum_idx]
        diziler[ad] = dizi
        ozet[ad] = finansal_ozet(veri_test, dizi, k)

    ek = {
        "w_ens_ort": sum(agirlik_ens) / len(agirlik_ens),
        "w_hib_ort": sum(agirlik_hib) / len(agirlik_hib),
        "tau_ort": sum(tau_list) / len(tau_list),
    }
    return test_tum_idx, veri_test, diziler, ozet, ek


def en_iyi_sec(ozet, kod):
    adaylar = [f"{kod}_S1", f"{kod}_S2", f"{kod}_S3", f"{kod}_S4"]
    return max(adaylar, key=lambda ad: ozet[ad]["net"])


def strateji_kisa_ad(anahtar):
    parca = anahtar.split("_")[1]
    return {
        "HAM": "Ham",
        "S1": "S1 Ofset",
        "S2": "S2 Olcek+Ofs",
        "S3": "S3 Newsvendor",
        "S4": "S4 Blok News.",
    }.get(parca, parca)


def esc(metin):
    return str(metin).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_kaydet(dosya_adi, satirlar):
    satirlar.append("</svg>")
    yol = os.path.join(klasor, dosya_adi)
    with open(yol, "w", encoding="utf-8") as f:
        f.write("\n".join(satirlar))


def grafik_5_ciz(ozet, ens_best, kgup_best, hib_best):
    barlar = [
        ("M1: Güç Eğrisi", "(Ham)", ozet["M1_HAM"], "#94a3b8"),
        ("M3: Ridge", "(Ham)", ozet["M3_HAM"], "#ea580c"),
        ("M_Ens (Açık)", f"({strateji_kisa_ad(ens_best)})", ozet[ens_best], "#f59e0b"),
        ("KGÜP", "(Ham Plan)", ozet["KGUP_HAM"], "#16a34a"),
        ("KGÜP + Teklif", f"({strateji_kisa_ad(kgup_best)})", ozet[kgup_best], "#0d9488"),
        ("Hibrit + Teklif", f"({strateji_kisa_ad(hib_best)})", ozet[hib_best], "#7c3aed"),
    ]
    W, H = 880, 485
    pl, pr, pt, pb = 75, 30, 92, 78
    cw, ch = W - pl - pr, H - pt - pb
    max_kayip = max(b[2]["kayip"] / 1e6 for b in barlar)
    y_max = max(10.0, float(math.ceil((max_kayip + 1.5) / 2.0) * 2))

    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<style>text { font-family: Arial, Helvetica, sans-serif; fill: #1e293b; }</style>',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff" rx="8"/>',
        '<text x="75" y="32" font-size="18" font-weight="bold">Akbük RES (2025) - Teklif Stratejileri Fırsat Kaybı (k = %3)</text>',
        '<text x="75" y="52" font-size="12" fill="#64748b">İdeal gelire (206,38 M TL) göre yıllık dengesizlik + fiyat fırsat kaybı (Milyon TL, düşük = daha iyi)</text>',
        '<text x="75" y="70" font-size="11" fill="#475569">Çubuk üstü: Kayıp (M TL) / Net Gelir (M TL)  |  0,1 MWh lot adımlı, 12-katlı LOMO CV (8.760 saat)</text>',
    ]
    for i in range(int(y_max // 2) + 1):
        yv = i * 2.0
        yy = pt + ch - (yv / y_max) * ch
        s.append(f'<line x1="{pl}" y1="{yy:.1f}" x2="{pl+cw}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        s.append(f'<text x="{pl-10}" y="{yy+4:.1f}" font-size="11" text-anchor="end">{yv:.0f}</text>')

    gw = cw / len(barlar)
    bw = gw * 0.56
    for idx, (sat1, sat2, m, renk) in enumerate(barlar):
        kayip_m = m["kayip"] / 1e6
        net_m = m["net"] / 1e6
        gx = pl + idx * gw
        bx = gx + (gw - bw) / 2.0
        bh = (kayip_m / y_max) * ch
        by = pt + ch - bh
        s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{renk}" rx="3"/>')
        s.append(f'<text x="{bx+bw/2:.1f}" y="{by-18:.1f}" font-size="12" font-weight="bold" text-anchor="middle">{kayip_m:.2f} M</text>')
        s.append(f'<text x="{bx+bw/2:.1f}" y="{by-5:.1f}" font-size="10" fill="#475569" text-anchor="middle">(Net {net_m:.2f})</text>')
        s.append(f'<text x="{bx+bw/2:.1f}" y="{pt+ch+21}" font-size="11" font-weight="bold" text-anchor="middle">{esc(sat1)}</text>')
        s.append(f'<text x="{bx+bw/2:.1f}" y="{pt+ch+36}" font-size="10" fill="#475569" text-anchor="middle">{esc(sat2)}</text>')

    s.append(f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt+ch}" stroke="#334155" stroke-width="1.2"/>')
    s.append(f'<line x1="{pl}" y1="{pt+ch}" x2="{pl+cw}" y2="{pt+ch}" stroke="#334155" stroke-width="1.2"/>')
    s.append(f'<text x="22" y="{pt+ch/2:.1f}" font-size="12" font-weight="bold" text-anchor="middle" transform="rotate(-90 22 {pt+ch/2:.1f})">Fırsat Kaybı (Milyon TL)</text>')
    svg_kaydet("grafik_5_teklif_karsilastirma.svg", s)


def grafik_6_ciz(veri, diziler, ens_best, hib_best, ust_sinir):
    gunler = {}
    for i, r in enumerate(veri):
        gunler.setdefault(r["tarih"], []).append(i)

    secili_gun = None
    en_iyi_aralik = -1.0
    for tarih, idxler in sorted(gunler.items()):
        if len(idxler) != 24:
            continue
        if veri[idxler[0]]["ay"] < 10:
            continue
        ur = [veri[i]["uretim"] for i in idxler]
        if max(ur) >= 20.0 and sum(ur) >= 120.0:
            aralik = max(ur) - min(ur)
            if aralik > en_iyi_aralik:
                en_iyi_aralik = aralik
                secili_gun = tarih

    if secili_gun is None:
        for tarih, idxler in sorted(gunler.items()):
            if len(idxler) == 24:
                ur = [veri[i]["uretim"] for i in idxler]
                aralik = max(ur) - min(ur)
                if aralik > en_iyi_aralik:
                    en_iyi_aralik = aralik
                    secili_gun = tarih

    idxler = sorted(gunler[secili_gun], key=lambda i: veri[i]["saat"])
    W, H = 880, 480
    pl, pr, pt, pb = 70, 30, 92, 62
    cw, ch = W - pl - pr, H - pt - pb
    y_max = max(30.0, float(math.ceil(ust_sinir / 5.0) * 5))

    def sx(h):
        return pl + (h / 23.0) * cw

    def sy(v):
        return pt + ch - (v / y_max) * ch

    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<style>text { font-family: Arial, Helvetica, sans-serif; fill: #1e293b; }</style>',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff" rx="8"/>',
        f'<text x="70" y="32" font-size="18" font-weight="bold">Örnek 24 Saatlik GÖP Teklif Profili ({secili_gun})</text>',
        '<text x="70" y="51" font-size="12" fill="#64748b">Q4 döneminden en geniş üretim salınımlı gün: gerçek üretim, KGÜP ve optimize teklifler (0,1 MWh lot)</text>',
    ]
    for v in range(0, int(y_max) + 1, 5):
        yy = sy(v)
        s.append(f'<line x1="{pl}" y1="{yy:.1f}" x2="{pl+cw}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        s.append(f'<text x="{pl-10}" y="{yy+4:.1f}" font-size="11" text-anchor="end">{v}</text>')
    for h in range(0, 24, 2):
        xx = sx(h)
        s.append(f'<line x1="{xx:.1f}" y1="{pt}" x2="{xx:.1f}" y2="{pt+ch}" stroke="#f1f5f9" stroke-width="1"/>')
        s.append(f'<text x="{xx:.1f}" y="{pt+ch+20}" font-size="11" text-anchor="middle">{h:02d}:00</text>')

    seriler = [
        ("uretim", "#1d4ed8", 3.0, "", "Gerçek Üretim"),
        ("KGUP_HAM", "#16a34a", 2.2, "6,4", "KGÜP (Ham Plan)"),
        (ens_best, "#ea580c", 2.4, "", f"M_Ens Teklif ({strateji_kisa_ad(ens_best)})"),
        (hib_best, "#7c3aed", 2.2, "3,3", f"Hibrit Teklif ({strateji_kisa_ad(hib_best)})"),
    ]
    for kod, renk, kalin, dash, _ in seriler:
        nokta_str = []
        for i in idxler:
            val = veri[i]["uretim"] if kod == "uretim" else diziler[kod][i]
            nokta_str.append(f"{sx(veri[i]['saat']):.1f},{sy(val):.1f}")
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        s.append(f'<polyline points="{" ".join(nokta_str)}" fill="none" stroke="{renk}" stroke-width="{kalin}"{dash_attr}/>')
        if kod == "uretim":
            for i in idxler:
                s.append(f'<circle cx="{sx(veri[i]["saat"]):.1f}" cy="{sy(veri[i]["uretim"]):.1f}" r="3.0" fill="{renk}"/>')

    # Gosterge
    x_pos = (70, 215, 375, 595)
    for x0, (_, renk, kalin, dash, etiket) in zip(x_pos, seriler):
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        s.append(f'<line x1="{x0}" y1="73" x2="{x0+24}" y2="73" stroke="{renk}" stroke-width="{kalin}"{dash_attr}/>')
        s.append(f'<text x="{x0+30}" y="77" font-size="11">{esc(etiket)}</text>')

    s.append(f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt+ch}" stroke="#334155" stroke-width="1.2"/>')
    s.append(f'<line x1="{pl}" y1="{pt+ch}" x2="{pl+cw}" y2="{pt+ch}" stroke="#334155" stroke-width="1.2"/>')
    s.append(f'<text x="{pl+cw/2:.1f}" y="{H-18}" font-size="12" font-weight="bold" text-anchor="middle">Günün Saati (GMT+3)</text>')
    s.append(f'<text x="20" y="{pt+ch/2:.1f}" font-size="12" font-weight="bold" text-anchor="middle" transform="rotate(-90 20 {pt+ch/2:.1f})">Enerji / Teklif (MWh)</text>')
    svg_kaydet("grafik_6_ornek_gun_teklif.svg", s)
    return secili_gun


def tablo_yaz(baslik, ozet, k, ref_anahtar="KGUP_HAM"):
    ref_net = ozet[ref_anahtar]["net"]
    print("\n" + baslik)
    print("-" * 78)
    print(f"{'Strateji':19s} | {'Net(MTL)':>8s} | {'Kayip':>6s} | {'Birim':>7s} | {'FarkKGUP':>8s} | {'MAE':>4s} | {'RMSE':>4s}")
    print("-" * 78)
    sira = [
        ("M1 Ham (Guc Egr.)", "M1_HAM"),
        ("M2 Ham (Yog.+Yon)", "M2_HAM"),
        ("M3 Ham (Ridge)", "M3_HAM"),
        ("M3 + S1 Ofset", "M3_S1"),
        ("M3 + S2 Olcek+Ofs", "M3_S2"),
        ("M3 + S3 Newsvendor", "M3_S3"),
        ("M3 + S4 Blok News.", "M3_S4"),
        ("M_Ens Ham", "ENS_HAM"),
        ("M_Ens + S1 Ofset", "ENS_S1"),
        ("M_Ens + S2 Olc+Ofs", "ENS_S2"),
        ("M_Ens + S3 News.", "ENS_S3"),
        ("M_Ens + S4 Blok", "ENS_S4"),
        ("KGUP Ham (Plan)", "KGUP_HAM"),
        ("KGUP + S1 Ofset", "KGUP_S1"),
        ("KGUP + S2 Olc+Ofs", "KGUP_S2"),
        ("KGUP + S3 News.", "KGUP_S3"),
        ("KGUP + S4 Blok", "KGUP_S4"),
        ("Hibrit Ham", "HIB_HAM"),
        ("Hibrit + S1 Ofset", "HIB_S1"),
        ("Hibrit + S2 Olc+Ofs", "HIB_S2"),
        ("Hibrit + S3 News.", "HIB_S3"),
        ("Hibrit + S4 Blok", "HIB_S4"),
    ]
    for ad, anahtar in sira:
        m = ozet[anahtar]
        fark = (m["net"] - ref_net) / 1e6
        print(
            f"{ad:19s} | {m['net']/1e6:8.2f} | {m['kayip']/1e6:6.2f} | "
            f"{m['birim']:7.1f} | {fark:+8.2f} | {m['mae']:4.2f} | {m['rmse']:4.2f}"
        )


print("=" * 78)
print("AKBUK RES 2025 - GOP TEKLIF SISTEMI VE GELIR OPTIMIZASYONU")
print("=" * 78)
print("Hesaplaniyor (birkac saniye surebilir)...")

veri = veri_yukle(GIRIS_DOSYASI)
ust_sinir = max(r["kgup"] for r in veri)
print(f"Yuklenen saat: {len(veri)} | Ust sinir: {ust_sinir:.2f} MWh | Lot adimi: {LOT_ADIMI:.1f} MWh")

# 1) Ana ceza orani k=%3 ile detayli analiz (LOMO, WF, Q4)
calt_tum, cust_tum = birim_maliyetler(veri, ANA_CEZA)
c_alt_ort, c_ust_ort, tau_tum = kritik_oran(calt_tum, cust_tum)
print(f"\n[Ekonomik Asimetri Ozeti - k=%{ANA_CEZA*100:.0f}]")
print(f"  Ort. eksik teklif maliyeti (c_alt): {c_alt_ort:.2f} TL/MWh")
print(f"  Ort. fazla teklif maliyeti (c_ust): {c_ust_ort:.2f} TL/MWh")
print(f"  Newsvendor kritik orani (tau*)    : {tau_tum:.3f}")

_, _, diziler_ana, ozet_ana, ek_ana = katli_calistir(veri, ANA_CEZA, ust_sinir, "LOMO")
print(f"  Ort. M_Ens M3 agirligi (w_ens)    : {ek_ana['w_ens_ort']:.3f}")
print(f"  Ort. Hibrit KGUP agirligi (w_hib) : {ek_ana['w_hib_ort']:.3f}")

ens_best = en_iyi_sec(ozet_ana, "ENS")
kgup_best = en_iyi_sec(ozet_ana, "KGUP")
hib_best = en_iyi_sec(ozet_ana, "HIB")
m3_best = en_iyi_sec(ozet_ana, "M3")

ideal_m = ozet_ana["KGUP_HAM"]["ideal"] / 1e6
tablo_yaz(
    f"[1] 12-KATLI LOMO CV (8.760 saat, k=%{ANA_CEZA*100:.0f}, Ideal={ideal_m:.2f} M TL)",
    ozet_ana, ANA_CEZA
)

print("\n[En Iyi Teklif Kazanimlari - k=%3, 8.760 saat]")
print(f"  A Grubu (Acik Veri): {m3_best} vs M3_HAM   -> {(ozet_ana[m3_best]['net'] - ozet_ana['M3_HAM']['net'])/1e6:+.2f} M TL")
print(f"  A Grubu (Topluluk) : {ens_best} vs M3_HAM  -> {(ozet_ana[ens_best]['net'] - ozet_ana['M3_HAM']['net'])/1e6:+.2f} M TL")
print(f"  B Grubu (KGUP Opt.): {kgup_best} vs KGUP   -> {(ozet_ana[kgup_best]['net'] - ozet_ana['KGUP_HAM']['net'])/1e6:+.2f} M TL")
print(f"  C Grubu (Hibrit)   : {hib_best} vs KGUP    -> {(ozet_ana[hib_best]['net'] - ozet_ana['KGUP_HAM']['net'])/1e6:+.2f} M TL")

# 2) Walk-Forward (Sub-Ara) ve Q4 kronolojik dogrulama
_, v_wf, _, ozet_wf, _ = katli_calistir(veri, ANA_CEZA, ust_sinir, "WF")
_, v_q4, _, ozet_q4, _ = katli_calistir(veri, ANA_CEZA, ust_sinir, "Q4")

print(f"\n[2] KRONOLOJIK WALK-FORWARD (Sub-Ara, {len(v_wf)} saat, k=%{ANA_CEZA*100:.0f}, Ideal={ozet_wf['KGUP_HAM']['ideal']/1e6:.2f} M TL)")
print("-" * 78)
for etiket, anahtar in (
    ("M3 Ham", "M3_HAM"),
    ("M_Ens + " + strateji_kisa_ad(ens_best), ens_best),
    ("KGUP Ham", "KGUP_HAM"),
    ("KGUP + " + strateji_kisa_ad(kgup_best), kgup_best),
    ("Hibrit + " + strateji_kisa_ad(hib_best), hib_best),
):
    m = ozet_wf[anahtar]
    fark = (m["net"] - ozet_wf["KGUP_HAM"]["net"]) / 1e6
    print(f"  {etiket:24s}: Net {m['net']/1e6:7.2f} M | Kayip {m['kayip']/1e6:5.2f} M | FarkKGUP {fark:+6.2f} M")

print(f"\n[3] KRONOLOJIK Q4 TESTI (Oca-Eyl -> Eki-Ara, {len(v_q4)} saat, k=%{ANA_CEZA*100:.0f}, Ideal={ozet_q4['KGUP_HAM']['ideal']/1e6:.2f} M TL)")
print("-" * 78)
for etiket, anahtar in (
    ("M3 Ham", "M3_HAM"),
    ("M_Ens + " + strateji_kisa_ad(ens_best), ens_best),
    ("KGUP Ham", "KGUP_HAM"),
    ("KGUP + " + strateji_kisa_ad(kgup_best), kgup_best),
    ("Hibrit + " + strateji_kisa_ad(hib_best), hib_best),
):
    m = ozet_q4[anahtar]
    fark = (m["net"] - ozet_q4["KGUP_HAM"]["net"]) / 1e6
    print(f"  {etiket:24s}: Net {m['net']/1e6:7.2f} M | Kayip {m['kayip']/1e6:5.2f} M | FarkKGUP {fark:+6.2f} M")

# 3) Ceza duyarlilik ozeti (%0, %3, %6)
print("\n[4] CEZA KATSAYISI DUYARLILIGI (8.760 saat LOMO, Milyon TL)")
print("-" * 78)
print(f"{'k':>4s} | {'M3_Ham':>7s} | {'M_Ens*':>7s} | {'KGUP_H':>7s} | {'KGUP*':>7s} | {'Hibrit*':>7s} | {'tau*':>5s}")
print("-" * 78)
ozet_csv_satirlari = []
for k in CEZA_ORANLARI:
    if abs(k - ANA_CEZA) < 1e-9:
        oz_k = ozet_ana
        ek_k = ek_ana
    else:
        _, _, _, oz_k, ek_k = katli_calistir(veri, k, ust_sinir, "LOMO")
    eb = en_iyi_sec(oz_k, "ENS")
    kb = en_iyi_sec(oz_k, "KGUP")
    hb = en_iyi_sec(oz_k, "HIB")
    print(
        f"%{k*100:2.0f}  | {oz_k['M3_HAM']['net']/1e6:7.2f} | {oz_k[eb]['net']/1e6:7.2f} | "
        f"{oz_k['KGUP_HAM']['net']/1e6:7.2f} | {oz_k[kb]['net']/1e6:7.2f} | "
        f"{oz_k[hb]['net']/1e6:7.2f} | {ek_k['tau_ort']:5.3f}"
    )
    for ad, m in oz_k.items():
        ozet_csv_satirlari.append([
            f"{k:.2f}", ad, f"{m['net']:.2f}", f"{m['kayip']:.2f}",
            f"{m['birim']:.2f}", f"{m['mae']:.4f}", f"{m['rmse']:.4f}",
            f"{m['teklif_top']:.2f}",
        ])

# 4) CSV dosyalari kaydet
plan_yolu = os.path.join(klasor, "akbuk_2025_teklif_plani.csv")
with open(plan_yolu, "w", encoding="utf-8", newline="") as f:
    y = csv.writer(f)
    y.writerow([
        "tarih_saat", "uretim_mwh", "kgup_ham_mwh", "m3_ham_mwh", "m_ens_ham_mwh",
        "m_ens_teklif_mwh", "m_ens_teklif_lot",
        "kgup_teklif_mwh", "kgup_teklif_lot",
        "hibrit_teklif_mwh", "hibrit_teklif_lot",
        "ptf_tl_mwh", "smf_tl_mwh",
        "ideal_gelir_tl", "kgup_ham_gelir_tl", "kgup_teklif_gelir_tl",
        "m3_ham_gelir_tl", "m_ens_teklif_gelir_tl", "hibrit_teklif_gelir_tl",
    ])
    for i, r in enumerate(veri):
        g = r["uretim"]
        pr, sr = r["ptf"], r["smf"]
        gn_kh, ideal = saatlik_gelir(g, diziler_ana["KGUP_HAM"][i], pr, sr, ANA_CEZA)
        gn_kt, _ = saatlik_gelir(g, diziler_ana[kgup_best][i], pr, sr, ANA_CEZA)
        gn_m3, _ = saatlik_gelir(g, diziler_ana["M3_HAM"][i], pr, sr, ANA_CEZA)
        gn_et, _ = saatlik_gelir(g, diziler_ana[ens_best][i], pr, sr, ANA_CEZA)
        gn_ht, _ = saatlik_gelir(g, diziler_ana[hib_best][i], pr, sr, ANA_CEZA)
        et = diziler_ana[ens_best][i]
        kt = diziler_ana[kgup_best][i]
        ht = diziler_ana[hib_best][i]
        y.writerow([
            r["tarih_saat"], f"{g:.4f}",
            f"{diziler_ana['KGUP_HAM'][i]:.1f}",
            f"{diziler_ana['M3_HAM'][i]:.1f}",
            f"{diziler_ana['ENS_HAM'][i]:.1f}",
            f"{et:.1f}", int(round(et / LOT_ADIMI)),
            f"{kt:.1f}", int(round(kt / LOT_ADIMI)),
            f"{ht:.1f}", int(round(ht / LOT_ADIMI)),
            f"{pr:.2f}", f"{sr:.2f}",
            f"{ideal:.2f}", f"{gn_kh:.2f}", f"{gn_kt:.2f}",
            f"{gn_m3:.2f}", f"{gn_et:.2f}", f"{gn_ht:.2f}",
        ])

ozet_yolu = os.path.join(klasor, "akbuk_2025_teklif_ozet.csv")
with open(ozet_yolu, "w", encoding="utf-8", newline="") as f:
    y = csv.writer(f)
    y.writerow([
        "ceza_k", "strateji", "net_gelir_tl", "kayip_tl",
        "birim_tl_mwh", "mae_mwh", "rmse_mwh", "toplam_teklif_mwh",
    ])
    y.writerows(ozet_csv_satirlari)

# 5) 2 yeni vektor grafik ciz
grafik_5_ciz(ozet_ana, ens_best, kgup_best, hib_best)
ornek_gun = grafik_6_ciz(veri, diziler_ana, ens_best, hib_best, ust_sinir)

print("\n" + "=" * 78)
print("OLUSTURULAN YENI DOSYALAR:")
print("  1. akbuk_2025_teklif_plani.csv        (8.760 saatlik teklif cizelgesi)")
print("  2. akbuk_2025_teklif_ozet.csv         (k=%0, %3, %6 tam ozet)")
print("  3. grafik_5_teklif_karsilastirma.svg  (strateji firsat kaybi)")
print(f"  4. grafik_6_ornek_gun_teklif.svg      (ornek gun: {ornek_gun})")
print("=" * 78)
print("NOT: Walk-Forward/Q4 testinde teklif katmani yalnizca gecmis aylardan")
print("ogrenir; baz M2/M3 tahminleri ise analiz.py'nin LOMO CV ciktisidir.")
print("TEKLIF SISTEMI TAMAMLANDI!")
