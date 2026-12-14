import os
import random
import time
from google import genai
from google.genai import types

MODELLER = ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(timeout=90000),
)

ORTAMLAR = [
    "mahalle bakkalı", "düğün salonu", "kalabalık bir otobüs", "apartman toplantısı",
    "semt pazarı", "tatil oteli", "okul servisi", "berber dükkanı",
    "hastane bekleme salonu", "kargo kuryesi", "bayram ziyareti", "çay ocağı",
]
ortam = random.choice(ORTAMLAR)

komut = f"""
Sen Türkiye'nin en komik kısa video senaristisin. Türkçe, çizgi film tarzında,
çok kısa bir komedi bölümü yaz. Ortam: {ortam}.
Yaklaşık 85 kelime olsun, en fazla 10 cümle. Cümleler kısa ve ritimli olsun.

Yapı:
1. Kanca: İlk cümle absürt veya şaşırtıcı bir olayla başlasın. Selamlama, giriş, tanıtım yok.
2. Tırmanma: Durum hızla daha da saçmalaşsın. Somut, görsel ve beklenmedik bir ayrıntı koy
   (örneğin sıradan bir nesnenin tuhaf kullanımı, abartılı bir tepki).
3. İkilem: Kahraman iki kötü ama çekici seçenek arasında kalsın. İkisi de komik ve risksiz değil.
4. Son: Önce kahramanın çaresizliğini tek cümleyle yumruk gibi anlat, sonra tam olarak şunu yaz:
   "A: ... B: ... A mı yoksa B mi? Yoruma yaz." Seçenekler kısa ve net olsun.

Komik yazma kuralları:
- Karakterlere komik, akılda kalan isimler ver (Nuri Bey, Hacer Teyze gibi).
- Genel laflar değil, somut ayrıntılar kullan.
- Abartıyı ve tanıdık Türk kültürü esprilerini kullan.
- Açıklama yapma, esprileri anlatma, göster.

Sadece düz yazı yaz. Başlık, madde işareti, yıldız, emoji, parantez içi not yazma.
Metin sesli okunacak.
"""

metin = None
for deneme in range(5):
    for model in MODELLER:
        try:
            print(f"{model} deneniyor...", flush=True)
            cevap = client.models.generate_content(model=model, contents=komut)
            metin = cevap.text
            break
        except Exception as e:
            print(f"{model} hata verdi: {str(e)[:300]}", flush=True)
    if metin:
        break
    bekleme = 60 * (deneme + 1)
    print(f"{bekleme} saniye bekleyip tekrar deneniyor...", flush=True)
    time.sleep(bekleme)

if not metin:
    raise SystemExit("Hikaye uretilemedi")

metin = metin.replace("*", "").replace("#", "").strip()
print(metin, flush=True)

with open("bolum.txt", "w", encoding="utf-8") as f:
    f.write(metin)
