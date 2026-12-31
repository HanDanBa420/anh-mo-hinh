# -*- coding: utf-8 -*-
"""Phan loai anh pose bang mat (so = thu tu trong _work/pose/ds.json) -> _work/pose/app/<i>.jpg + ds.js"""
import json,os
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
from PIL import Image,ImageOps
os.chdir(os.path.join(_GOC, r"_work\pose")); ds=json.load(open("ds.json",encoding="utf-8")); GOC=_GOC
R=lambda *a:[i for x in a for i in (range(x[0],x[1]+1) if isinstance(x,tuple) else [x])]
bo=set(R(0,7,19,33,46,60,71,86,95,107,122,136,149,175,181,185,188,232,235,241,242))
vk={"sung":R((20,32),(96,121)),"ngam":R((137,148)),"phao":R((166,169),(209,231),(237,240),(243,246)),"kiem":R((8,18),(34,45),(61,70),(170,174),178,179,186,(194,208),233,234,236),"giao":R((47,59),(123,135),(150,165),176,177,182,183,184,187),"bua":R((72,85)),"dan":R((87,94)),"khong":R((1,6),180,(189,193))}
td={"nam":R(13,26,28,103,115),"quy":R(8,12,23,31,58,64,65,94,99,101,104,106,119,(142,146),162,195,196),"bay":R((1,6),17,24,29,30,36,42,50,51,54,55,68,72,73,74,79,81,102,111,112,114,116,120,126,127,131,132,147,(154,156),(166,174),180,191,194,206,207,208,(218,220),225,(233,234),(236,240),(243,246)),"thap":R((9,11),(14,16),18,35,37,38,39,43,49,53,61,62,63,66,67,89,90,91,92,100,105,117,118,129,178,179,183,190,(197,203),(209,217),221,223,224,227,230,231)}
os.makedirs("app",exist_ok=True); ra=[]
for i,f in enumerate(ds):
    if i in bo: continue
    v=[k for k,x in vk.items() if i in x]; assert len(v)==1,(i,v); t=[k for k,x in td.items() if i in x]; assert len(t)<2,(i,t)
    ra.append({"i":i,"l":"f" if 19<=i<=165 else "r","v":v[0],"t":(t or ["dung"])[0]})
    o="app/%d.jpg"%i
    if not os.path.exists(o):
        m=ImageOps.exif_transpose(Image.open(os.path.join(GOC,f))).convert("RGB"); m.thumbnail((640,860),Image.LANCZOS); m.save(o,quality=74,optimize=True)
    w,h=Image.open(o).size
    if w>h*1.05: ra[-1]["n"]=1            # anh ngang
open("app/ds.js","w").write("window.POSE="+json.dumps(ra,separators=(",",":")))
print(len(ra),sum(os.path.getsize("app/"+x) for x in os.listdir("app"))//1024,"KB")
