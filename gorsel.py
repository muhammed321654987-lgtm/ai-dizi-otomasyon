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
    "The location is large and spacious with high ceilings. "
    "No fog. Vertical composition, no text, no letters, no watermark."
)
KARAKTER_BAZ = (
    "a classic blocky Roblox-style avatar (round cylinder head, rectangular torso, rectangular arms and legs)"
)

MODELLER = ["gemini-3.5-flash-lite", "gemini-4-hydrogen"]
GORSEL_MODELLERI = ["flux", "zimage"]
BOYUTLAR = [(720, 1280), (1024, 1024)]
SAHNE_SAYISI = 14
SEED = random.randint(1, 1000000)  # tum sahnelerde ayni seed, karakter tutarliligi icin

# Kamera plani KOD tarafindan sabitlenir. Sirayla kullanilir.
# (aciklama Turkce, resim komutuna eklenen Ingilizce metin, karakter gorunur mu)
PLANLAR = [
    ("çok geniş plan, karakter çok küçük ve uzakta",
     "Extreme wide shot, the tiny avatar placed off-center, far from the camera", True),
    ("ÇEVRE PLANI: mekanın geniş görüntüsü, karakter YOK",
     "Wide establishing shot of the location, no character in the frame", False),
    ("geniş plan, karakter küçük, kadrajın kenarında",
     "Wide shot, full location visible, the small avatar placed off-center, far from the camera", True),
    ("karakter bir duvarın ya da kapı pervazının arkasından dikkatle bakıyor, vücudunun yarısı görünür",
     "Wide shot, the small avatar peeking out from behind a wall or doorframe, only half of its body visible", True),
    ("ÇEVRE PLANI: hikayede geçen önemli bir nesne ya da kapı yakından, karakter YOK",
     "Medium shot of the key object or doorway, no character in the frame", False),
    ("karakterin gözünden (POV), karakter görünmez",
     "First-person POV shot through the character's eyes, no character visible", False),
    ("yüksek açıdan geniş plan, karakter küçük",
     "High angle wide shot looking down at the small avatar in the large space", True),
    ("ÇEVRE PLANI: hikayede bahsedilen başka bir oda ya da yer, karakter YOK",
     "Wide shot of another room or place mentioned in the story, no character in the frame", False),
    ("orta plan, karakter üç çeyrek profilden, yüzü yarı gölgede",
     "Medium shot of the avatar in three-quarter view, face partly in shadow", True),
    ("karakterin gözünden (POV), karakter görünmez",
     "First-person POV shot through the character's eyes, no character visible", False),
    ("alçak açıdan geniş plan, mekan devasa, karakter küçük ve uzakta",
     "Low angle wide shot, the location looks huge, the small avatar far away", True),
    ("ÇEVRE PLANI: tehdit ya da anormal olayın olduğu yer ya da nesne, karakter YOK",
     "Close shot of the source of the threat or the strange event, no character in the frame", False),
    ("çok geniş plan, karakter çok küçük ve uzakta",
     "Extreme wide shot, the tiny avatar placed off-center, far from the camera", True),
    ("geniş plan, karakter küçük, çaresiz bir duruşta",
     "Wide shot of the avatar alone in the space, small and far from the camera", True),
]

YUZLER = {
    "worried": "worried face, eyebrows slightly lowered, mouth a small flat line",
    "scared": "scared face, wide eyes, small round open mouth",
    "tense": "tense serious face, mouth a flat line",
    "neutral": "calm serious face, mouth a flat line",
}
ATMOSFERLER = {
    "warm calm evening light": "cozy warm lamp light, soft shadows, calm mood",
    "uneasy dim light": "dim cold light, long shadows, blue-gray color tint, uneasy mood",
    "dark tense atmosphere": (
        "almost completely dark, only one faint cold light source, deep black shadows, "
        "horror game mood"
    ),
}
POZLAR = [
    "walking slowly", "crouching low", "leaning against a wall", "peeking around a corner",
    "sitting on the edge of a chair", "backing away slowly", "reaching forward", "hiding behind furniture",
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

"metin": Hikayeden birebir kopyalanmış ardışık TAM cümleler. Bir cümleyi ASLA ortadan bölme, her sahne en az bir tam cümle
içersin. Sahnelerin metinleri sırayla birleşince hikayenin tamamı çıkmalı, hiçbir kelime atlanmasın veya değişmesin. (Türkçe)
SAHNE UZUNLUĞU hikayenin hızına uysun: sakin ve yavaş kısımlarda sahne uzun olsun (2-3 cümle);
hızlı, gergin ve can alıcı anlarda sahne tek kısa cümle olsun. Bütün sahneler aynı uzunlukta olmasın.

"karakter" (İNGİLİZCE, her alan çok kısa, bütün sahnelerde AYNI kalacak):
  "sac": saç (örneğin "short black blocky hair"),
  "ust": üst kıyafet, PARLAK renk (turuncu, sarı, kırmızı ya da turkuaz; koyu mavi/siyah olmasın),
  "alt": alt kıyafet (örneğin "gray pants"),
  "ayakkabi": ayakkabı (örneğin "white sneakers").

Her sahne için aşağıdaki alanları doldur:
  "tempo": "hizli", "normal" ya da "yavas". Metin hızlı ve gerginse hizli, sakin ve yavaşsa yavas.
  "gerilim": 1 ile 5 arası tam sayı. O sahnedeki anlatıcının duygusu: 1 sakin ve gündelik, 2 hafif tedirgin,
           3 gergin, 4 korkmuş, 5 panik ve zirve. Genelde artan olsun, son iki sahne 4 ya da 5 olsun.
  "mekan": (İNGİLİZCE) sahnenin geçtiği yer, tek kısa ifade, GENİŞ ve ferah, basit blok parçalardan yapılmış gibi
           (örneğin "a large spacious hospital hallway"). Mekanı hikayenin gerçek mekanından al, her sahneyi aynı
           odada geçirme. Hikaye mekan değiştirmediği sürece ardışık sahnelerde aynı mekanı yaz.
  "esyalar": (İNGİLİZCE) bu mekanda normalde bulunan 4-6 eşya, virgülle (örneğin "a sofa, a coffee table, a TV,
           a bookshelf, a rug, a floor lamp"). Mekan aynıysa aynı eşyaları yaz.
  "atmosfer": (İNGİLİZCE) şu üçünden biri: "warm calm evening light" (sakin, gündelik kısım),
           "uneasy dim light" (tuhaflık başladığında), "dark tense atmosphere" (gerilimin zirvesinde).
  "aksiyon": (İNGİLİZCE) karakterin o anda yaptığı TEK net fiziksel hareket. Ardışık sahnelerde FARKLI duruş kullan:
           walking slowly, crouching low, leaning against a wall, peeking around a corner, sitting on the edge of a chair,
           backing away slowly, reaching forward, hiding behind furniture gibi. "standing still" en fazla 2 sahnede olsun.
           Saçma ya da boş hareketler yazma. El sallama, dans, zıplama yok.
  "bakis": (İNGİLİZCE) karakter neye bakıyor (örneğin "the kitchen door", "the dark hallway", "the floor").
           ASLA kameraya bakmasın.
  "yuz": "worried", "scared", "tense" veya "neutral" (ASLA gülümsemesin).
  "nesne": (İNGİLİZCE) karedeki en önemli nesne ya da olay. Hikayedeki anormal olayın yaşandığı sahnelerde bunu somut yaz
           (örneğin "a dark humanoid silhouette standing at the far end of the hallway", "a door slowly opening by itself").
           Yoksa boş bırak.

Kamera planları sabittir (planı sen yazma, kod ekleyecek). Alanları plana uygun doldur.
- ÇEVRE PLANI ve POV sahnelerinde karakter görünmez: "aksiyon", "bakis" ve "yuz" alanlarını boş string yap,
  "mekan", "esyalar" ve "nesne" alanlarını karenin göstereceği şeye göre doldur.
- Hikayede geçen her önemli yer ya da nesne (örneğin mutfak kapısı, koridor, pencere, bir ses kaynağı) en az bir
  çevre planında ya da POV sahnesinde görünsün. Çevre planları hikayenin o anki konusunu göstersin.
__PLAN__

Sadece geçerli JSON döndür, şu biçimde:
{"karakter": {"sac": "...", "ust": "...", "alt": "...", "ayakkabi": "..."},
 "sahneler": [{"metin": "...", "tempo": "normal", "gerilim": 1, "mekan": "...", "esyalar": "...", "atmosfer": "...", "aksiyon": "...", "bakis": "...", "yuz": "...", "nesne": "..."}]}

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
poz_sayac = 0
for n, sahne in enumerate(veri["sahneler"], start=1):
    _, kamera, gorunur = PLANLAR[(n - 1) % len(PLANLAR)]
    mekan = temiz(sahne.get("mekan"), "a plain room")
    esyalar = temiz(sahne.get("esyalar"))
    esya_metni = f", furnished with {esyalar}" if esyalar else ""
    atmosfer = ATMOSFERLER.get(temiz(sahne.get("atmosfer"), "uneasy dim light"), ATMOSFERLER["uneasy dim light"])
    nesne = temiz(sahne.get("nesne"))
    nesne_metni = f" Key object in the scene: {nesne}." if nesne else ""
    if gorunur:
        aksiyon = temiz(sahne.get("aksiyon"))
        if not aksiyon or aksiyon.lower().startswith("standing"):
            aksiyon = POZLAR[poz_sayac % len(POZLAR)]
            poz_sayac += 1
        bakis = temiz(sahne.get("bakis"), "something ahead")
        yuz = YUZLER.get(temiz(sahne.get("yuz"), "worried").lower(), YUZLER["worried"])
        prompt = (
            f"{STIL_BAS} {kamera}. Location: {mekan}{esya_metni}. Lighting: {atmosfer}. "
            f"Character: {karakter_metni}, {aksiyon}, looking at {bakis}, {yuz}, "
            f"eyes not looking at the camera.{nesne_metni} {STIL_SON}"
        )
    else:
        prompt = (
            f"{STIL_BAS} {kamera}. Location: {mekan}{esya_metni}. Lighting: {atmosfer}."
            f"{nesne_metni} {STIL_SON}"
        )
    print(f"Sahne {n}: {prompt[len(STIL_BAS) + 1:][:230]}", flush=True)
    dosya = resim_uret(prompt, n)
    try:
        gerilim = max(1, min(5, int(sahne.get("gerilim", 3))))
    except Exception:
        gerilim = 3
    tempo = temiz(sahne.get("tempo"), "normal").lower()
    if tempo not in ("hizli", "normal", "yavas"):
        tempo = "normal"
    sonuc.append({"metin": sahne["metin"], "gorsel": dosya, "gerilim": gerilim, "tempo": tempo})

with open("sahneler.json", "w", encoding="utf-8") as f:
    json.dump(sonuc, f, ensure_ascii=False, indent=2)

basarili = [s for s in sonuc if s["gorsel"]]
print(f"{len(basarili)}/{len(sonuc)} gorsel uretildi", flush=True)
if not basarili:
    raise SystemExit("Hic gorsel uretilemedi")
