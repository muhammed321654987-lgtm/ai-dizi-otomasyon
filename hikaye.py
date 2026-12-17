import json
import os
import random
import time
from google import genai
from google.genai import types

TUR = "korku"  # istersen "komedi" yaz
KELIME = 115
MODELLER = ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]
HAFIZA = "hafiza.json"

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(timeout=90000),
)

ORTAMLAR = [
    "terk edilmiş bir hastane", "sisli bir orman yolu", "gece boş bir metro istasyonu",
    "ıssız bir deniz feneri", "gece yarısı durmayan bir tren", "bodrum katındaki eski bir depo",
    "kapanmış bir fabrika", "uzun bir tünel", "boş bir sinema salonu",
    "kapalı sezondaki bir otel", "kuytu bir mağara", "gece yarısı boş bir market",
    "terk edilmiş bir köy", "sisli bir gölün kıyısındaki kulübe", "durmuş bir lunapark",
    "eski bir gemi", "kimsenin gitmediği bir kütüphane", "yolun ortasında kalmış bir karavan",
]

if TUR == "korku":
    tur_tarifi = (
        "yavaş ilerleyen, atmosferik ve gerilimli bir korku hikayesi (slow burn). Gerçekçi ve sade olsun, "
        "absürt ya da komik olmasın. Gerilim, küçük ipuçlarıyla (bir ses, bir gölge, açık kalmış bir kapı, "
        "garip bir koku, bir kapıdaki iz) yavaş yavaş artsın"
    )
else:
    tur_tarifi = "komedi hikayesi. Gerçekçi karakterler, tanıdık Türk kültürü esprileri olsun"

if os.path.exists(HAFIZA):
    with open(HAFIZA, encoding="utf-8") as f:
        hafiza = json.load(f)
else:
    hafiza = {"bolumler": []}
bolumler = hafiza["bolumler"]

# Onceki bolumun sonundaki secim. Simdilik rastgele, sonra yorum oylamasi gelecek.
if bolumler and not bolumler[-1].get("secilen"):
    bolumler[-1]["secilen"] = random.choice(["A", "B"])

if not bolumler:
    baslangic = (
        f"Bu serinin 1. bölümü. Ortam: {random.choice(ORTAMLAR)}. "
        "Kahramanı (ismiyle) ve ilk olayı tanıt."
    )
else:
    gecmis = "\n".join(f"Bölüm {b['no']}: {b['ozet']}" for b in bolumler[-5:])
    son = bolumler[-1]
    secim = son["secenek_a"] if son["secilen"] == "A" else son["secenek_b"]
    baslangic = (
        f"Bu serinin {len(bolumler) + 1}. bölümü. Önceki bölümlerin özeti:\n{gecmis}\n\n"
        f"İzleyiciler önceki bölümün sonunda şu seçeneği seçti: {secim}\n"
        "Bu bölüm bu seçimin sonucuyla başlasın. Aynı kahramanla ve aynı olay örgüsüyle devam etsin, "
        "olay ilerlesin, yeni bir tehlike ya da sürpriz çıksın. Önceki bölümü baştan anlatma."
    )

komut = f"""
Türkçe, kısa bir hikaye serisinin bir bölümünü yaz: {tur_tarifi}.
{baslangic}

Yaklaşık {KELIME} kelime olsun, en fazla 14 cümle. Cümleler kısa olsun, anlatıcı sanki izleyiciye birinci tekil kişiyle anlatıyormuş gibi konuşsun.

Kurallar:
- İlk cümle hemen merak uyandırsın, ama hikaye telaşlı değil, yavaş ve gerilimli ilerlesin.
- En fazla 2-3 olay anlat. Her cümle yeni bir olay olmasın: bekleyişe, sessizliğe, kahramanın çevresine ve tedirginliğine yer ver.
- Tek büyük sürprizi ya da tehdidi bölümün sonuna doğru ver.
- Hikaye okul, apartman gibi sıradan yerlerle sınırlı kalmasın. Kahraman yeni mekanlara da gidebilir.
- Bölüm, kahramanı zor bir ikilemde bırakarak bitsin. İki seçenek de riskli ama cazip olsun.
- Son cümle tam olarak şu olsun: "A: ... B: ... A mı yoksa B mi? Yoruma yaz." Seçenekler kısa ve net olsun.
- İkilemi önce soru cümlesi olarak sorma. Hikaye, kahramanın çaresiz kaldığı bir cümleyle bitsin, seçenekleri sadece son cümlede ver.
- Hikaye metninde başlık, madde işareti, yıldız, emoji, parantez içi not olmasın. Metin sesli okunacak.

Sadece geçerli JSON döndür, şu biçimde:
{{"hikaye": "...", "ozet": "...", "secenek_a": "...", "secenek_b": "..."}}
- hikaye: bölümün tam metni
- ozet: bu bölümde olanların kahramanın adıyla 2 cümlelik özeti
- secenek_a ve secenek_b: hikayenin sonundaki A ve B seçeneklerinin kısa metni
"""

veri = None
for deneme in range(5):
    for model in MODELLER:
        try:
            print(f"{model} deneniyor...", flush=True)
            cevap = client.models.generate_content(
                model=model,
                contents=komut,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            v = json.loads(cevap.text)
            if all(k in v for k in ("hikaye", "ozet", "secenek_a", "secenek_b")):
                veri = v
                break
        except Exception as e:
            print(f"{model} hata verdi: {str(e)[:300]}", flush=True)
    if veri:
        break
    bekleme = 60 * (deneme + 1)
    print(f"{bekleme} saniye bekleyip tekrar deneniyor...", flush=True)
    time.sleep(bekleme)

if not veri:
    raise SystemExit("Hikaye uretilemedi")

metin = veri["hikaye"].replace("*", "").replace("#", "").strip()
print(metin, flush=True)

with open("bolum.txt", "w", encoding="utf-8") as f:
    f.write(metin)

bolumler.append({
    "no": len(bolumler) + 1,
    "ozet": veri["ozet"],
    "secenek_a": veri["secenek_a"],
    "secenek_b": veri["secenek_b"],
    "secilen": None,
})
with open(HAFIZA, "w", encoding="utf-8") as f:
    json.dump(hafiza, f, ensure_ascii=False, indent=2)
print(f"Bolum {len(bolumler)} hafizaya yazildi", flush=True)
