import asyncio
import os
import re
import subprocess
import time
import wave

import edge_tts
from google import genai
from google.genai import types

GEMINI_SES = "Puck"  # diger secenekler: Kore, Fenrir, Leda, Zephyr
TTS_MODEL = "gemini-3.1-flash-tts-preview"
EDGE_SES = "tr-TR-EmelNeural"

STIL = (
    "Read the following Turkish text like a lively, energetic cartoon narrator. "
    "Be expressive and funny: let your pitch rise and fall, speed up in exciting "
    "moments, slow down slightly at suspenseful moments, and ask the final question "
    "with excitement. Keep pauses between sentences very short. "
    "Only speak the text, nothing else"
)


def gemini_ses(metin):
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(timeout=120000),
    )
    ayar = types.GenerateContentConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=GEMINI_SES)
            )
        ),
    )
    for deneme in range(3):
        try:
            print(f"Gemini TTS deneniyor ({deneme + 1})...", flush=True)
            cevap = client.models.generate_content(
                model=TTS_MODEL, contents=f"{STIL}:\n\n{metin}", config=ayar
            )
            pcm = cevap.candidates[0].content.parts[0].inline_data.data
            with wave.open("ham.wav", "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(pcm)
            return "ham.wav"
        except Exception as e:
            print(f"Gemini TTS hata: {str(e)[:300]}", flush=True)
            time.sleep(15 * (deneme + 1))
    return None


def ayarla(cumle):
    if cumle.endswith("?"):
        return "+5%", "+10Hz", 0.05
    if cumle.endswith("!"):
        return "+12%", "+6Hz", 0.05
    if cumle.endswith("...") or cumle.endswith("…"):
        return "-8%", "-2Hz", 0.2
    return "+3%", "+2Hz", 0.03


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

# bastaki/sondaki ve cumle aralarindaki uzun sessizlikleri kisalt
subprocess.run(
    ["ffmpeg", "-y", "-i", ham, "-af",
     "silenceremove=start_periods=1:start_threshold=-45dB:"
     "stop_periods=-1:stop_duration=0.2:stop_threshold=-45dB:stop_silence=0.08",
     "-c:a", "libmp3lame", "-q:a", "3", "ses.mp3"],
    check=True, capture_output=True)
print("ses.mp3 hazir", flush=True)
