import json
import os
import subprocess

W, H, FPS = 1080, 1920, 30
YAZI_AYARI = (
    "FontName=DejaVu Sans,Bold=1,FontSize=11,PrimaryColour=&H00FFFFFF,"
    "OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=55"
)
# tempoya gore yakinlasma miktari ve gecis suresi
ZOOM = {"hizli": 0.30, "normal": 0.20, "yavas": 0.12}
GECIS = {"hizli": 0.10, "normal": 0.20, "yavas": 0.30}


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
    if ms == 1000:
        ms, t = 0, t + 1
    s = int(t) % 60
    m = (int(t) // 60) % 60
    h = int(t) // 3600
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


with open("sahneler.json", encoding="utf-8") as f:
    sahneler = json.load(f)

# Sahne sureleri: ses.py her sahnenin gercek suresini yazdi. Yoksa metin uzunluguna gore tahmin et.
if all("sure" in s for s in sahneler):
    sureler = [float(s["sure"]) for s in sahneler]
    ses_pencere = [float(s.get("ses_suresi", s["sure"])) for s in sahneler]
else:
    D = ses_suresi("ses.mp3")
    agirlik = [max(len(s["metin"]), 1) for s in sahneler]
    sureler = [D * a / sum(agirlik) for a in agirlik]
    ses_pencere = sureler[:]
print(f"Toplam sure: {sum(sureler):.1f} saniye", flush=True)

# Resmi olmayan sahnelerin suresini onceki (yoksa sonraki) klibe ekle
klipler = []  # [gorsel, sure, tempo]
bekleyen = 0.0
for s, d in zip(sahneler, sureler):
    var = s.get("gorsel") and os.path.exists(s["gorsel"])
    if var:
        klipler.append([s["gorsel"], d + bekleyen, s.get("tempo", "normal")])
        bekleyen = 0.0
    elif klipler:
        klipler[-1][1] += d
    else:
        bekleyen += d
if not klipler:
    raise SystemExit("Hic gorsel yok")

# 1) Her resimden hareketli klip yap (kare sayisini birikimli hesapla ki kayma olmasin)
kumulatif = 0.0
onceki_kare = 0
for i, (gorsel, d, tempo) in enumerate(klipler):
    kumulatif += d
    hedef_kare = int(round(kumulatif * FPS))
    n = max(1, hedef_kare - onceki_kare)
    onceki_kare = hedef_kare
    gercek = n / FPS
    zm = ZOOM.get(tempo, 0.2)
    gecis = min(GECIS.get(tempo, 0.2), gercek / 3)
    if i % 2 == 0:
        z = f"1+{zm}*on/{n}"
    else:
        z = f"{1 + zm}-{zm}*on/{n}"
    vf = (
        "scale=1620:2880:force_original_aspect_ratio=increase,crop=1620:2880,"
        f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={n}:s={W}x{H}:fps={FPS},"
        f"fade=t=in:st=0:d={gecis:.2f},fade=t=out:st={max(gercek - gecis, 0):.2f}:d={gecis:.2f},"
        "format=yuv420p"
    )
    print(f"Klip {i + 1}/{len(klipler)} hazirlaniyor ({gercek:.1f} sn, {tempo})...", flush=True)
    calistir(["ffmpeg", "-y", "-i", gorsel, "-vf", vf, "-frames:v", str(n),
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", f"klip_{i}.mp4"])

with open("klipler.txt", "w") as f:
    for i in range(len(klipler)):
        f.write(f"file 'klip_{i}.mp4'\n")
calistir(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "klipler.txt",
          "-c", "copy", "sessiz.mp4"])

# 2) Altyazi: her sahnenin metni, o sahnenin kendi ses suresine yayilir
parcalar_listesi = []  # (baslangic, bitis, metin)
t0 = 0.0
for s, d, pencere in zip(sahneler, sureler, ses_pencere):
    kelimeler = s["metin"].split()
    parcalar, cur = [], []
    for k in kelimeler:
        cur.append(k)
        if len(cur) >= 3 or k[-1] in ".?!…":
            parcalar.append(" ".join(cur))
            cur = []
    if cur:
        parcalar.append(" ".join(cur))
    agirliklar = []
    for p in parcalar:
        a = len(p)
        if p[-1] in ".?!…":
            a += 4
        agirliklar.append(a)
    toplam_a = sum(agirliklar) or 1
    t = t0
    for p, a in zip(parcalar, agirliklar):
        sure = pencere * a / toplam_a
        parcalar_listesi.append((t, t + sure, p))
        t += sure
    t0 += d

with open("altyazi.srt", "w", encoding="utf-8") as f:
    for i, (b, e, p) in enumerate(parcalar_listesi, start=1):
        f.write(f"{i}\n{zaman(b)} --> {zaman(e)}\n{p}\n\n")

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
