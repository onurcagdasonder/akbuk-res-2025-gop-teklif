import csv
import glob
import os
import re
from datetime import datetime, timedelta

klasor = os.path.dirname(os.path.abspath(__file__))

print("=" * 65)
print("AKBUK RES 2025 - VERI KONTROL RAPORU")
print("=" * 65)
print("Klasor:", klasor)

csv_dosyalari = sorted(glob.glob(os.path.join(klasor, "*.csv")))
print(f"Bulunan toplam CSV dosya sayisi: {len(csv_dosyalari)}")

if not csv_dosyalari:
    print("\nHATA: Bu klasorde hic .csv dosyasi bulunamadi!")
    print("Lutfen kontrol.py dosyasini 11 CSV dosyasinin oldugu klasore kaydedin.")
    raise SystemExit

print("\nKlasordeki dosyalar:")
for i, yol in enumerate(csv_dosyalari, 1):
    print(f"  {i}. {os.path.basename(yol)}")

gruplar = {
    "URETIM": [],
    "KGUP": [],
    "PTF": [],
    "SMF": [],
    "HAVA": [],
    "DIGER": [],
}

for yol in csv_dosyalari:
    ad = os.path.basename(yol).lower()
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
    else:
        gruplar["DIGER"].append(yol)


def baslik_temizle(metin):
    return metin.replace("İ", "i").replace("I", "i").lower().strip()


def dosya_oku(yol):
    icerik = None
    secilen_kodlama = None
    for kodlama in ("utf-8-sig", "utf-8", "cp1254", "iso-8859-9"):
        try:
            with open(yol, "r", encoding=kodlama, newline="") as f:
                icerik = f.read()
            secilen_kodlama = kodlama
            break
        except UnicodeDecodeError:
            continue

    if icerik is None:
        raise ValueError(f"Dosya kodlamasi okunamadi: {yol}")

    satirlar = [s for s in icerik.splitlines() if s.strip() != ""]
    if not satirlar:
        return secilen_kodlama, ",", [], [], []

    baslik_idx = 0
    ayirac = ","
    olasi_basliklar = ("tarih", "time", "date", "datetime", "tarih saat", "tarih/saat")

    for idx, satir in enumerate(satirlar[:15]):
        olasi_ayirac = ";" if satir.count(";") > satir.count(",") else ","
        hucreler = next(csv.reader([satir], delimiter=olasi_ayirac))
        temiz = [baslik_temizle(h) for h in hucreler]
        if any(h in olasi_basliklar for h in temiz):
            baslik_idx = idx
            ayirac = olasi_ayirac
            break
    else:
        ayirac = ";" if satirlar[0].count(";") > satirlar[0].count(",") else ","

    meta_satirlar = satirlar[:baslik_idx]
    okuyucu = csv.reader(satirlar[baslik_idx:], delimiter=ayirac)
    basliklar = [h.strip() for h in next(okuyucu)]
    veri_satirlari = [r for r in okuyucu if any(c.strip() for c in r)]
    return secilen_kodlama, ayirac, meta_satirlar, basliklar, veri_satirlari


def zaman_bul(basliklar, satir):
    temiz = [baslik_temizle(b) for b in basliklar]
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
    dt = None
    for fmt in formatlar:
        try:
            dt = datetime.strptime(birlesik, fmt)
            break
        except ValueError:
            continue

    if dt is not None and ek_gun:
        dt += timedelta(days=1)
    return dt


beklenen_saatler = {
    datetime(2025, 1, 1, 0, 0) + timedelta(hours=i) for i in range(8760)
}

for grup_adi in ("URETIM", "KGUP", "PTF", "SMF", "HAVA", "DIGER"):
    dosyalar = gruplar[grup_adi]
    if not dosyalar:
        if grup_adi != "DIGER":
            print(f"\n[{grup_adi}] UYARI: Bu gruba ait dosya bulunamadi!")
        continue

    print("\n" + "-" * 65)
    print(f"[{grup_adi}] - {len(dosyalar)} dosya")

    toplam_satir = 0
    bulunan_2025 = set()
    tekrar_sayisi = 0
    baska_yil = 0
    okunamayan = 0
    ilk_baslik = None
    ornek_satirlar = []
    meta_yazildi = False

    for yol in dosyalar:
        kodlama, ayirac, meta, basliklar, veriler = dosya_oku(yol)
        toplam_satir += len(veriler)

        if ilk_baslik is None:
            ilk_baslik = (kodlama, ayirac, basliklar)
        if not ornek_satirlar and veriler:
            ornek_satirlar = veriler[:2]
        if meta and not meta_yazildi:
            print("  Ust bilgi (metadata):")
            for m in meta[:2]:
                print("   ", m)
            meta_yazildi = True

        for satir in veriler:
            dt = zaman_bul(basliklar, satir)
            if dt is None:
                okunamayan += 1
            elif dt.year != 2025:
                baska_yil += 1
            else:
                if dt in bulunan_2025:
                    tekrar_sayisi += 1
                else:
                    bulunan_2025.add(dt)

    if ilk_baslik:
        print(f"  Kodlama: {ilk_baslik[0]} | Ayirac: '{ilk_baslik[1]}'")
        print("  Sutunlar:", ilk_baslik[2])
    for sira, satir in enumerate(ornek_satirlar, 1):
        print(f"  Ornek {sira}:", satir)

    print(f"  Toplam ham satir: {toplam_satir}")
    print(f"  Benzersiz 2025 saati: {len(bulunan_2025)} / 8760")
    print(f"  Tekrar eden saat (kesisim): {tekrar_sayisi}")
    if baska_yil:
        print(f"  2025 disi satir: {baska_yil}")
    if okunamayan:
        print(f"  Tarihi okunamayan satir: {okunamayan}")

    eksikler = sorted(beklenen_saatler - bulunan_2025)
    if not eksikler:
        print("  SONUC: TAMAM! 2025 yilinin 8.760 saatinin tamami eksiksiz.")
    else:
        print(f"  SONUC: {len(eksikler)} EKSIK SAAT VAR!")
        ornek_eksik = [dt.strftime("%d.%m.%Y %H:%M") for dt in eksikler[:5]]
        print("  Ilk eksik saatler:", ornek_eksik)

print("\n" + "=" * 65)
print("KONTROL BITTI.")
print("=" * 65)
