import json
import os
import random
import time
from google import genai
from google.genai import types

TUR = "korku"  # istersen "komedi" yaz
KELIME = 125
MODELLER = ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]
HAFIZA = "hafiza.json"

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(timeout=90000),
)

ORTAMLAR = [
    "kahramanın kendi evi", "yeni taşındığı daire", "yazlık bir ev", "köydeki dede evi",
    "bir otel odası", "gece vardiyasından sonra boş bir ofis", "kiralık bir dağ evi",
    "apartmanın bodrum katındaki ortak depo", "yolda bozulan bir araç ve yakındaki benzinlik",
    "kamp için kurulmuş bir çadır ve çevresi", "eski bir yurt odası", "kahramanın çalıştığı küçük bir market",
]

if TUR == "korku":
    tur_tarifi = (
        "yavaş ilerleyen, gündelik hayatla başlayıp gerilime dönüşen, atmosferik bir korku hikayesi (slow burn). "
        "Gerçekçi ve sade olsun, absürt ya da komik olmasın"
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
        "Kahramanı (ismiyle) sıradan bir günlük anda tanıt."
    )
else:
    gecmis = "\n".join(f"Bölüm {b['no']}: {b['ozet']}" for b in bolumler[-5:])
    son = bolumler[-1]
    secim = son["secenek_a"] if son["secilen"] == "A" else son["secenek_b"]
    baslangic = (
        f"Bu serinin {len(bolumler) + 1}. bölümü. Önceki bölümlerin özeti:\n{gecmis}\n\n"
        f"İzleyiciler önceki bölümün sonunda şu seçeneği seçti: {secim}\n"
        "Bu bölüm bu seçimin sonucuyla başlasın. Aynı kahramanla ve aynı olay örgüsüyle devam etsin, "
        "olay ilerlesin ama yavaş ve gerilimli kalsın. Önceki bölümü baştan anlatma."
    )

if not bolumler:
    acilis_kurali = (
        "1) Gündelik açılış (ilk 2-3 cümle, yaklaşık 10 saniyelik okuma): kahramanı ismiyle ve sıradan bir günlük anda tanıt\n"
        "   (örneğin işten eve geldi, yemek hazırlıyor, duş aldı, bir şey izliyor). Hikaye olayın ortasında BAŞLAMASIN.\n"
        "   İlk cümlede tehlike, korku ya da garip bir ses OLMASIN. Mekanı somut eşyalarla hissettir (koltuk, mutfak, televizyon gibi)."
    )
else:
    acilis_kurali = (
        "1) Sakin devam açılışı (ilk 2-3 cümle, yaklaşık 10 saniyelik okuma): önceki seçimin sonucunu anlat, ama telaşlı değil,\n"
        "   kahramanın o andaki durumunu, çevresini ve ruh halini sakin biçimde hissettir. Hemen aksiyona ya da yeni bir tehlikeye atlama.\n"
        "   Mekanı somut eşyalarla hissettir."
    )

komut = f"""
Türkçe, kısa bir hikaye serisinin bir bölümünü yaz: {tur_tarifi}.
{baslangic}

Yaklaşık {KELIME} kelime olsun, en fazla 16 cümle. Cümleler kısa olsun, anlatıcı sanki izleyiciye birinci tekil kişiyle anlatıyormuş gibi konuşsun.

Yapı (sırayla):
{acilis_kurali}
2) Küçük bir tuhaflık: sıradan akışı bozan çok küçük bir şey (bir ses, bir gölge, açık kalmış bir kapı, garip bir koku).
   Gerilim yavaş yavaş artsın. Toplam en fazla 2-3 olay anlat, her cümle yeni bir olay olmasın.
3) Can alıcı ikilem: kahraman iki zor seçenek arasında kalsın.

İkilem kuralları (çok önemli):
- Seçenekler BASİT olmasın. "Kapıyı kitle" ya da "bakmaya git" gibi sıradan seçenekler yasak.
- Her seçenek bir şeyden vazgeçmeyi gerektirsin: biri güvenlik, merak, sevdiği biri ya da bir sırla ilgili olsun.
  İki seçenek farklı değerlere dayansın (örneğin kendini kurtarmak ile birini kurtarmak, gerçeği öğrenmek ile güvende kalmak).
- Her seçeneğin içinde kısa bir neden ya da bedel olsun (en fazla 15 kelime), izleyiciyi gerçekten düşündürsün.
- Örnek sadece seviyeyi göstermek için, aynen kopyalama:
  "A: Sesin geldiği kapıyı aç, ama içindekiyle yalnız kalırsın. B: Telefondaki kardeşine koş, ama bu kapıyı açık bırakırsın."

Genel kurallar:
- Hikaye okul, apartman gibi sıradan yerlerle sınırlı kalmasın. Kahraman gerekirse yeni mekanlara gidebilir.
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
