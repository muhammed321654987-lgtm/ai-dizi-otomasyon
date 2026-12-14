import json
import os
import subprocess

W, H, FPS = 1080, 1920, 30
YAZI_AYARI = (
    "FontName=DejaVu Sans,Bold=1,FontSize=11,PrimaryColour=&H00FFFFFF,"
    "OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=55"
)


def calistir(komut):
    r = subprocess.run(komut, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-1500:], flush=True)
        raise subprocess.CalledProcessError(r.returncode, komut)


def ses_suresi(dosya):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", dosya],
        capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def zaman(t):
    t = max(t, 0)
    ms = int(round((t - int(t)) * 1000))
    s = int(t) % 60
    m = (int(t) // 60) % 60
    h = int(t) // 3600
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


with open("sahneler.json", encoding="utf-8") as f:
    sahneler = json.load(f)

D = ses_suresi("ses.mp3") + 0.4
print(f"Ses suresi: {D:.1f} saniye", flush=True)

# Her sahnenin suresi, metin uzunluguna gore
agirlik = [max(len(s["metin"]), 1) for s in sahneler]
toplam = sum(agirlik)
sureler = [D * a / toplam for a in agirlik]

# Resmi olmayan sahnelerin suresini komsu sahneye ekle
klipler = []
bekleyen = 0.0
for s, d in zip(sahneler, sureler):
    var = s.get("gorsel") and os.path.exists(s["gorsel"])
    if var:
        klipler.append([s["gorsel"], d + bekleyen])
        bekleyen = 0.0
    elif klipler:
        klipler[-1][1] += d
    else:
        bekleyen += d
if not klipler:
    raise SystemExit("Hic gorsel yok")

# 1) Her resimden hareketli klip yap
for i, (gorsel, d) in enumerate(klipler):
    n = max(1, int(round(d * FPS)))
    if i % 2 == 0:
        z = f"1+0.22*on/{n}"
    else:
        z = f"1.22-0.22*on/{n}"
    vf = (
        "scale=1620:2880:force_original_aspect_ratio=increase,crop=1620:2880,"
        f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={n}:s={W}x{H}:fps={FPS},"
        f"fade=t=in:st=0:d=0.3,fade=t=out:st={max(d - 0.3, 0):.2f}:d=0.3,"
        "format=yuv420p"
    )
    print(f"Klip {i + 1}/{len(klipler)} hazirlaniyor ({d:.1f} sn)...", flush=True)
    calistir(["ffmpeg", "-y", "-i", gorsel, "-vf", vf, "-frames:v", str(n),
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
              f"klip_{i}.mp4"])

with open("klipler.txt", "w") as f:
    for i in range(len(klipler)):
        f.write(f"file 'klip_{i}.mp4'\n")
calistir(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "klipler.txt",
          "-c", "copy", "sessiz.mp4"])

# 2) Altyazi dosyasi (3 kelimelik parcalar, metin uzunluguna gore zamanlanir)
tam = " ".join(s["metin"].strip() for s in sahneler)
parcalar, cur = [], []
for k in tam.split():
    cur.append(k)
    if len(cur) >= 3 or k[-1] in ".?!…":
        parcalar.append(" ".join(cur))
        cur = []
if cur:
    parcalar.append(" ".join(cur))

def parca_agirlik(p):
    a = len(p)
    if p[-1] in ".?!…":
        a += 6
    elif p[-1] == ",":
        a += 3
    return a

basla = 0.15
aralik = D - 0.4 - basla
agirliklar = [parca_agirlik(p) for p in parcalar]
t = basla
with open("altyazi.srt", "w", encoding="utf-8") as f:
    for i, (p, a) in enumerate(zip(parcalar, agirliklar), start=1):
        sure = aralik * a / sum(agirliklar)
        f.write(f"{i}\n{zaman(t)} --> {zaman(t + sure)}\n{p}\n\n")
        t += sure

# 3) Ses + altyazi + birlestirme
temel = ["ffmpeg", "-y", "-i", "sessiz.mp4", "-i", "ses.mp3"]
cikis = ["-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", "video.mp4"]
try:
    print("Altyazili video hazirlaniyor...", flush=True)
    calistir(temel + ["-vf", f"subtitles=altyazi.srt:force_style='{YAZI_AYARI}'"] + cikis)
except subprocess.CalledProcessError:
    print("Altyazi eklenemedi, altyazisiz video hazirlaniyor...", flush=True)
    calistir(temel + cikis)

print(f"video.mp4 hazir ({os.path.getsize('video.mp4') / 1e6:.1f} MB)", flush=True)
