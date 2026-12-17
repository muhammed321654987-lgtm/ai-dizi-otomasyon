import json
import os
import random
import time
import urllib.parse

import requests
from google import genai
from google.genai import types

STIL = (
    "Roblox-inspired 3D game render. The character is a blocky game avatar with a rounded cylinder head, "
    "rectangular torso, blocky arms and legs, glossy plastic toy material, and a simple painted-on face "
    "with dot eyes and a small mouth. The world is built from chunky plastic bricks and simple blocky shapes, "
    "with strong 3D depth, deep perspective, layered foreground, midground and background, "
    "volumetric fog, dramatic eerie lighting, sharp focus. "
    "Not a realistic human, not a smooth Pixar-style cartoon child, no detailed skin, "
    "vertical composition, no text, no letters, no watermark"
)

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
  cinsiyet, parlak bir kıyafet rengi ve tek ayırt edici özellik
  (örneğin: "a blocky avatar with black blocky hair wearing a bright orange hoodie and gray pants").
  Kıyafet rengi turuncu, sarı, kırmızı ya da turkuaz gibi parlak olsun, koyu mavi/siyah olmasın,
  çünkü sahneler karanlık ve karakter öne çıkmalı. Bu tarif her sahnede aynı kalacak.
- Her sahne için "prompt" alanına İngilizce, tek bir karede gösterilebilecek BASİT bir görsel yaz.
  En fazla 40 kelime olsun, karışık ya da kalabalık sahne olmasın. Prompt her zaman kamera planıyla başlasın.
- KAMERA KURALLARI (çok önemli):
  * Sahnelerin çoğu (en az 6'sı) UZAK ya da GENİŞ plan olsun: "extreme wide shot" veya "wide shot",
    karakter karenin sadece küçük bir kısmını kaplasın ve kameradan uzakta dursun, mekan geniş ve derin görünsün.
  * En fazla 1 sahne yakın plan (close-up) olsun. Karakterin yüzü sürekli ekranı doldurmasın.
  * 2 ya da 3 sahne karakterin GÖZÜNDEN (first-person POV) olsun: karakter karede görünmesin
    (en fazla elleri görünsün), kamera karakterin gördüğü şeye, mekana ya da tehdide baksın.
  * Diğer sahnelerde omuz üstü, yüksek açı, alçak açı gibi farklı açılar kullan.
  * Her sahnede mekanı derinlikli tarif et: ön plan, orta plan, arka plan, sis, uzayan koridor ya da yol gibi.
- Karakterin yüzü basit çizilen bir yüz olduğu için duyguyu kısaca belirt
  (örneğin: wide round eyes and a small open mouth), sadece karakter yakın ya da orta planda göründüğünde.
- Her sahne için "karakter_gorunur" alanına true ya da false yaz.
  POV sahnelerinde ve karakterin kadrajda olmadığı sahnelerde false olsun.
- Resimde yazı olmasın.
- Sadece geçerli JSON döndür, şu biçimde:
{"karakter": "...", "sahneler": [{"metin": "...", "prompt": "...", "karakter_gorunur": true}]}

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
    if sahne.get("karakter_gorunur", True):
        prompt = f"{sahne['prompt']}. Main character: {karakter}. Style: {STIL}"
    else:
        prompt = f"{sahne['prompt']}. Style: {STIL}"
    print(f"Sahne {n} tarifi: {sahne['prompt']}", flush=True)
    dosya = resim_uret(prompt, n)
    sonuc.append({"metin": sahne["metin"], "gorsel": dosya})

with open("sahneler.json", "w", encoding="utf-8") as f:
    json.dump(sonuc, f, ensure_ascii=False, indent=2)

basarili = [s for s in sonuc if s["gorsel"]]
print(f"{len(basarili)}/{len(sonuc)} gorsel uretildi", flush=True)
if not basarili:
    raise SystemExit("Hic gorsel uretilemedi")
