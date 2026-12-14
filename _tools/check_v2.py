import subprocess, os, imageio_ffmpeg
from PIL import Image, ImageDraw
ff = imageio_ffmpeg.get_ffmpeg_exe(); v = r"G:\anh mo hinh\ket qua\video\MAID_kieu_7655347721603255566_v2.mp4"
info = subprocess.run([ff, "-hide_banner", "-i", v], capture_output=True, text=True, errors="ignore").stderr
print("\n".join(l.strip() for l in info.splitlines() if "Duration" in l or "Stream" in l))
ts = [0.5, 0.90, 0.96, 1.8, 1.86, 2.37, 2.43, 2.97, 3.57, 3.63, 4.14, 4.2, 4.8, 5.4, 5.46, 6.0, 6.06, 9.0, 13.0, 20.0, 26.0, 27.2]
cells = []
for t in ts:
    o = os.path.join(os.environ["TEMP"], "fr.jpg")
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t}", "-i", v, "-frames:v", "1", o], check=True)
    im = Image.open(o); im.thumbnail((170, 302)); cells.append((t, im.copy()))
cols = 11; sh = Image.new("RGB", (cols * 174, 2 * 322), (20, 20, 20)); d = ImageDraw.Draw(sh)
for i, (t, im) in enumerate(cells):
    x, y = (i % cols) * 174, (i // cols) * 322
    sh.paste(im, (x, y + 18)); d.text((x + 3, y + 3), f"{t}s", fill=(255, 230, 0))
sh.save(r"G:\anh mo hinh\_work\maid_v2_check.jpg", quality=88)
