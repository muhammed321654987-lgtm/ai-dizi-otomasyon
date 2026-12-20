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
    http_options=types.HttpOptions(timeout=120000),
)

# Ilk bolumun gecmesi icin gundelik ama cesitli mekanlar (evle sinirli kalma)
ORTAMLAR = [
    "gece vardiyasındaki bir otopark", "sisli bir orman yolunda bozulan araba", "boş bir metro istasyonu",
    "kiralık bir dağ evi", "bir otel koridoru ve odası", "gece geç saatte kalan bir ofis binası",
    "terk edilmiş gibi görünen bir benzinlik", "yurt odası ve yurdun koridoru", "yazlık sitedeki boş bir ev",
    "kamp için kurulmuş bir çadır ve çevresi", "bodrum katındaki bir depo", "kapanış saatindeki bir market",
    "uzun yolda durmuş bir otobüs", "gece nöbetindeki bir hastane koridoru", "köy evi ve ahırı",
    "eski bir apartmanın merdiveni ve asansörü", "kahramanın yeni taşındığı geniş bir daire",
]

# Serinin korku seviyesi bolum numarasiyla yavas yavas artar.
SEVIYELER = {
    1: (
        "Gün gündelik başlar. Bölümün sonunda, kahramanın tedirgin olmasını haklı çıkaran net ve fiziksel bir anormallik "
        "olsun: açıklanamayan ama henüz saldırmayan bir şey. Kan, şiddet ve canavar yok."
    ),
    2: (
        "Anormallik tekrar eder ve kahraman bunun gerçek olduğunu anlar. Henüz kimse ya da hiçbir şey net görünmez, "
        "ama bir iz, ses ya da değişiklik kahramanın yalnız olmadığını gösterir."
    ),
    3: (
        "Somut bir varlık ya da işaret ilk kez kısaca görülür (karanlıkta bir silüet, camda bir yüz, yerde ayak izleri). "
        "Tehdit hissedilir ama kahramana dokunmaz."
    ),
    4: "Varlık kahramana doğrudan yaklaşır ya da onu bir yere yönlendirir. Gerçek bir tehlike vardır.",
    5: (
        "Tam korku: kovalanma ya da kaçış, kahramanın hayatı tehlikede, sinir bozucu görüntüler. "
        "Aşırı kanlı ya da grafik şiddet yok."
    ),
}

if TUR == "korku":
    tur_tarifi = "gündelik hayatla başlayıp gerçekten ürkütücü bir olaya varan korku hikayesi. Gerçekçi ve sade olsun"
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
    baglam = (
        f"Bu serinin 1. bölümü. Mekan: {random.choice(ORTAMLAR)}. "
        "Kahramanı sıradan bir günlük anda tanıt."
    )
else:
    gecmis = "\n".join(f"Bölüm {b['no']}: {b['ozet']}" for b in bolumler[-5:])
    son = bolumler[-1]
    secim = son["secenek_a"] if son["secilen"] == "A" else son["secenek_b"]
    baglam = (
        f"Bu serinin {bolum_no}. bölümü. Önceki bölümlerin özeti:\n{gecmis}\n\n"
        f"İzleyiciler önceki bölümün sonunda şu seçeneği seçti: {secim}\n"
        "Bu bölüm bu seçimin SONUCUYLA başlasın, aynı kahramanla ve aynı olay örgüsüyle devam etsin. "
        "Hikaye gerekirse yeni bir mekana taşınabilir."
    )


def json_cagir(komut, gerekli):
    """Gemini'den JSON alir. Hata ya da eksik alan olursa tekrar dener."""
    for deneme in range(4):
        for model in MODELLER:
            try:
                print(f"{model} deneniyor...", flush=True)
                cevap = client.models.generate_content(
                    model=model,
                    contents=komut,
                    config=types.GenerateContentConfig(response_mime_type="application/json"),
                )
                v = json.loads(cevap.text)
                if isinstance(v, dict) and all(k in v for k in gerekli):
                    return v
            except Exception as e:
                print(f"{model} hata verdi: {str(e)[:300]}", flush=True)
        bekleme = 30 * (deneme + 1)
        print(f"{bekleme} saniye bekleyip tekrar deneniyor...", flush=True)
        time.sleep(bekleme)
    raise SystemExit("Hikaye uretilemedi")


# ---------------- 1) PLAN ----------------
PLAN_KOMUT = f"""
Sen bir korku hikayesi yazarısın. Türkçe, kısa bir hikaye serisinin bir bölümü için ÖNCE bir plan hazırla: {tur_tarifi}.
{baglam}

Korku seviyesi (5 üzerinden {seviye}): {seviye_tarifi}

Planın içeriği (hepsi Türkçe, kısa ve somut):
- "kahraman": ismi ve kısa tanımı (bölüm 1'se yeni bir kahraman, değilse önceki kahraman).
- "mekan": hikayenin geçtiği yer.
- "baglanti": kahramanın sevdiği somut bir kişi ya da hayvan (örneğin uyuyan kardeşi, köpeği, telefondaki arkadaşı)
  ve neden bu bölümde onun için endişelenilecek. Soyut şeyler (hatıra, sır, anı) YASAK, bağ somut ve canlı olsun.
- "acilis": 2 kısa cümlelik sıradan, gündelik açılış (tehlike ya da garip ses yok).
- "tirmanis": 3 adımlık liste. Her adım TEK cümle, fiziksel ve duyusal (kahramanın duyduğu ya da gördüğü şey),
  birbirini mantıklı biçimde izleyen, giderek büyüyen olaylar. İlk adım çok küçük bir işaret, son adım yukarıdaki korku
  seviyesine uygun net anormal olay olsun. Açıklanmamış garip nesneler, anlamsız ayrıntılar ve mantık dışı şeyler YASAK.
  (Örnek basamak fikirleri: bir eşyanın düşme sesi, ardından adım sesleri, ardından karanlıkta bir şeyin hareket etmesi.
  Bunlar sadece örnek, her seferinde farklı ve özgün bir tırmanış kur.)
- "durum": kahramanın bölümün sonunda tam olarak nerede olduğu ve ne olduğu (somut bir sahne).
- "secenek_a" ve "secenek_b": kahramanın o durumda yapabileceği iki FİZİKSEL eylem. Her biri 12-20 kelime olsun.
  Kurallar: (1) İkisi de o anda o mekanda gerçekten yapılabilir olsun. (2) İkisi aynı anda yapılamasın.
  (3) Her birinin hemen ortaya çıkacak somut bir riski olsun ve "baglanti" ile doğrudan ilgili olsun
  (örneğin biri bağlantıdaki kişiye gitmek ve tehdide yaklaşmak, diğeri güvenli yere kaçıp onu yalnız bırakmak).
  (4) Soyut kavramlar (hatıra, anı, sır, miras) ve "evi terk et" gibi genel cümleler YASAK.
  (5) "Kapıyı kilitle", "bakmaya git" gibi sıradan seçenekler YASAK.

Sadece geçerli JSON döndür:
{{"kahraman": "...", "mekan": "...", "baglanti": "...", "acilis": "...", "tirmanis": ["...", "...", "..."], "durum": "...", "secenek_a": "...", "secenek_b": "..."}}
"""
plan = json_cagir(PLAN_KOMUT, ["kahraman", "mekan", "baglanti", "acilis", "tirmanis", "durum", "secenek_a", "secenek_b"])
print("PLAN:", json.dumps(plan, ensure_ascii=False), flush=True)

# ---------------- 2) YAZIM ----------------
YAZIM_KOMUT = f"""
Aşağıdaki planı kullanarak {tur_tarifi} bölümünü Türkçe yaz.

PLAN:
{json.dumps(plan, ensure_ascii=False, indent=2)}

Kurallar:
- Yaklaşık {KELIME} kelime, en fazla 16 cümle. Cümleler kısa olsun, anlatıcı izleyiciye birinci tekil kişiyle anlatsın.
- Yapı: acilis (2 cümle) -> tirmanis (üç adımı sırayla, her biri 1-2 kısa cümle) -> durum (1-2 cümle) -> seçenekler.
- Planı AYNEN izle. Planda olmayan yeni nesne, kişi ya da olay ekleme. Kahramanın tepkisi olayın büyüklüğüyle orantılı olsun
  (küçük bir ses için dehşete düşme, büyük bir olay için sakin kalma gibi tutarsızlıklar yasak).
- Gereksiz ayrıntı olmasın. Ses ya da iz listeleri, aynı şeyi tekrar kontrol etme ve sıradan şeylerle uğraşma yok.
- Son cümle tam olarak şu olsun: "A: ... B: ... A mı yoksa B mi? Yoruma yaz." A ve B, plandaki secenek_a ve secenek_b'nin
  akıcı, kısa ve açık hali olsun (her biri en fazla 20 kelime).
- İkilemi önce soru olarak sorma. Hikaye, kahramanın çaresiz kaldığı bir cümleyle bitsin, seçenekleri sadece son cümlede ver.
- Başlık, madde işareti, yıldız, emoji, parantez içi not olmasın. Metin sesli okunacak.

Sadece geçerli JSON döndür:
{{"hikaye": "...", "ozet": "bu bölümde olanların kahramanın adıyla 2 cümlelik özeti"}}
"""
yazim = json_cagir(YAZIM_KOMUT, ["hikaye", "ozet"])

# ---------------- 3) KONTROL ----------------
KONTROL_KOMUT = f"""
Aşağıdaki korku hikayesini bir editör gibi kontrol et.

HİKAYE:
{yazim["hikaye"]}

Şunlara bak:
1. Mantık hatası, anlamsız ya da açıklanmamış nesne/olay var mı (örneğin sebepsiz bir sıvı, kırmızı bir şey, alakasız bir hatıra)?
2. Kahramanın tepkisi olayın büyüklüğüyle orantılı mı?
3. Hikaye gerçekten ürkütücü ve anlaşılır mı, ayrıntılar gereksiz mi?
4. A ve B seçenekleri somut fiziksel eylemler mi, ikisi de o anda yapılabilir mi, bağlantılı kişiyi/hayvanı ve riski içeriyor mu?
5. Son cümle tam olarak "A: ... B: ... A mı yoksa B mi? Yoruma yaz." biçiminde mi?
Sorun varsa hikayeyi düzelterek yeniden yaz (aynı uzunluk, aynı kurallar). Sorun yoksa aynen geri ver.

Sadece geçerli JSON döndür:
{{"hikaye": "...", "ozet": "2 cümlelik özet", "secenek_a": "A seçeneğinin kısa metni", "secenek_b": "B seçeneğinin kısa metni"}}
"""
try:
    veri = json_cagir(KONTROL_KOMUT, ["hikaye", "ozet", "secenek_a", "secenek_b"])
except SystemExit:
    veri = {
        "hikaye": yazim["hikaye"], "ozet": yazim["ozet"],
        "secenek_a": plan["secenek_a"], "secenek_b": plan["secenek_b"],
    }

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
