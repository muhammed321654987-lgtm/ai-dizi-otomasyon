import os
import random
import time
from google import genai
from google.genai import types

TUR = "korku"  # istersen "komedi" yaz

MODELLER = ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(timeout=90000),
)

ORTAMLAR = [
    "eski bir apartmanın asansörü", "gece yarısı son otobüs", "köydeki ıssız bir ev",
    "nöbetçi eczane", "boş bir okul koridoru", "gece vardiyası",
    "babaannenin kapalı odası", "yağmurlu bir gecede otopark",
]
ortam = random.choice(ORTAMLAR)

if TUR == "korku":
    tur_tarifi = (
        "gerilimli, ürpertici bir korku hikayesi. Gerçekçi ve sade olsun, "
        "absürt ya da komik olmasın. Gizemli bir ayrıntı ve giderek artan bir tedirginlik olsun"
    )
else:
    tur_tarifi = "komedi hikayesi. Gerçekçi karakterler, tanıdık Türk kültürü esprileri olsun"

komut = f"""
Türkçe, kısa bir hikaye bölümü yaz: {tur_tarifi}. Ortam: {ortam}.
Yaklaşık 100 kelime olsun. Cümleler kısa olsun, anlatıcı sanki izleyiciye birinci tekil kişiyle anlatıyormuş gibi konuşsun.

Kurallar:
- İlk cümle hemen merak uyandırsın.
- Hikaye tek bir olayı anlatsın, kısa ve net olsun.
- Bölüm, kahramanı zor bir ikilemde bırakarak bitsin. İki seçenek de riskli ama cazip olsun.
- Son cümle tam olarak şu olsun: "A: ... B: ... A mı yoksa B mi? Yoruma yaz." Seçenekler kısa ve net olsun.
- Sadece düz yazı yaz. Başlık, madde işareti, yıldız, emoji, parantez içi not yazma. Metin sesli okunacak.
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
