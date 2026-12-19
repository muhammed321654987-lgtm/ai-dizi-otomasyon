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

# Serinin korku seviyesi bolum numarasiyla yavas yavas artar.
SEVIYELER = {
    1: (
        "Bu seviyede gün tamamen gündelik başlar. Bölümün son üçte birinde, kahramanın tedirgin olmasını gerçekten "
        "haklı çıkaran TEK ve net bir anormallik olsun: açıklanamayan ama henüz tehdit etmeyen bir şey "
        "(örneğin kimsenin olmadığı evde kendi adının fısıldanması, kilitli bir kapının içeriden açık bulunması, "
        "telefonda kendi sesinin kaydı çıkması). Kan, şiddet ve canavar yok."
    ),
    2: (
        "Anormallik tekrar eder ve kahraman bunun gerçek olduğunu anlar. Henüz görünür bir varlık yok ama mekan "
        "'canlıymış' gibi hissettirir; kahraman açıklanamayan bir iz, kayıt ya da değişiklik bulur."
    ),
    3: (
        "Somut bir işaret ya da varlık ilk kez kısaca görülür (bir gölge, camda bir silüet, yerde ayak izleri). "
        "Tehdit hissedilir ama kahramana dokunmaz."
    ),
    4: (
        "Varlık kahramana doğrudan yaklaşır, onunla iletişim kurar ya da onu yönlendirir. Gerçek bir tehlike vardır."
    ),
    5: (
        "Tam korku: kovalanma ya da kaçış, kahramanın hayatı tehlikede, korkunç ve sinir bozucu görüntüler. "
        "Aşırı kanlı ya da grafik şiddet yok."
    ),
}

if TUR == "korku":
    tur_tarifi = (
        "gündelik hayatla başlayıp gerçekten ürkütücü bir anormalliğe varan, atmosferik bir korku hikayesi. "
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

bolum_no = len(bolumler) + 1
seviye = min(bolum_no, 5)
seviye_tarifi = SEVIYELER[seviye]

if not bolumler:
    baslangic = (
        f"Bu serinin 1. bölümü. Ortam: {random.choice(ORTAMLAR)}. "
        "Kahramanı (ismiyle) sıradan bir günlük anda tanıt."
    )
    acilis_kurali = (
        "1) Gündelik açılış (ilk 2-3 cümle): kahramanı ismiyle ve sıradan bir günlük anda tanıt "
        "(işten eve geldi, yemek yapıyor, bir şey izliyor gibi). Hikaye olayın ortasında BAŞLAMASIN, "
        "ilk cümlede tehlike ya da garip bir ses olmasın. Aynı açılışta, ikilemde kullanılacak bir bağ yerleştir: "
        "kahramanın sevdiği biri (arayan kardeşi, evdeki bir hayvan, bekleyen biri) ya da önemli bir nesne ya da görev."
    )
else:
    gecmis = "\n".join(f"Bölüm {b['no']}: {b['ozet']}" for b in bolumler[-5:])
    son = bolumler[-1]
    secim = son["secenek_a"] if son["secilen"] == "A" else son["secenek_b"]
    baslangic = (
        f"Bu serinin {bolum_no}. bölümü. Önceki bölümlerin özeti:\n{gecmis}\n\n"
        f"İzleyiciler önceki bölümün sonunda şu seçeneği seçti: {secim}\n"
        "Bu bölüm bu seçimin sonucuyla başlasın. Aynı kahramanla ve aynı olay örgüsüyle devam etsin. "
        "Önceki bölümü baştan anlatma."
    )
    acilis_kurali = (
        "1) Kısa devam açılışı (ilk 2 cümle): önceki seçimin sonucunu anlat ve kahramanın o anki durumunu "
        "göster. Hemen yeni bir tehlikeye atlama, ama oyalanma da. İkilemde kullanılacak bir bağ (sevdiği biri, "
        "bir nesne, bir görev) bölümde yer alsın."
    )

komut = f"""
Türkçe, kısa bir hikaye serisinin bir bölümünü yaz: {tur_tarifi}.
{baslangic}

Yaklaşık {KELIME} kelime olsun, en fazla 16 cümle. Cümleler kısa olsun, anlatıcı sanki izleyiciye birinci tekil kişiyle anlatıyormuş gibi konuşsun.

Korku seviyesi (bu bölüm için, 5 üzerinden {seviye}): {seviye_tarifi}

Yapı (sırayla):
{acilis_kurali}
2) Gerilim yükselişi (kısa): kahramanın dikkatini çeken bir şey olsun; bunun sebebi mantıklı olabilir.
3) Anormal olay: yukarıdaki korku seviyesine uygun, izleyicinin gerçekten ürpereceği net bir olay. Bunu açıkça ve somut anlat.
4) Can alıcı ikilem: kahraman iki zor seçenek arasında kalsın.

Üslup kuralları (çok önemli):
- Gereksiz ayrıntı olmasın. Her cümle hikayeye yeni bir bilgi ya da gelişme katsın. Ses ya da iz listeleri (gıcırdama, damlama, rüzgar gibi),
  aynı şeyi tekrar kontrol etme ve kahramanın sıradan şeylerle uğraşması yok.
- Kahraman küçük ve sıradan şeylerden endişelenmesin (musluğun damlaması gibi). Endişesi ancak gerçekten anormal olay başlayınca olsun.
- En fazla 3 olay anlat. Bölümün başı sakin ve normal, sonu gerçekten gergin olsun.

İkilem kuralları (çok önemli):
- Seçenekler anormal olaya DOĞRUDAN bağlı ve somut olsun, açılışta yerleştirdiğin bağı (sevdiği biri, nesne, görev) içersin.
- Her seçeneğin geri dönüşü olmayan bir bedeli olsun. İki seçenek farklı değerlere dayansın
  (örneğin kendini kurtarmak ile birini kurtarmak, gerçeği öğrenmek ile güvende kalmak).
- Her seçenek 12-20 kelime olsun, bedelini açıkça söylesin. İzleyici "ben olsam ne yapardım?" diye düşünmeli.
- "Kapıyı kitle", "bakmaya git" gibi basit seçenekler yasak.
- Örnek sadece seviyeyi göstermek için, aynen kopyalama:
  "A: Kardeşinin sesine inanıp kapıyı aç, ama arkandaki gölge seni görür. B: Kapıyı tutup sesi görmezden gel, ama kardeşin dışarıda tek kalır."

Genel kurallar:
- Hikaye okul, apartman gibi sıradan yerlerle sınırlı kalmasın. Kahraman gerekirse yeni mekanlara gidebilir.
- Son cümle tam olarak şu olsun: "A: ... B: ... A mı yoksa B mi? Yoruma yaz."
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
print(f"Bolum {bolum_no}, korku seviyesi {seviye}", flush=True)
print(metin, flush=True)

with open("bolum.txt", "w", encoding="utf-8") as f:
    f.write(metin)

bolumler.append({
    "no": bolum_no,
    "ozet": veri["ozet"],
    "secenek_a": veri["secenek_a"],
    "secenek_b": veri["secenek_b"],
    "secilen": None,
})
with open(HAFIZA, "w", encoding="utf-8") as f:
    json.dump(hafiza, f, ensure_ascii=False, indent=2)
print(f"Bolum {bolum_no} hafizaya yazildi", flush=True)
