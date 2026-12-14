import os
from google import genai

MODEL = "gemini-4-hydrogen"

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

komut = """
Türkçe, komedi türünde, kısa bir hikaye bölümü yaz (yaklaşık 120 kelime).
Çizgi film tarzında, tanıdık Türk kültürü esprileri olsun.
İlk cümle izleyicinin dikkatini hemen çeksin.
Bölümün sonunda izleyiciye iki seçenek sun:
"A mı yoksa B mi? Yoruma yaz."
"""

cevap = client.models.generate_content(model=MODEL, contents=komut)
print(cevap.text)

with open("bolum.txt", "w", encoding="utf-8") as f:
    f.write(cevap.text)
