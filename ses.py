import asyncio
import base64
import json
import os
import subprocess
import time

import edge_tts
from google import genai
from google.genai import types

GEMINI_SES = "Algenib"  # alternatifler: Charon, Enceladus, Fenrir
TTS_MODELLER = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
EDGE_SES = "tr-TR-AhmetNeural"  # erkek anlatici (yedek)

# Gerilim seviyesine gore okuma tarzi (1 = sakin gundelik ... 5 = panik)
STILLER = {
    1: "Calm, relaxed, natural everyday storyteller voice, warm and conversational.",
    2: "Slightly uneasy, a bit quieter and more attentive, still controlled.",
    3: "Tense and hushed, slower, careful, as if afraid to be heard.",
    4: "Frightened, breathy, near-whispering, voice trembling slightly.",
    5: "Panicked and urgent, breathless, strained, voice cracking with fear.",
}
TEMPO_EK = {
    "hizli": " Faster pace.",
    "normal": "",
    "yavas": " Slower, drawn-out pace.",
}
SON_EK = " Deliver the last question directly to the audience, serious and gripping."

# Sahneler arasi bosluk (saniye): hizli kesimlerde kisa, yavas kisimlarda uzun
ARALIK = {"hizli": 0.05, "normal": 0.15, "yavas": 0.30}
SON_ARALIK = 0.5

EDGE_AYAR = {  # gerilim -> (rate, pitch)
    1: ("+0%", "+0Hz"),
    2: ("-3%", "-2Hz"),
    3: ("-8%", "-4Hz"),
    4: ("-5%", "-6Hz"),
    5: ("+12%", "+4Hz"),
}


def calistir(komut):
    r = subprocess.run(komut, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-800:], flush=True)
        raise subprocess.CalledProcessError(r.returncode, komut)


def sure_olc(dosya):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", dosya],
        capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def gemini_klip(client, metin, stil, dosya):
    # Her model icin tek deneme, uzun beklemek yok
    for model in TTS_MODELLER:
        try:
            sonuc = client.interactions.create(
                model=model,
                input=[{
                    "type": "user_input",
                    "content": [{
                        "type": "text",
                        "text": metin,
                        "annotations": [{"type": "speech_metadata", "style": stil}],
                    }],
                }],
                response_format={"type": "audio"},
                generation_config={"speech_config": [{"voice": GEMINI_SES}]},
            )
            with open(dosya, "wb") as f:
                f.write(base64.b64decode(sonuc.output_audio.data))
            return True
        except Exception as e:
            print(f"{model} hata: {str(e)[:250]}", flush=True)
    return False


def edge_klip(metin, gerilim, tempo, dosya):
    rate, pitch = EDGE_AYAR.get(gerilim, ("+0%", "+0Hz"))
    ek = {"hizli": 8, "yavas": -8}.get(tempo, 0)
    rate = f"{int(rate.replace('%', '')) + ek:+d}%"
    asyncio.run(edge_tts.Communicate(metin, EDGE_SES, rate=rate, pitch=pitch).save(dosya))
    return True


def kirp(giris, cikis):
    # bastaki ve sondaki sessizligi kirp, 24 kHz mono wav yap
    calistir(["ffmpeg", "-y", "-i", giris, "-af",
              "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
              "silenceremove=start_periods=1:start_threshold=-45dB,areverse",
              "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", cikis])


def sessizlik(sn, dosya):
    calistir(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
              "-t", f"{sn:.3f}", "-c:a", "pcm_s16le", dosya])


with open("sahneler.json", encoding="utf-8") as f:
    sahneler = json.load(f)

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(api_version="v1beta", timeout=45000),
)

liste = []
hata_serisi = 0  # ust uste kac sahnede Gemini sesi basarisiz oldu
for i, s in enumerate(sahneler):
    t_basla = time.time()
    gerilim = int(s.get("gerilim", 3))
    tempo = s.get("tempo", "normal")
    son_sahne = i == len(sahneler) - 1
    stil = STILLER.get(gerilim, STILLER[3]) + TEMPO_EK.get(tempo, "") + (SON_EK if son_sahne else "")
    ham = f"ham_{i}.bin"
    print(f"Sahne {i + 1}/{len(sahneler)} seslendiriliyor (gerilim {gerilim}, tempo {tempo})...", flush=True)
    ok = False
    if hata_serisi < 2:
        ok = gemini_klip(client, s["metin"], stil, ham)
        hata_serisi = 0 if ok else hata_serisi + 1
    if not ok:
        print("Gemini sesi alinamadi, bu sahne edge-tts ile okunuyor", flush=True)
        edge_klip(s["metin"], gerilim, tempo, ham)
    klip = f"klip_{i}.wav"
    kirp(ham, klip)
    aralik = SON_ARALIK if son_sahne else ARALIK.get(tempo, 0.15)
    sil = f"bosluk_{i}.wav"
    sessizlik(aralik, sil)
    s["ses_suresi"] = round(sure_olc(klip), 3)
    s["sure"] = round(s["ses_suresi"] + aralik, 3)
    liste += [klip, sil]
    print(f"  tamam ({time.time() - t_basla:.0f} sn)", flush=True)

with open("liste.txt", "w") as f:
    for d in liste:
        f.write(f"file '{d}'\n")
calistir(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "liste.txt",
          "-c:a", "libmp3lame", "-q:a", "3", "ses.mp3"])

with open("sahneler.json", "w", encoding="utf-8") as f:
    json.dump(sahneler, f, ensure_ascii=False, indent=2)

toplam = sum(s["sure"] for s in sahneler)
print(f"ses.mp3 hazir, toplam {toplam:.1f} saniye", flush=True)
