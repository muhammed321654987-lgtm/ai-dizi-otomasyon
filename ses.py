import asyncio
import re
import subprocess
import edge_tts

SES = "tr-TR-EmelNeural"  # erkek sesi için: tr-TR-AhmetNeural

def ayarla(cumle):
    if cumle.endswith("?"):
        return "+0%", "+8Hz", 0.15
    if cumle.endswith("!"):
        return "+10%", "+5Hz", 0.1
    if cumle.endswith("...") or cumle.endswith("…"):
        return "-12%", "-3Hz", 0.4
    return "-3%", "+0Hz", 0.05

async def parca_uret(metin, dosya, rate, pitch):
    k = edge_tts.Communicate(metin, SES, rate=rate, pitch=pitch)
    await k.save(dosya)

def sessizlik(sn, dosya):
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
         "-t", str(sn), "-c:a", "libmp3lame", dosya],
        check=True, capture_output=True)

async def main():
    with open("bolum.txt", encoding="utf-8") as f:
        yazi = f.read()

    cumleler = []
    for paragraf in yazi.split("\n"):
        paragraf = paragraf.strip()
        if not paragraf:
            continue
        parcalar = re.split(r"(?<=[.!?…])\s+", paragraf)
        parcalar = [p for p in parcalar if p.strip()]
        for i, p in enumerate(parcalar):
            son = i == len(parcalar) - 1
            cumleler.append((p, son))

    liste = []
    for n, (cumle, paragraf_sonu) in enumerate(cumleler):
        rate, pitch, bekle = ayarla(cumle)
        if paragraf_sonu:
            bekle += 0.2
        ses_dosya = f"p{n}.mp3"
        sil_dosya = f"s{n}.mp3"
        await parca_uret(cumle, ses_dosya, rate, pitch)
        sessizlik(bekle, sil_dosya)
        liste.append(ses_dosya)
        liste.append(sil_dosya)

    with open("liste.txt", "w") as f:
        for d in liste:
            f.write(f"file '{d}'\n")

    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "liste.txt",
         "-c:a", "libmp3lame", "-q:a", "3", "ses.mp3"],
        check=True, capture_output=True)

asyncio.run(main())
