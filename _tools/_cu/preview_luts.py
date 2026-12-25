"""Ap tung LUT len vai anh thu bang FFmpeg (kiem tra file .cube doc duoc that), ghep bang so sanh.
Cach dung: python preview_luts.py <anh1> <anh2> ...  -> _work/preview_luts.jpg"""
import os, sys, subprocess, glob, tempfile, shutil
from PIL import Image, ImageDraw
import imageio_ffmpeg

ROOT = r"G:\anh mo hinh"
PRESET = os.path.join(ROOT, "preset")
ff = imageio_ffmpeg.get_ffmpeg_exe()
luts = sorted(glob.glob(os.path.join(PRESET, "*.cube")))
imgs = sys.argv[1:]
tmp = tempfile.mkdtemp()
W = 260
rows = []
for n, src in enumerate(imgs):
    small = os.path.join(tmp, f"in{n}.jpg")
    im = Image.open(src).convert("RGB"); im.thumbnail((W, W * 1.4)); im.save(small, quality=95)
    cells = [("Goc", im)]
    for lut in luts:
        out = os.path.join(tmp, f"o{n}_{os.path.basename(lut)}.png")
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", small, "-vf",
                        f"lut3d=file={os.path.basename(lut)}:interp=tetrahedral", out], cwd=PRESET, check=True)
        cells.append((os.path.basename(lut)[4:-5], Image.open(out).convert("RGB")))
    rows.append(cells)
H = max(c[1].height for r in rows for c in r)
sheet = Image.new("RGB", (len(rows[0]) * (W + 4), len(rows) * (H + 22)), (25, 25, 25))
dr = ImageDraw.Draw(sheet)
for y, r in enumerate(rows):
    for x, (name, im) in enumerate(r):
        sheet.paste(im, (x * (W + 4), y * (H + 22) + 20))
        dr.text((x * (W + 4) + 4, y * (H + 22) + 4), name, fill=(255, 230, 0))
out = os.path.join(ROOT, "_work", "preview_luts.jpg")
sheet.save(out, quality=88)
shutil.rmtree(tmp)
print(out)
