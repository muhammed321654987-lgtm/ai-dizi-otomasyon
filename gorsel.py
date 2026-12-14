import json
import os
import random
import time
import urllib.parse

import requests
from google import genai
from google.genai import types

STIL = (
    "dark cinematic horror illustration, moody dramatic lighting, deep shadows, "
    "high detail, vertical composition, no text, no letters, no watermark"
)
MODELLER = ["gemini-3.5-flash-lite", "gemini-4-hydrogen"]
GORSEL_MODELLERI = ["flux", "zimage"]
BOYUTLAR = [(720, 1280), (1024, 1024)]
SAHNE_SAYISI = 8

with open("bolum.txt", encoding="utf-8") as f:
    hikaye = f.read()

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(timeout=90000),
)

KOMUT = """
Aşağıdaki kısa Türkçe hikayeyi SAHNE_SAYISI ardışık sahneye böl.

Kurallar:
- Her sahnenin "metin" alanı, hikayeden birebir kopyalanmış ardışık cümleler olsun.
  Sahnelerin metinleri sırayla birleşince hikayenin tamamı çıkmalı, hiçbir cümle atlanmasın veya değişmesin.
- "karakter" alanına, hikayenin ana kahramanını İngilizce, tek cümleyle ve görsel ayrıntılarla tarif et
  (yaş, saç, kıyafet, renk). Bu tarif her sahnede aynı kalacak.
- Her sahne için "prompt" alanına İngilizce, tek bir karede gösterilebilecek somut bir görsel yaz.
  Karakteri tekrar tarif etme, sadece ortamı, olayı ve atmosferi yaz. Resimde yazı olmasın.
- Sadece geçerli JSON döndür, şu biçimde:
{"karakter": "...", "sahneler": [{"metin": "...", "prompt": "..."}]}

HİKAYE:
__HIKAYE__
""".replace("SAHNE_SAYISI", str(SAHNE_SAYISI)).replace("__HIKAYE__", hikaye)


def sahneleri_al():
    for deneme in range(4):
        for model in MODELLER:
            try:
                print(f"{model} ile sahneler hazirlaniyor...", flush=True)
                cevap = client.models.generate_content(
                    model=model,
                    contents=KOMUT,
                    config=types.GenerateContentConfig(response_mime_type="application/json"),
                )
                veri = json.loads(cevap.text)
                if veri.get("sahneler"):
                    return veri
            except Exception as e:
                print(f"{model} hata: {str(e)[:300]}", flush=True)
        time.sleep(30 * (deneme + 1))
    raise SystemExit("Sahneler uretilemedi")


def resim_uret(prompt, n):
    anahtar = os.environ.get("POLLINATIONS_KEY", "")
    basliklar = {"Authorization": f"Bearer {anahtar}"} if anahtar else {}
    for deneme in range(3):
        for model in GORSEL_MODELLERI:
            for w, h in BOYUTLAR:
                url = (
                    "https://gen.pollinations.ai/image/"
                    + urllib.parse.quote(prompt)
                    + f"?model={model}&width={w}&height={h}"
                    + f"&seed={random.randint(1, 1000000)}&private=true"
                )
                try:
                    print(f"Sahne {n}: {model} {w}x{h} deneniyor...", flush=True)
                    r = requests.get(url, headers=basliklar, timeout=180)
                    tur = r.headers.get("content-type", "")
                    if r.status_code == 200 and tur.startswith("image/"):
                        uzanti = "png" if "png" in tur else "webp" if "webp" in tur else "jpg"
                        dosya = f"gorsel_{n}.{uzanti}"
                        with open(dosya, "wb") as f:
                            f.write(r.content)
                        print(f"Sahne {n} hazir: {dosya}", flush=True)
                        return dosya
                    print(f"HTTP {r.status_code}: {r.text[:200]}", flush=True)
                except Exception as e:
                    print(f"hata: {str(e)[:200]}", flush=True)
        time.sleep(20 * (deneme + 1))
    return None


veri = sahneleri_al()
karakter = veri.get("karakter", "")
sonuc = []
for n, sahne in enumerate(veri["sahneler"], start=1):
    prompt = f"{STIL}. {karakter}. {sahne['prompt']}"
    dosya = resim_uret(prompt, n)
    sonuc.append({"metin": sahne["metin"], "gorsel": dosya})

with open("sahneler.json", "w", encoding="utf-8") as f:
    json.dump(sonuc, f, ensure_ascii=False, indent=2)

basarili = [s for s in sonuc if s["gorsel"]]
print(f"{len(basarili)}/{len(sonuc)} gorsel uretildi", flush=True)
if not basarili:
    raise SystemExit("Hic gorsel uretilemedi")
