import json
import os
import random
import time
import urllib.parse

import requests
from google import genai
from google.genai import types

# ---------- SABIT STIL (her resimde ayni) ----------
STIL_BAS = (
    "Roblox game screenshot, 3D render with the Roblox engine look: smooth plastic parts, flat bright materials, "
    "simple low-detail textures, clean edges, soft even lighting, no depth of field, no photography, "
    "not LEGO, no studs, not a toy photo, not Pixar-style."
)
STIL_SON = (
    "The whole environment, including all furniture and props, is built from simple blocky Roblox parts. "
    "No fog. Vertical composition, no text, no letters, no watermark."
)
KARAKTER_BAZ = (
    "a classic blocky Roblox-style avatar (round cylinder head, rectangular torso, rectangular arms and legs)"
)

MODELLER = ["gemini-3.5-flash-lite", "gemini-4-hydrogen"]
GORSEL_MODELLERI = ["flux", "zimage"]
BOYUTLAR = [(720, 1280), (1024, 1024)]
SAHNE_SAYISI = 10
SEED = random.randint(1, 1000000)  # tum sahnelerde ayni seed, karakter tutarliligi icin

# Kamera plani KOD tarafindan sabitlenir. Sirayla kullanilir.
# (aciklama Turkce, resim komutuna eklenen Ingilizce metin, karakter gorunur mu)
PLANLAR = [
    ("çok geniş plan, karakter çok küçük ve uzakta",
     "Extreme wide shot, the tiny avatar barely visible far from the camera", True),
    ("geniş plan, karakter küçük ve uzakta",
     "Wide shot, full location visible, the small avatar far from the camera", True),
    ("karakterin gözünden (POV), karakter görünmez",
     "First-person POV shot through the character's eyes, no character visible", False),
    ("çok geniş plan, karakter çok küçük ve uzakta",
     "Extreme wide shot, the tiny avatar barely visible far from the camera", True),
    ("uzaktan omuz üstü plan, karakter arkadan görünür",
     "Over-the-shoulder shot from far behind the small avatar, seen from behind, looking at the scene ahead", True),
    ("karakterin gözünden (POV), karakter görünmez",
     "First-person POV shot through the character's eyes, no character visible", False),
    ("yüksek açıdan geniş plan, karakter küçük",
     "High angle wide shot looking down at the small avatar in the large space", True),
    ("alçak açıdan geniş plan, mekan devasa, karakter küçük ve uzakta",
     "Low angle wide shot, the location looks huge, the small avatar far away", True),
    ("orta plan, karakter yan ya da arkadan görünür (yüzü kameraya dönük değil)",
     "Medium shot of the avatar seen from the side, face turned away from the camera", True),
    ("çok geniş plan, karakter çok küçük ve uzakta",
     "Extreme wide shot, the tiny avatar barely visible far from the camera", True),
]

with open("bolum.txt", encoding="utf-8") as f:
    hikaye = f.read()

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(timeout=90000),
)

# ---------- SAHNE YONETMENI: Gemini sadece YAPILANDIRILMIS alanlar doldurur ----------
KOMUT = """
Sen bir sahne yönetmenisin. Aşağıdaki kısa Türkçe hikayeyi SAHNE_SAYISI ardışık sahneye böl ve her sahneyi
bir resim yapay zekasına verilecek şekilde yapılandır. Resim yapay zekası hikayeyi bilmez, sadece senin
doldurduğun alanları okur. Bu yüzden her alan kısa, net ve somut olsun.

"metin": Hikayeden birebir kopyalanmış ardışık cümleler. Sahnelerin metinleri sırayla birleşince
hikayenin tamamı çıkmalı, hiçbir cümle atlanmasın veya değişmesin. (Türkçe)

"karakter" (İNGİLİZCE, her alan çok kısa, bütün sahnelerde AYNI kalacak):
  "sac": saç (örneğin "short black blocky hair"),
  "ust": üst kıyafet, PARLAK renk (turuncu, sarı, kırmızı ya da turkuaz; koyu mavi/siyah olmasın),
  "alt": alt kıyafet (örneğin "gray pants"),
  "ayakkabi": ayakkabı (örneğin "white sneakers").

Her sahne için aşağıdaki alanları İNGİLİZCE doldur:
  "mekan": sahnenin geçtiği yer, tek kısa ifade, basit ve blok parçalardan yapılmış gibi
           (örneğin "a plain concrete basement room with metal shelves"). Hikaye mekan değiştirmediği sürece
           ardışık sahnelerde aynı mekanı yaz.
  "aksiyon": karakterin o anda yaptığı TEK net fiziksel hareket (örneğin "walking slowly forward",
           "standing still", "crouching behind a crate", "reaching toward a door handle", "backing away", "running").
           Saçma, komik ya da boş hareketler yazma. El sallama, dans, zıplama yok.
  "bakis": karakter neye bakıyor (örneğin "the door", "the dark corridor ahead", "the floor",
           "something behind it"). ASLA kameraya bakmasın.
  "yuz": yüz ifadesi: "worried", "scared", "tense" veya "neutral". ASLA gülümsemesin.
  "esyalar": bu mekanda normalde bulunan 4-6 eşya, virgülle (örneğin oturma odası için
           "a sofa, a coffee table, a TV, a bookshelf, a rug, a floor lamp"; mutfak için "a table, chairs, a fridge,
           a stove, cupboards"). Mekan aynıysa ardışık sahnelerde aynı eşyaları yaz. Mekanın gündelik ve gerçekçi
           görünmesi için eşyalar mekana uygun olsun.
  "atmosfer": o anın ışığı ve havası, şu üçünden biri: "warm calm evening light" (hikayenin sakin, gündelik kısmı),
           "uneasy dim light" (tuhaflık başladığında), "dark tense atmosphere" (gerilimin zirvesinde).
           Hikaye ilerledikçe sakinden gergine doğru geçsin.
  "nesne": karedeki en önemli nesne (örneğin "an old wooden door with scratch marks"), yoksa boş bırak.

Aşağıdaki sahneler için kamera planları sabittir (planı sen yazma, kod ekleyecek). Alanları plana uygun doldur.
POV sahnelerinde karakter görünmez, bu yüzden "aksiyon", "bakis" ve "yuz" alanlarını boş string yap
ve "mekan" ile "nesne" alanlarını karakterin gördüğü şeye göre doldur:
__PLAN__

Sadece geçerli JSON döndür, şu biçimde:
{"karakter": {"sac": "...", "ust": "...", "alt": "...", "ayakkabi": "..."},
 "sahneler": [{"metin": "...", "mekan": "...", "esyalar": "...", "atmosfer": "...", "aksiyon": "...", "bakis": "...", "yuz": "...", "nesne": "..."}]}

HİKAYE:
__HIKAYE__
""".replace("SAHNE_SAYISI", str(SAHNE_SAYISI)).replace("__HIKAYE__", hikaye).replace(
    "__PLAN__",
    "\n".join(f"  Sahne {i + 1}: {PLANLAR[i % len(PLANLAR)][0]}" for i in range(SAHNE_SAYISI)),
)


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
                if veri.get("sahneler") and isinstance(veri.get("karakter"), dict):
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


def temiz(x, varsayilan=""):
    x = (x or "").strip()
    return x if x else varsayilan


modelleri_yazdir()
veri = sahneleri_al()
k = veri["karakter"]
karakter_metni = (
    f"{KARAKTER_BAZ} with {temiz(k.get('sac'), 'short black blocky hair')}, "
    f"wearing a {temiz(k.get('ust'), 'bright orange hoodie')} and {temiz(k.get('alt'), 'gray pants')}, "
    f"{temiz(k.get('ayakkabi'), 'white sneakers')}"
)
print(f"Karakter: {karakter_metni}", flush=True)

sonuc = []
for n, sahne in enumerate(veri["sahneler"], start=1):
    _, kamera, gorunur = PLANLAR[(n - 1) % len(PLANLAR)]
    mekan = temiz(sahne.get("mekan"), "a plain dark room")
    esyalar = temiz(sahne.get("esyalar"))
    esya_metni = f", furnished with {esyalar}" if esyalar else ""
    atmosfer = temiz(sahne.get("atmosfer"), "uneasy dim light")
    nesne = temiz(sahne.get("nesne"))
    nesne_metni = f" Key object in the scene: {nesne}." if nesne else ""
    if gorunur:
        aksiyon = temiz(sahne.get("aksiyon"), "standing still")
        bakis = temiz(sahne.get("bakis"), "something ahead")
        yuz = temiz(sahne.get("yuz"), "worried")
        prompt = (
            f"{STIL_BAS} {kamera}. Location: {mekan}{esya_metni}. Lighting: {atmosfer}. "
            f"Character: {karakter_metni}, {aksiyon}, looking at {bakis}, {yuz} expression, "
            f"not looking at the camera, not smiling.{nesne_metni} {STIL_SON}"
        )
    else:
        prompt = (
            f"{STIL_BAS} {kamera}. Location: {mekan}{esya_metni}. Lighting: {atmosfer}."
            f"{nesne_metni} {STIL_SON}"
        )
    print(f"Sahne {n}: {prompt[len(STIL_BAS) + 1:][:230]}", flush=True)
    dosya = resim_uret(prompt, n)
    sonuc.append({"metin": sahne["metin"], "gorsel": dosya})

with open("sahneler.json", "w", encoding="utf-8") as f:
    json.dump(sonuc, f, ensure_ascii=False, indent=2)

basarili = [s for s in sonuc if s["gorsel"]]
print(f"{len(basarili)}/{len(sonuc)} gorsel uretildi", flush=True)
if not basarili:
    raise SystemExit("Hic gorsel uretilemedi")
