import subprocess, os, imageio_ffmpeg, re
from PIL import Image, ImageDraw
ff = imageio_ffmpeg.get_ffmpeg_exe(); v = r"G:\anh mo hinh\ket qua\video\slideshow.mp4"
info = subprocess.run([ff, "-hide_banner", "-i", v], capture_output=True, text=True, errors="ignore").stderr
print([l.strip() for l in info.splitlines() if "Duration" in l or "Video:" in l])
ts = [0.2, 1.5, 3.3, 4.5, 6.3, 7.5, 9.3, 11.0, 12.4]
cells = []
for t in ts:
    o = os.path.join(os.environ["TEMP"], f"fr_{t}.jpg")
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", str(t), "-i", v, "-frames:v", "1", o], check=True)
    im = Image.open(o); im.thumbnail((240, 427)); cells.append((t, im))
sh = Image.new("RGB", (len(cells) * 244, 450), (20, 20, 20)); d = ImageDraw.Draw(sh)
for i, (t, im) in enumerate(cells):
    sh.paste(im, (i * 244, 22)); d.text((i * 244 + 4, 4), f"{t}s", fill=(255, 230, 0))
sh.save(r"G:\anh mo hinh\_work\slideshow_frames.jpg", quality=90)
