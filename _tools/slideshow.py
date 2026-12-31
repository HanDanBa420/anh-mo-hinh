"""Ghep anh trong "ghep video/" thanh video 9:16 (1080x1920) co chuyen canh.
- Moi anh: nen mo (cung anh, phong to + lam mo) + anh chinh dat giua -> khong bi cat mat
- Hieu ung Ken Burns: luan phien zoom vao / zoom ra / lia ngang
- Chuyen canh xfade luan phien nhieu kieu
- Nhac: neu trong thu muc co file .mp3/.m4a/.wav/.aac thi tu ghep, cat vua do dai, fade cuoi
- Mau: tuy chon ap LUT (vd --lut B)
Cach dung: python slideshow.py [--giay 3] [--chuyen 0.6] [--lut B] [--ra ten.mp4]
Anh duoc sap theo ten file (01.jpg, 02.jpg...)."""
import os, sys, glob, subprocess, argparse, tempfile, shutil
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np
from PIL import Image, ImageFilter, ImageOps
import imageio_ffmpeg

ROOT = _GOC
SRC = os.path.join(ROOT, "ghep video")
PRESET = os.path.join(ROOT, "preset")
ff = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1080, 1920, 30
TRANSITIONS = ["fade", "slideleft", "circleopen", "smoothup", "dissolve", "wiperight",
               "zoomin", "radial", "slideup", "fadeblack"]

ap = argparse.ArgumentParser()
ap.add_argument("--giay", type=float, default=3.0, help="thoi gian moi anh (giay)")
ap.add_argument("--chuyen", type=float, default=0.6, help="thoi gian chuyen canh (giay)")
ap.add_argument("--lut", default=None, help="ma tong A-F de ap mau (bo trong = giu nguyen)")
ap.add_argument("--ra", default=None, help="ten file xuat")
args = ap.parse_args()

imgs = sorted(p for p in glob.glob(os.path.join(SRC, "*"))
              if p.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))
if len(imgs) < 2:
    sys.exit("Can it nhat 2 anh trong thu muc 'ghep video'")
music = sorted(p for p in glob.glob(os.path.join(SRC, "*")) if p.lower().endswith((".mp3", ".m4a", ".wav", ".aac")))

tmp = tempfile.mkdtemp()
D, T = args.giay, args.chuyen
clip_len = D + T  # moi clip dai them T de chong len clip sau
frames = int(round(clip_len * FPS))


def compose(path, out):
    """Khung 2x (2160x3840) de zoompan muot: nen mo + anh chinh vua khung."""
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    CW, CH = W * 2, H * 2
    bg = ImageOps.fit(im, (CW, CH), Image.LANCZOS).filter(ImageFilter.GaussianBlur(60))
    bg = Image.fromarray((np.asarray(bg) * 0.55).astype(np.uint8))
    fg = im.copy()
    fg.thumbnail((CW, CH), Image.LANCZOS)
    bg.paste(fg, ((CW - fg.width) // 2, (CH - fg.height) // 2))
    bg.save(out, quality=95)


clips = []
for i, p in enumerate(imgs):
    still = os.path.join(tmp, f"s{i:03d}.jpg")
    compose(p, still)
    n = frames
    kind = i % 3
    if kind == 0:   # zoom vao
        z = f"1+0.10*on/{n}"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif kind == 1:  # zoom ra
        z = f"1.10-0.10*on/{n}"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    else:            # lia ngang trai -> phai, zoom co dinh
        z = "1.08"
        x, y = f"(iw-iw/zoom)*on/{n}", "ih/2-(ih/zoom/2)"
    vf = (f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={W}x{H}:fps={FPS},"
          f"format=yuv420p")
    out = os.path.join(tmp, f"c{i:03d}.mp4")
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", still,
                    "-vf", vf, "-frames:v", str(n), "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                    "-pix_fmt", "yuv420p", out], check=True)
    clips.append(out)
    print(f"clip {i + 1}/{len(imgs)}: {os.path.basename(p)}")

# noi bang xfade
inputs = []
for c in clips:
    inputs += ["-i", c]
fc, last = [], "[0:v]"
offset = 0.0
for i in range(1, len(clips)):
    offset += clip_len - T
    tr = TRANSITIONS[(i - 1) % len(TRANSITIONS)]
    lab = f"[v{i}]"
    fc.append(f"{last}[{i}:v]xfade=transition={tr}:duration={T}:offset={offset:.3f}{lab}")
    last = lab
total = offset + clip_len
post = []
if args.lut:
    lut = glob.glob(os.path.join(PRESET, f"LUT_{args.lut.upper()}_*.cube"))[0]
    shutil.copy(lut, os.path.join(tmp, "look.cube"))
    post.append("lut3d=file=look.cube:interp=tetrahedral")
post += [f"fade=t=in:st=0:d=0.5", f"fade=t=out:st={total - 0.8:.3f}:d=0.8", "scale=out_range=tv", "format=yuv420p"]
fc.append(f"{last}{','.join(post)}[vout]")

cmd = [ff, "-hide_banner", "-loglevel", "error", "-y"] + inputs
amap = []
if music:
    cmd += ["-i", music[0]]
    ai = len(clips)
    fc.append(f"[{ai}:a]atrim=0:{total:.3f},afade=t=in:st=0:d=0.5,afade=t=out:st={total - 1.5:.3f}:d=1.5[aout]")
    amap = ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
name = args.ra or f"slideshow{'_' + args.lut.upper() if args.lut else ''}.mp4"
out_dir = os.path.join(ROOT, "ket qua", "video")
os.makedirs(out_dir, exist_ok=True)
out = os.path.join(out_dir, name)
cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]"] + amap + \
       ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-r", str(FPS), "-movflags", "+faststart", out]
subprocess.run(cmd, check=True, cwd=tmp)
shutil.rmtree(tmp)
print(f"Xong: {out}  ({total:.1f}s, {len(imgs)} anh, nhac: {os.path.basename(music[0]) if music else 'khong'})")
