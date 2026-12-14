import asyncio
import base64
import os
import re
import subprocess
import time

import edge_tts
from google import genai
from google.genai import types

GEMINI_SES = "Algenib"  # korku icin: Algenib (kisik, kalin), Enceladus (nefesli), Charon, Fenrir
TTS_MODELLER = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
EDGE_SES = "tr-TR-EmelNeural"

STIL = (
    "Low, hushed, suspenseful storyteller. Slow and eerie at creepy details, "
    "whispering at the most frightening moments, speeding up as tension rises. "
    "Natural and human, with real emotion."
)


def gemini_ses(metin):
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(api_version="v1beta", timeout=120000),
    )
    metin = metin.replace("A mı yoksa B mi?", "<short pause> A mı yoksa B mi?")
    for deneme in range(2):
        for model in TTS_MODELLER:
            try:
                print(f"Gemini TTS: {model} deneniyor...", flush=True)
                sonuc = client.interactions.create(
                    model=model,
                    input=[{
                        "type": "user_input",
                        "content": [{
                            "type": "text",
                            "text": metin,
                            "annotations": [{
                                "type": "speech_metadata",
                                "style": STIL,
                            }],
                        }],
                    }],
                    response_format={"type": "audio"},
                    generation_config={"speech_config": [{"voice": GEMINI_SES}]},
                )
                with open("ham.wav", "wb") as f:
                    f.write(base64.b64decode(sonuc.output_audio.data))
                return "ham.wav"
            except Exception as e:
                print(f"{model} hata: {str(e)[:300]}", flush=True)
        time.sleep(20 * (deneme + 1))
    return None


def ayarla(cumle):
    if cumle.endswith("?"):
        return "+0%", "+6Hz", 0.1
    if cumle.endswith("!"):
        return "+8%", "+4Hz", 0.05
    if cumle.endswith("...") or cumle.endswith("…"):
        return "-10%", "-3Hz", 0.3
    return "-5%", "-2Hz", 0.08


async def edge_ses(metin):
    print("edge-tts ile seslendiriliyor...", flush=True)
    cumleler = [c for c in re.split(r"(?<=[.!?…])\s+", metin.replace("\n", " ")) if c.strip()]
    liste = []
    for n, cumle in enumerate(cumleler):
        rate, pitch, bekle = ayarla(cumle)
        await edge_tts.Communicate(cumle, EDGE_SES, rate=rate, pitch=pitch).save(f"p{n}.mp3")
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
             "-t", str(bekle), "-c:a", "libmp3lame", f"s{n}.mp3"],
            check=True, capture_output=True)
        liste += [f"p{n}.mp3", f"s{n}.mp3"]
    with open("liste.txt", "w") as f:
        for d in liste:
            f.write(f"file '{d}'\n")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "liste.txt",
         "-c:a", "libmp3lame", "ham.mp3"],
        check=True, capture_output=True)
    return "ham.mp3"


with open("bolum.txt", encoding="utf-8") as f:
    metin = f.read()

ham = gemini_ses(metin)
if ham is None:
    ham = asyncio.run(edge_ses(metin))

# cumle aralarindaki uzun sessizlikleri kisalt
subprocess.run(
    ["ffmpeg", "-y", "-i", ham, "-af",
     "silenceremove=start_periods=1:start_threshold=-45dB:"
     "stop_periods=-1:stop_duration=0.35:stop_threshold=-45dB:stop_silence=0.2",
     "-c:a", "libmp3lame", "-q:a", "3", "ses.mp3"],
    check=True, capture_output=True)
print("ses.mp3 hazir", flush=True)
