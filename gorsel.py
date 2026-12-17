import json
import os
import random
import time
import urllib.parse

import requests
from google import genai
from google.genai import types

TARZ = "avatar"  # "avatar", "blok", "3d", "cizgi" veya "oyun"

TARZLAR = {
    "avatar": (
        "3D game avatar render, chunky blocky character with a rounded-box head and simple limbs, "
        "glossy plastic material, painted-on face with big expressive eyes and mouth, "
        "colorful blocky environment, soft cinematic lighting with eerie night tones, "
        "clean polished 3D game render"
    ),
    "blok": (
        "blocky 3D game character, plastic toy-like avatar with a cube-shaped head and simple geometric body, "
        "big simple expressive face, smooth shading, world built from simple blocks and basic shapes, "
        "eerie moody lighting, dark blue and purple tones, clean game render"
    ),
    "3d": (
        "stylized 3D animated cartoon, smooth rounded shapes, big expressive eyes, "
        "exaggerated facial expressions, soft moody lighting, rich colors, simple clean background"
    ),
    "cizgi": (
        "2D cartoon illustration, bold clean outlines, flat colors, simple shapes, "
        "limited color palette, very expressive face, simple moody background"
    ),
    "oyun": (
        "stylized low-poly video game cutscene look, simple geometry, atmospheric lighting, "
        "expressive character, simple background"
    ),
}
STIL = TARZLAR[TARZ] + ", vertical composition, not photorealistic, no text, no letters, no watermark"

MODELLER = ["gemini-3.5-flash-lite", "gemini-4-hydrogen"]
GORSEL_MODELLERI = ["flux", "zimage"]
BOYUTLAR = [(720, 1280), (1024, 1024)]
SAHNE_SAYISI = 10
SEED = random.randint(1, 1000000)  # tum sahnelerde ayni seed, karakter tutarliligi icin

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
- "karakter" alanına, ana kahramanı İngilizce, çok sade ve tek cümleyle tarif et:
    cinsiyet, tek belirgin PARLAK kıyafet rengi ve tek ayırt edici özellik.
  Kıyafet rengi turuncu, sarı, kırmızı ya da turkuaz gibi parlak olsun, koyu mavi/siyah olmasın,
  çünkü sahneler karanlık ve karakter öne çıkmalı
  (örneğin: "a young man with black hair wearing a bright orange hoodie").
  Bu tarif her sahnede aynı kalacak.
- Her sahne için "prompt" alanına İngilizce, tek bir karede gösterilebilecek BASİT bir görsel yaz.
  En fazla 35 kelime olsun, tek ana karakter ve tek ana nesne olsun, karışık ya da kalabalık sahne olmasın.
  Son sahneler dahil her sahne basit kalsın. Şunları içersin:
  1) Kamera planı. Sahneler arasında FARKLI olsun: wide shot, medium shot, close-up of the face,
     over-the-shoulder shot, low angle, high angle gibi.
  2) Karakterin YÜZ İFADESİ ve duygusu, hikayede o anda ne hissediyorsa
     (örneğin: eyes wide open in terror, mouth open in a scream, frowning in suspicion, shocked).
  3) Karakterin ne yaptığı ve basit bir ortam.
  Karakteri tekrar tarif etme. Resimde yazı olmasın.
- Sadece geçerli JSON döndür, şu biçimde:
{"karakter": "...", "sahneler": [{"metin": "...", "prompt": "..."}]}

HİKAYE:
__HIKAYE__
""".replace("SAHNE_SAYISI", str(SAHNE_SAYISI)).replace("__HIKAYE__", hikaye)


def modelleri_yazdir():
    try:
        r = requests.get("https://gen.pollinations.ai/image/models", timeout=30)
        for m in r.json():
            print(
                f"MODEL: {m.get('name')} | takma adlar: {m.get('aliases')} | "
                f"sadece ucretli: {m.get('paid_only')} | fiyat: {m.get('pricing')}",
                flush=True,
            )
    except Exception as e:
        print(f"Model listesi alinamadi: {str(e)[:150]}", flush=True)
        print(f"Model listesi alinamadi: {str(e)[:150]}", flush=True)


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
                    + f"?model={model}&width={w}&height={h}&seed={SEED}&private=true"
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


modelleri_yazdir()
veri = sahneleri_al()
karakter = veri.get("karakter", "")
print(f"Karakter: {karakter}", flush=True)
sonuc = []
for n, sahne in enumerate(veri["sahneler"], start=1):
    prompt = f"{sahne['prompt']}. Main character: {karakter}. Style: {STIL}"
    dosya = resim_uret(prompt, n)
    sonuc.append({"metin": sahne["metin"], "gorsel": dosya})

with open("sahneler.json", "w", encoding="utf-8") as f:
    json.dump(sonuc, f, ensure_ascii=False, indent=2)

basarili = [s for s in sonuc if s["gorsel"]]
print(f"{len(basarili)}/{len(sonuc)} gorsel uretildi", flush=True)
if not basarili:
    raise SystemExit("Hic gorsel uretilemedi")
