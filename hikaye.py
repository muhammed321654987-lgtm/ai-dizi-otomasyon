import os
import time
from google import genai
from google.genai import types

MODELLER = ["gemini-3.5-flash-lite", "gemini-4-hydrogen"]

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(timeout=60000),
)

komut = """
Türkçe, komedi türünde, çizgi film tarzında çok kısa bir hikaye bölümü yaz. Yaklaşık 80 kelime olsun, en fazla 9 cümle.

Kurallar:
- İlk cümle izleyiciyi hemen yakalasın (tuhaf bir olay, şaşırtıcı bir durum).
- Hikaye çok hızlı ilerlesin: tek bir olay, tek bir sürpriz ve hemen ikilem. Gereksiz tasvir yapma.
- Karakterlerin adları, tanıdık Türk kültürü esprileri (mahalle, çay, komşular, düğün, otobüs vb.) ve komik diyaloglar olsun.
- Bölüm, kahramanı gerçekten zor bir ikilemde bırakarak bitsin. İki seçenek de hem komik hem riskli olsun, ikisi de cazip gelsin.
- Son iki cümle şöyle olsun: önce kahramanın ne yapacağını bilemediğini anlat, sonra izleyiciye sor: "A mı yoksa B mi? Yoruma yaz." Seçenekleri A ve B diye açıkça yaz.
- Sadece düz yazı olsun. Başlık, madde işareti, yıldız, emoji, parantez içi açıklama yazma. Çünkü metin sesli okunacak.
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
