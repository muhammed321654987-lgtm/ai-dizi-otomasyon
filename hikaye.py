import os
from google import genai

MODEL = "gemini-4-hydrogen"

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

komut = """
Türkçe, komedi türünde, çizgi film tarzında bir hikaye bölümü yaz. Yaklaşık 400 kelime olsun.

Kurallar:
- İlk cümle izleyiciyi hemen yakalasın (tuhaf bir olay, şaşırtıcı bir durum).
- Hikaye hızlı ilerlesin, olaylar birbirini kovalasın, her paragrafta yeni bir sürpriz olsun.
- Karakterlerin adları, tanıdık Türk kültürü esprileri (mahalle, çay, komşular, düğün, otobüs vb.) ve komik diyaloglar olsun.
- Bölüm, kahramanı gerçekten zor bir ikilemde bırakarak bitsin. İki seçenek de hem komik hem riskli olsun, ikisi de cazip gelsin.
- Son iki cümle şöyle olsun: önce kahramanın ne yapacağını bilemediğini anlat, sonra izleyiciye sor: "A mı yoksa B mi? Yoruma yaz." Seçenekleri A ve B diye açıkça yaz.
- Sadece düz yazı olsun. Başlık, madde işareti, yıldız, emoji, parantez içi açıklama yazma. Çünkü metin sesli okunacak.
"""

cevap = client.models.generate_content(model=MODEL, contents=komut)
metin = cevap.text.replace("*", "").replace("#", "").strip()
print(metin)

with open("bolum.txt", "w", encoding="utf-8") as f:
    f.write(metin)
