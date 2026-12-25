import subprocess, os, imageio_ffmpeg
from PIL import Image, ImageDraw
ff = imageio_ffmpeg.get_ffmpeg_exe(); v = r"G:\anh mo hinh\ket qua\video\MAID_kieu_7655347721603255566_v3.mp4"
info = subprocess.run([ff, "-hide_banner", "-i", v], capture_output=True, text=True, errors="ignore").stderr
print("\n".join(l.strip() for l in info.splitlines() if "Duration" in l or "Stream" in l))
ts = [0.93, 1.83, 2.4, 2.97, 3.6, 4.17, 4.83, 5.43, 6.03, 6.67, 7.3, 7.93, 9.13, 9.73, 10.97, 12.2, 15.2, 17.63, 20.1, 23.17, 24.43, 25.0]
cells = []
for t in ts:
    o = os.path.join(os.environ["TEMP"], "fr.jpg")
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t}", "-i", v, "-frames:v", "1", o], check=True)
    im = Image.open(o); im.thumbnail((170, 302)); cells.append((t, im.copy()))
cols = 11; sh = Image.new("RGB", (cols * 174, 2 * 322), (20, 20, 20)); d = ImageDraw.Draw(sh)
for i, (t, im) in enumerate(cells):
    x, y = (i % cols) * 174, (i // cols) * 322
    sh.paste(im, (x, y + 18)); d.text((x + 3, y + 3), f"{t}s", fill=(255, 230, 0))
sh.save(r"G:\anh mo hinh\_work\maid_v3_check.jpg", quality=88)

