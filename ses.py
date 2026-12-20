import asyncio
import base64
import json
import os
import re
import subprocess
import threading
import time

import edge_tts
from google import genai
from google.genai import types

KULLAN_GEMINI = True  # False yaparsan edge-tts kullanilir (hizli, duz)
GEMINI_SES = "Algenib"  # alternatifler: Charon, Enceladus, Fenrir
TTS_MODELLER = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
EDGE_SES = "tr-TR-AhmetNeural"  # yedek

# Tek anlatici, tek cagri: ses boyunca ayni kisi konusur, ton yavas yavas degisir.
STIL = (
    "A single human narrator telling a scary story to the audience, the same voice from start to finish. "
    "Begin calm, warm and natural, like an ordinary everyday conversation. "
    "As the strange events begin, gradually get quieter, slower and more tense. "
    "At the climax sound frightened and urgent, but stay the same person with the same voice. "
    "End by asking the audience the final question seriously and gripping."
)
SON_BOSLUK = 0.5  # videonun sonunda sessiz kuyruk (saniye)


def zaman_asimli(fonksiyon, saniye, *args):
    """Fonksiyonu ayri bir is parcaciginda calistirir; saniye icinde bitmezse TimeoutError verir."""
    sonuc = {}

    def is_():
        try:
            sonuc["v"] = fonksiyon(*args)
        except BaseException as e:
            sonuc["e"] = e

    t = threading.Thread(target=is_, daemon=True)
    t.start()
    t.join(saniye)
    if t.is_alive():
        raise TimeoutError(f"{saniye} saniyede bitmedi")
    if "e" in sonuc:
        raise sonuc["e"]
    return sonuc.get("v")


def calistir(komut, yakala=False):
    r = subprocess.run(komut, capture_output=True, text=True, timeout=240)
    if r.returncode != 0:
        print(r.stderr[-800:], flush=True)
        raise subprocess.CalledProcessError(r.returncode, komut)
    return r


def sure_olc(dosya):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", dosya],
        capture_output=True, text=True, check=True, timeout=60)
    return float(r.stdout.strip())


def gemini_ses(client, metin, dosya):
    for model in TTS_MODELLER:
        try:
            print(f"Gemini TTS: {model} deneniyor...", flush=True)
            sonuc = zaman_asimli(
                lambda: client.interactions.create(
                    model=model,
                    input=[{
                        "type": "user_input",
                        "content": [{
                            "type": "text",
                            "text": metin,
                            "annotations": [{"type": "speech_metadata", "style": STIL}],
                        }],
                    }],
                    response_format={"type": "audio"},
                    generation_config={"speech_config": [{"voice": GEMINI_SES}]},
                ),
                120,
            )
            with open(dosya, "wb") as f:
                f.write(base64.b64decode(sonuc.output_audio.data))
            return True
        except Exception as e:
            print(f"{model} hata: {str(e)[:250]}", flush=True)
    return False


def edge_ses(metin, dosya):
    print("edge-tts ile seslendiriliyor...", flush=True)
    zaman_asimli(
        lambda: asyncio.run(edge_tts.Communicate(metin, EDGE_SES, rate="-3%").save(dosya)),
        120,
    )
    return True


def sessizlikleri_bul(dosya):
    """Ses dosyasindaki ic sessizlikleri (baslangic, bitis, sure) listeler."""
    r = subprocess.run(
        ["ffmpeg", "-i", dosya, "-af", "silencedetect=noise=-35dB:d=0.12", "-f", "null", "-"],
        capture_output=True, text=True, timeout=120)
    baslar = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", r.stderr)]
    bitisler = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", r.stderr)]
    return list(zip(baslar, bitisler[:len(baslar)]))


def cumle_say(metin):
    return max(1, len([c for c in re.split(r"(?<=[.!?…])\s+", metin.strip()) if c.strip()]))


def sinirlari_bul(sahneler, toplam_sure, sessizlikler):
    """Sahne sinirlarini (bitis zamanlari) bulur: sessizliklerden, bulunamazsa harf sayisina gore."""
    harfler = [max(len(s["metin"]), 1) for s in sahneler]
    toplam_harf = sum(harfler)
    k_sayisi = len(sahneler) - 1
    beklenen = []
    kum = 0
    for h in harfler[:-1]:
        kum += h
        beklenen.append(toplam_sure * kum / toplam_harf)
    adaylar = [((b + e) / 2, e - b) for b, e in sessizlikler if b > 0.3 and e < toplam_sure - 0.3]
    if k_sayisi == 0:
        return [toplam_sure]
    if len(adaylar) < k_sayisi:
        return beklenen + [toplam_sure]
    # Dinamik programlama: beklenen konuma yakin ve uzun sessizlikleri sec (siralamayi koru)
    pencere = 0.10 * toplam_sure
    n = len(adaylar)
    INF = 1e18
    maliyet = [[INF] * n for _ in range(k_sayisi)]
    onceki = [[-1] * n for _ in range(k_sayisi)]
    for k in range(k_sayisi):
        for j in range(n):
            t, d = adaylar[j]
            c = ((t - beklenen[k]) / pencere) ** 2 - 3 * min(d, 0.6) / 0.6
            if k == 0:
                maliyet[0][j] = c
            else:
                en_iyi, en_i = INF, -1
                for i in range(j):
                    if maliyet[k - 1][i] < en_iyi:
                        en_iyi, en_i = maliyet[k - 1][i], i
                if en_i >= 0:
                    maliyet[k][j] = en_iyi + c
                    onceki[k][j] = en_i
    son_j = min(range(n), key=lambda j: maliyet[k_sayisi - 1][j])
    if maliyet[k_sayisi - 1][son_j] >= INF / 2:
        return beklenen + [toplam_sure]
    secilen = [0] * k_sayisi
    j = son_j
    for k in range(k_sayisi - 1, -1, -1):
        secilen[k] = j
        j = onceki[k][j]
    sinirlar = [adaylar[j][0] for j in secilen]
    # Kontrol: her sahne en az 0.6 saniye olmali
    onceki_t = 0.0
    for t in sinirlar + [toplam_sure]:
        if t - onceki_t < 0.6:
            return beklenen + [toplam_sure]
        onceki_t = t
    return sinirlar + [toplam_sure]


with open("sahneler.json", encoding="utf-8") as f:
    sahneler = json.load(f)
metin = " ".join(s["metin"].strip() for s in sahneler)

ham = "ham_ses.bin"
ok = False
if KULLAN_GEMINI:
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(api_version="v1beta", timeout=120000),
    )
    ok = gemini_ses(client, metin, ham)
    if not ok:
        print("Gemini sesi alinamadi, edge-tts kullaniliyor", flush=True)
if not ok:
    edge_ses(metin, ham)

# Bastaki ve sondaki sessizligi kirp
calistir(["ffmpeg", "-y", "-i", ham, "-af",
          "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
          "silenceremove=start_periods=1:start_threshold=-45dB,areverse",
          "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", "ses_kirpik.wav"])
D = sure_olc("ses_kirpik.wav")
print(f"Ses suresi: {D:.1f} saniye", flush=True)

sinirlar = sinirlari_bul(sahneler, D, sessizlikleri_bul("ses_kirpik.wav"))
onceki_t = 0.0
for i, (s, t) in enumerate(zip(sahneler, sinirlar)):
    bitis = t + (SON_BOSLUK if i == len(sahneler) - 1 else 0.0)
    s["sure"] = round(bitis - onceki_t, 3)
    s["ses_suresi"] = s["sure"]
    onceki_t = t
    print(f"Sahne {i + 1}: {s['sure']:.1f} sn", flush=True)

# Sonuna sessiz kuyruk ekle ve mp3 yap
calistir(["ffmpeg", "-y", "-i", "ses_kirpik.wav", "-af", f"apad=pad_dur={SON_BOSLUK}",
          "-c:a", "libmp3lame", "-q:a", "3", "ses.mp3"])

with open("sahneler.json", "w", encoding="utf-8") as f:
    json.dump(sahneler, f, ensure_ascii=False, indent=2)

print(f"ses.mp3 hazir, toplam {sum(s['sure'] for s in sahneler):.1f} saniye", flush=True)
os._exit(0)
