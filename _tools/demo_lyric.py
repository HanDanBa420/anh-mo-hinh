# -*- coding: utf-8 -*-
import sys, json, os, subprocess
sys.path.insert(0, r"G:\anh mo hinh\_tools")
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageOps
import imageio_ffmpeg, lyric as LY
SP = os.path.dirname(os.path.abspath(__file__))
V = r"H:\Wondershare UniConverter 15\Converted\YTSave.to_YouTube_Media_U38-9iHDxKo_STRANGER-THAN-HEAVEN-Main-Theme-Lyric-Video_002_1080p(1).mp4"
W, H, FPS = 1080, 1920, 30
plan = json.load(open(r"G:\anh mo hinh\_work\plan_tactical_maid_20s_stupid.json", encoding="utf-8"))
ps = [p for p in plan["anh"] if "cx" in p]
cau = json.load(open(SP + r"\loi.json", encoding="utf-8"))["cau"]
DOAN = json.load(open(SP + r"\doan.json"))          # [[kieu, t0, t1], ...]
thu = len(sys.argv) > 1 and sys.argv[1] == "thu"

def anh(p):
    im = ImageOps.exif_transpose(Image.open(os.path.join(plan["thu_muc"], p["file"]))).convert("RGB")
    w, h = im.size; cw = min(w, h * 9 / 16) * 0.92; ch = cw * 16 / 9
    x = min(max(p["cx"] * w - cw / 2, 0), w - cw); y = min(max(p["cy"] * h - ch * 0.36, 0), h - ch)
    return np.asarray(im.crop((int(x), int(y), int(x + cw), int(y + ch))).resize((1200, 2134), Image.LANCZOS))

def mat_na(a):
    from rembg import new_session, remove
    global SS
    try: SS
    except NameError: SS = new_session("isnet-anime")
    return np.asarray(remove(Image.fromarray(a), session=SS, only_mask=True), np.float32) / 255

def zoom(a, z):                                      # z 1..1.1
    h, w = a.shape[:2]; s = W / (w / z); s = max(s, H / (h / z))
    M = np.float32([[s, 0, W / 2 - s * w / 2], [0, s, H / 2 - s * h / 2]])
    return cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

tg = [json.loads(json.dumps(c)) for c in cau]
tmp = []
ten = [LY.KIEU[d[0]] for d in DOAN]
fnt = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 46)
out = SP + r"\demo_v.mp4"; tong = sum(d[2] - d[1] for d in DOAN)
af = ";".join("[0:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS,afade=t=in:d=0.05,afade=t=out:st=%.3f:d=0.05[a%d]" % (d[1], d[2], d[2] - d[1] - 0.05, i) for i, d in enumerate(DOAN))
af += ";" + "".join("[a%d]" % i for i in range(len(DOAN))) + "concat=n=%d:v=0:a=1[a]" % len(DOAN)
RA = r"G:\anh mo hinh\ket qua\video\DEMO_lyric_4_kieu.mp4"
if not thu:
    pr = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-i", V, "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-filter_complex", af, "-map", "1:v", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", RA], stdin=subprocess.PIPE)
k = 0; tam = []
for i, (kieu, t0, t1) in enumerate(DOAN):
    L = LY.Lyric(cau, kieu, W, H)
    cs = [c for c in L.cau if t0 - 0.05 <= c["t0"] < t1]
    moc = [t0] + [c["t0"] for c in cs[1:]] + [t1]    # doi anh theo cau
    A = [anh(ps[(k + j) % len(ps)]) for j in range(len(moc) - 1)]; k += len(A)
    MN = [mat_na(a) for a in A] if kieu == "sau" else None
    if thu:
        ts = [(moc[j] + 0.12, j) for j in range(len(A))] + [(cs[j]["het"] - 0.12 if j < len(cs) else moc[j + 1] - 0.1, j) for j in range(len(A))]
    else:
        ts = [(t0 + f / FPS, None) for f in range(int(round((t1 - t0) * FPS)))]
    for t, j in ts:
        if j is None: j = max(x for x in range(len(A)) if moc[x] <= t + 1e-6)
        z = 1.02 + 0.06 * (t - moc[j]) / max(0.5, moc[j + 1] - moc[j])
        fr = L.ve(zoom(A[j], z), t, zoom(MN[j], z) if MN else None, 0.36)
        im = Image.fromarray(fr); d = ImageDraw.Draw(im)
        d.text((40, 1840), "%02d  %s" % (i + 1, ten[i]), font=fnt, fill=(255, 220, 0), stroke_width=3, stroke_fill=(0, 0, 0))
        if thu: tam.append(im.resize((270, 480)))
        else: pr.stdin.write(np.asarray(im).tobytes())
if thu:
    n = 8; s = Image.new("RGB", (270 * n, 480 * ((len(tam) + n - 1) // n)))
    for q, im in enumerate(tam): s.paste(im, (270 * (q % n), 480 * (q // n)))
    s.save(SP + r"\thu.jpg", quality=88); print(len(tam), s.size)
else:
    pr.stdin.close(); pr.wait(); print(RA, round(tong, 1))
