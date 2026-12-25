"""Trich khung hinh tu video mau de phan tich mau.
Moi video lay ~1 khung / 3 giay (toi da 40 khung), luu vao _work/frames/<ten video>/"""
import os, subprocess, re, sys
import imageio_ffmpeg

ROOT = r"G:\anh mo hinh"
SRC = os.path.join(ROOT, "mau video")
OUT = os.path.join(ROOT, "_work", "frames")
ff = imageio_ffmpeg.get_ffmpeg_exe()

def duration(p):
    r = subprocess.run([ff, "-hide_banner", "-i", p], capture_output=True, text=True, errors="ignore").stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

for f, p in sorted((f_, os.path.join(d_, f_)) for d_, _, fs_ in os.walk(SRC) for f_ in fs_):
    if not f.lower().endswith((".mp4", ".mov", ".mkv", ".webm")):
        continue
    name = os.path.splitext(f)[0]
    od = os.path.join(OUT, name)
    os.makedirs(od, exist_ok=True)
    if os.listdir(od):
        continue
    d = duration(p)
    n = max(4, min(40, int(d / 3)))
    step = d / (n + 1)
    for i in range(n):
        t = step * (i + 1)
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", p,
                        "-frames:v", "1", "-q:v", "2", os.path.join(od, f"f{i:02d}.jpg")])
    print(f"{name}: {d:.1f}s -> {n} khung")
