import json, os
from PIL import Image, ImageDraw
R = r"G:\anh mo hinh"
c = json.load(open(os.path.join(R, "_work", "clusters.json"), encoding="utf-8"))
mem = [m for m in c["nhom"]["A"]["thanh_vien"] if not m.endswith(".mp4")]
_P = {f: os.path.join(d, f) for d, _, fs in os.walk(os.path.join(R, "mau")) for f in fs}  # mau da xep vao thu muc con
cells = []
for i, m in enumerate(mem):
    im = Image.open(_P[m]).convert("RGB"); im.thumbnail((160, 160))
    cell = Image.new("RGB", (160, 180), (40, 40, 40)); cell.paste(im, ((160 - im.width)//2, 0))
    ImageDraw.Draw(cell).text((4, 165), str(i), fill=(255, 255, 0)); cells.append(cell)
cols = 11; rows = (len(cells) + cols - 1)//cols
sh = Image.new("RGB", (cols*162, rows*182))
for i, t in enumerate(cells): sh.paste(t, ((i % cols)*162, (i//cols)*182))
sh.save(os.path.join(R, "_work", "nhom", "A_danhso.jpg"), quality=85)
for i, m in enumerate(mem): print(i, m)
