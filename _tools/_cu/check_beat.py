import subprocess, os, imageio_ffmpeg, re
from PIL import Image, ImageDraw
ff = imageio_ffmpeg.get_ffmpeg_exe(); v = r"G:\anh mo hinh\ket qua\video\RX78_kieu_7655347721603255566.mp4"
r = subprocess.run([ff, "-hide_banner", "-i", v, "-vf", "select='gt(scene,0.25)',showinfo", "-an", "-f", "null", "-"], capture_output=True, text=True, errors="ignore").stderr
print("diem cat:", [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", r)])
od = r"G:\anh mo hinh\_work\rx_out"; os.makedirs(od, exist_ok=True)
for f in os.listdir(od): os.remove(os.path.join(od, f))
subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", v, "-vf", "fps=2,scale=180:-1", os.path.join(od, "f%03d.jpg")], check=True)
fs = sorted(os.listdir(od)); cols = 10; tw, th = Image.open(os.path.join(od, fs[0])).size
sh = Image.new("RGB", (cols * (tw + 4), ((len(fs) + cols - 1) // cols) * (th + 18)), (20, 20, 20)); d = ImageDraw.Draw(sh)
for i, f in enumerate(fs):
    x, y = (i % cols) * (tw + 4), (i // cols) * (th + 18)
    sh.paste(Image.open(os.path.join(od, f)), (x, y + 16)); d.text((x + 3, y + 2), f"{i*0.5:.1f}s", fill=(255, 230, 0))
sh.save(r"G:\anh mo hinh\_work\rx_out_sheet.jpg", quality=88)
