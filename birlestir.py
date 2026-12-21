import csv
import glob
import os
import re
from datetime import datetime, timedelta

klasor = os.path.dirname(os.path.abspath(__file__))
CIKTI_ADI = "akbuk_2025_birlesik.csv"
cikti_yolu = os.path.join(klasor, CIKTI_ADI)


def norm(metin):
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosucgiosu")
    return metin.translate(tablo).lower().strip()


def dosya_oku(yol):
    icerik = None
    for kodlama in ("utf-8-sig", "utf-8", "cp1254", "iso-8859-9"):
        try:
            with open(yol, "r", encoding=kodlama, newline="") as f:
                icerik = f.read()
            break
        except UnicodeDecodeError:
            continue

    if icerik is None:
        raise ValueError(f"Dosya okunamadi: {yol}")

    satirlar = [s for s in icerik.splitlines() if s.strip() != ""]
    olasi_basliklar = ("tarih", "time", "date", "datetime", "tarih saat", "tarih/saat")

    baslik_idx = 0
    ayirac = ","
    for idx, satir in enumerate(satirlar[:15]):
        olasi_ayirac = ";" if satir.count(";") > satir.count(",") else ","
        hucreler = next(csv.reader([satir], delimiter=olasi_ayirac))
        temiz = [norm(h) for h in hucreler]
        if any(h in olasi_basliklar for h in temiz):
            baslik_idx = idx
            ayirac = olasi_ayirac
            break
    else:
        ayirac = ";" if satirlar[0].count(";") > satirlar[0].count(",") else ","

    okuyucu = csv.reader(satirlar[baslik_idx:], delimiter=ayirac)
    basliklar = [h.strip() for h in next(okuyucu)]
    veriler = [r for r in okuyucu if any(c.strip() for c in r)]
    return basliklar, veriler


def sutun_bul(basliklar, parca):
    hedef = norm(parca)
    for i, b in enumerate(basliklar):
        if hedef in norm(b):
            return i
    raise KeyError(f"Sutun bulunamadi: '{parca}' | Mevcut sutunlar: {basliklar}")


def zaman_bul(basliklar, satir):
    temiz = [norm(b) for b in basliklar]
    tarih_idx = None
    saat_idx = None
    olasi_tarih = ("tarih", "time", "date", "datetime", "tarih saat", "tarih/saat")

    for i, b in enumerate(temiz):
        if tarih_idx is None and b in olasi_tarih:
            tarih_idx = i
        elif saat_idx is None and b in ("saat", "hour"):
            saat_idx = i

    if tarih_idx is None or tarih_idx >= len(satir):
        return None

    t_str = satir[tarih_idx].strip().replace("T", " ")
    t_str = re.sub(r"([+-]\d{2}:?\d{2}|Z)$", "", t_str).strip()
    s_str = satir[saat_idx].strip() if (saat_idx is not None and saat_idx < len(satir)) else ""

    if not t_str:
        return None

    if s_str and ":" not in t_str:
        birlesik = f"{t_str} {s_str}"
    elif s_str and ":" in t_str:
        birlesik = f"{t_str.split(' ')[0]} {s_str}"
    else:
        birlesik = t_str

    ek_gun = False
    if birlesik.endswith("24:00") or birlesik.endswith("24:00:00"):
        birlesik = re.sub(r"24:00(:00)?$", "00:00", birlesik)
        ek_gun = True

    formatlar = (
        "%d.%m.%Y %H:%M",
        "%d.%m.%Y %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%d.%m.%Y %H.%M",
    )
    for fmt in formatlar:
        try:
            dt = datetime.strptime(birlesik, fmt)
            return dt + timedelta(days=1) if ek_gun else dt
        except ValueError:
            continue
    return None


def tr_sayi(deger, kaynak_adi, supheli_liste):
    if deger is None:
        return None
    s = deger.strip()
    if s == "" or s == "-":
        return None
    if "," in s:
        s_temiz = s.replace(".", "").replace(",", ".")
    else:
        if "." in s:
            supheli_liste.append((kaynak_adi, s))
        s_temiz = s
    return float(s_temiz)


def en_sayi(deger):
    if deger is None:
        return None
    s = deger.strip()
    if s == "" or s.lower() in ("nan", "null", "none"):
        return None
    return float(s)


def hucre(satir, idx):
    return satir[idx] if idx < len(satir) else None


# Ayni klasordeki ham CSV dosyalarini topla (uretilen ciktiyi haric tut)
csv_dosyalari = sorted(
    yol for yol in glob.glob(os.path.join(klasor, "*.csv"))
    if os.path.basename(yol).lower() != CIKTI_ADI.lower()
    and not os.path.basename(yol).lower().startswith("akbuk_2025_")
)

gruplar = {"URETIM": [], "KGUP": [], "PTF": [], "SMF": [], "HAVA": []}
for yol in csv_dosyalari:
    ad = norm(os.path.basename(yol))
    if "kgup" in ad or "kesinlesmis" in ad or "plan" in ad:
        gruplar["KGUP"].append(yol)
    elif "gercek" in ad or "uretim" in ad:
        gruplar["URETIM"].append(yol)
    elif "ptf" in ad or "piyasa_takas" in ad:
        gruplar["PTF"].append(yol)
    elif "smf" in ad or "sistem_marjinal" in ad:
        gruplar["SMF"].append(yol)
    elif "open-meteo" in ad or "hava" in ad or "weather" in ad:
        gruplar["HAVA"].append(yol)

for ad, liste in gruplar.items():
    if not liste:
        raise FileNotFoundError(f"'{ad}' grubu icin CSV dosyasi bulunamadi!")

supheli_sayilar = []
celiskiler = {"URETIM": 0, "KGUP": 0, "PTF": 0, "SMF": 0, "HAVA": 0}
farkli_yakit = {"URETIM": 0, "KGUP": 0}

# 1) URETIM
uretim_map = {}
for yol in gruplar["URETIM"]:
    baslik, satirlar = dosya_oku(yol)
    i_ruzgar = sutun_bul(baslik, "ruzgar")
    i_toplam = sutun_bul(baslik, "toplam")
    for s in satirlar:
        dt = zaman_bul(baslik, s)
        if dt is None or dt.year != 2025:
            continue
        ruzgar = tr_sayi(hucre(s, i_ruzgar), "URETIM_RUZGAR", supheli_sayilar)
        toplam = tr_sayi(hucre(s, i_toplam), "URETIM_TOPLAM", supheli_sayilar)
        if ruzgar is not None and toplam is not None and abs(ruzgar - toplam) > 1e-6:
            farkli_yakit["URETIM"] += 1
        yeni = (ruzgar, toplam)
        if dt in uretim_map:
            if uretim_map[dt] != yeni:
                celiskiler["URETIM"] += 1
        else:
            uretim_map[dt] = yeni

# 2) KGUP
kgup_map = {}
for yol in gruplar["KGUP"]:
    baslik, satirlar = dosya_oku(yol)
    i_ruzgar = sutun_bul(baslik, "ruzgar")
    i_toplam = sutun_bul(baslik, "toplam")
    for s in satirlar:
        dt = zaman_bul(baslik, s)
        if dt is None or dt.year != 2025:
            continue
        ruzgar = tr_sayi(hucre(s, i_ruzgar), "KGUP_RUZGAR", supheli_sayilar)
        toplam = tr_sayi(hucre(s, i_toplam), "KGUP_TOPLAM", supheli_sayilar)
        if ruzgar is not None and toplam is not None and abs(ruzgar - toplam) > 1e-6:
            farkli_yakit["KGUP"] += 1
        yeni = (ruzgar, toplam)
        if dt in kgup_map:
            if kgup_map[dt] != yeni:
                celiskiler["KGUP"] += 1
        else:
            kgup_map[dt] = yeni

# 3) PTF
ptf_map = {}
for yol in gruplar["PTF"]:
    baslik, satirlar = dosya_oku(yol)
    i_tl = sutun_bul(baslik, "ptf (tl")
    i_usd = sutun_bul(baslik, "ptf (usd")
    i_eur = sutun_bul(baslik, "ptf (eur")
    for s in satirlar:
        dt = zaman_bul(baslik, s)
        if dt is None or dt.year != 2025:
            continue
        yeni = (
            tr_sayi(hucre(s, i_tl), "PTF_TL", supheli_sayilar),
            tr_sayi(hucre(s, i_usd), "PTF_USD", supheli_sayilar),
            tr_sayi(hucre(s, i_eur), "PTF_EUR", supheli_sayilar),
        )
        if dt in ptf_map:
            if ptf_map[dt] != yeni:
                celiskiler["PTF"] += 1
        else:
            ptf_map[dt] = yeni

# 4) SMF
smf_map = {}
for yol in gruplar["SMF"]:
    baslik, satirlar = dosya_oku(yol)
    i_tl = sutun_bul(baslik, "smf (tl")
    for s in satirlar:
        dt = zaman_bul(baslik, s)
        if dt is None or dt.year != 2025:
            continue
        yeni = tr_sayi(hucre(s, i_tl), "SMF_TL", supheli_sayilar)
        if dt in smf_map:
            if smf_map[dt] != yeni:
                celiskiler["SMF"] += 1
        else:
            smf_map[dt] = yeni

# 5) HAVA (Open-Meteo)
hava_map = {}
for yol in gruplar["HAVA"]:
    baslik, satirlar = dosya_oku(yol)
    i_temp = sutun_bul(baslik, "temperature_2m")
    i_ws100 = sutun_bul(baslik, "wind_speed_100m")
    i_ws10 = sutun_bul(baslik, "wind_speed_10m")
    i_wd100 = sutun_bul(baslik, "wind_direction_100m")
    i_wd10 = sutun_bul(baslik, "wind_direction_10m")
    i_pres = sutun_bul(baslik, "surface_pressure")
    i_gust = sutun_bul(baslik, "wind_gusts_10m")
    for s in satirlar:
        dt = zaman_bul(baslik, s)
        if dt is None or dt.year != 2025:
            continue
        yeni = (
            en_sayi(hucre(s, i_ws100)),
            en_sayi(hucre(s, i_ws10)),
            en_sayi(hucre(s, i_wd100)),
            en_sayi(hucre(s, i_wd10)),
            en_sayi(hucre(s, i_gust)),
            en_sayi(hucre(s, i_temp)),
            en_sayi(hucre(s, i_pres)),
        )
        if dt in hava_map:
            if hava_map[dt] != yeni:
                celiskiler["HAVA"] += 1
        else:
            hava_map[dt] = yeni

# Birlestir ve yaz
saatler = [datetime(2025, 1, 1, 0, 0) + timedelta(hours=i) for i in range(8760)]
sutun_adlari = [
    "tarih_saat",
    "uretim_mwh",
    "kgup_mwh",
    "ptf_tl_mwh",
    "ptf_usd_mwh",
    "ptf_eur_mwh",
    "smf_tl_mwh",
    "wind_speed_100m_ms",
    "wind_speed_10m_ms",
    "wind_direction_100m_deg",
    "wind_direction_10m_deg",
    "wind_gusts_10m_ms",
    "temperature_2m_c",
    "surface_pressure_hpa",
]

bos_sayim = {ad: 0 for ad in sutun_adlari[1:]}
degerler = {ad: [] for ad in sutun_adlari[1:]}


def fmt(v):
    return "" if v is None else repr(v)


with open(cikti_yolu, "w", encoding="utf-8", newline="") as f:
    yazici = csv.writer(f, delimiter=",")
    yazici.writerow(sutun_adlari)

    for dt in saatler:
        u = uretim_map.get(dt, (None, None))[0]
        k = kgup_map.get(dt, (None, None))[0]
        p_tl, p_usd, p_eur = ptf_map.get(dt, (None, None, None))
        sm = smf_map.get(dt, None)
        ws100, ws10, wd100, wd10, gust, temp, pres = hava_map.get(
            dt, (None, None, None, None, None, None, None)
        )

        satir_verisi = [u, k, p_tl, p_usd, p_eur, sm, ws100, ws10, wd100, wd10, gust, temp, pres]
        for ad, val in zip(sutun_adlari[1:], satir_verisi):
            if val is None:
                bos_sayim[ad] += 1
            else:
                degerler[ad].append(val)

        yazici.writerow([dt.strftime("%Y-%m-%d %H:%M")] + [fmt(v) for v in satir_verisi])

print("=" * 65)
print("AKBUK RES 2025 - BIRLESTIRME VE OZET RAPORU")
print("=" * 65)
print(f"Olusturulan dosya : {CIKTI_ADI}")
print(f"Toplam satir      : {len(saatler)} (baslik haric)")

print("\n[1] Kesisim / Celiski Kontrolu (0 olmali):")
for ad, sayi in celiskiler.items():
    print(f"  {ad:7s}: {sayi}")

print("\n[2] Ruzgar != Toplam Kontrolu (0 olmali):")
for ad, sayi in farkli_yakit.items():
    print(f"  {ad:7s}: {sayi}")

print("\n[3] EPIAS Virgulsiz Nokta Uyarisi (0 olmali):")
print(f"  Supheli sayi adedi: {len(supheli_sayilar)}")
if supheli_sayilar:
    print("  Ilk ornekler:", supheli_sayilar[:10])

print("\n[4] Eksik (Bos) Hucre Sayisi:")
toplam_bos = sum(bos_sayim.values())
if toplam_bos == 0:
    print("  MUKEMMEL! Hicbir sutunda eksik/bos hucre yok.")
else:
    for ad, sayi in bos_sayim.items():
        if sayi:
            print(f"  {ad}: {sayi}")


def ozet_satir(baslik, anahtar, toplam_goster=False):
    veri = degerler[anahtar]
    if not veri:
        print(f"  {baslik}: VERI YOK")
        return
    mn, mx = min(veri), max(veri)
    ort = sum(veri) / len(veri)
    ek = f" | Toplam: {sum(veri):,.2f}" if toplam_goster else ""
    print(f"  {baslik:22s}: Min {mn:,.2f} | Ort {ort:,.2f} | Max {mx:,.2f}{ek}")


print("\n[5] 2025 Yillik Ozet Istatistikler:")
ozet_satir("Uretim (MWh)", "uretim_mwh", toplam_goster=True)
ozet_satir("KGUP (MWh)", "kgup_mwh", toplam_goster=True)
ozet_satir("PTF (TL/MWh)", "ptf_tl_mwh")
ozet_satir("SMF (TL/MWh)", "smf_tl_mwh")
ozet_satir("Ruzgar 100m (m/s)", "wind_speed_100m_ms")
ozet_satir("Ruzgar 10m (m/s)", "wind_speed_10m_ms")
ozet_satir("Sicaklik (C)", "temperature_2m_c")
ozet_satir("Basinc (hPa)", "surface_pressure_hpa")

sifir_uretim = sum(1 for v in degerler["uretim_mwh"] if v == 0)
neg_ptf = sum(1 for v in degerler["ptf_tl_mwh"] if v < 0)
sifir_ptf = sum(1 for v in degerler["ptf_tl_mwh"] if v == 0)
print(f"\n  Uretimin 0 MWh oldugu saat : {sifir_uretim}")
print(f"  PTF == 0 / < 0 saat        : {sifir_ptf} / {neg_ptf}")

print("\n" + "=" * 65)
print("BIRLESTIRME TAMAMLANDI!")
print("=" * 65)
