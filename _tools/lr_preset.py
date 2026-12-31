"""Preset Lightroom (.xmp) + LUT gan dung (.cube) chep tu cac bai huong dan Douyin (huong dan/3 chinh anh - hau ky).
  python lr_preset.py tao                    -> ghi preset/lightroom/*.xmp, preset/lightroom/preset_mo_hinh_douyin.zip, preset/LUT_L.. .cube
  python lr_preset.py so_sanh <anh1> [anh2]  -> anh so sanh danh so (goc + tung LUT) vao ket qua/preset
  python lr_preset.py demo <anh1> [anh2]     -> video demo quet truoc/sau + bang so sanh mo phong day du
  python lr_preset.py demo_tat_ca <anh..>    -> demo ca 19 preset: bo cu A-K so 1-11, bo moi L-S so MOI 1-8
XMP giu DUNG thong so trong anh chup man hinh (ca ket cau, ro net, khu suong, lam net, khu nhieu, vien toi, hat).
LUT chi gan dung phan mau + sang toi (phoi sang, tuong phan, vung sang/toi, trang/den, nhiet do mau, do bao hoa);
ket cau, ro net, lam net, khu nhieu, vien toi, hat thi LUT khong lam duoc. Khu suong chi gan dung phan toan cuc."""
import os, sys, uuid, zipfile
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRESET = os.path.join(ROOT, "preset")
LR_DIR = os.path.join(PRESET, "lightroom")
NHOM = "Mo hinh Douyin"
N = 33

# Thong so doc tu anh chup man hinh Lightroom mobile. Khoa ngan:
# exp con hl sh wh bl | temp tint vib sat | tex cla dhz | vig=(so luong, diem giua, lam mem, do tron, vung sang)
# grain=(so luong, kich thuoc, do tho) | sharp=(so luong, ban kinh, chi tiet, mat na)
# nr=(khu nhieu sang, chi tiet, tuong phan) | cnr=(khu nhieu mau, chi tiet, do muot) | ca=True: xoa sac sai
PRESETS = {
    "L": dict(ten="mot_chin_nam_sang_trong", tac_gia="一九年", bai="7662665874642259306",
              mo_ta="Robot trang/vang tren nen xam sang: ha bong, ro net manh, mau dam, hat nhe",
              exp=0.04, con=-6, hl=-16, sh=-21, temp=-15, tint=12, vib=-24, sat=56,
              tex=44, cla=47, dhz=7, vig=(-10, 60, 95, 43, 0), grain=(21, 5, 50),
              sharp=(61, 1.0, 25, 0), nr=(28, 32, 0), cnr=(31, 100, 31)),
    "M": dict(ten="tieu_lo_ket_cau_manh", tac_gia="小露UU", bai="7684255401379063289",
              mo_ta="Robot toi tren tuong xam: nang bong toi, ket cau rat manh, mau tram ma dam",
              exp=-0.18, con=29, hl=-12, sh=54, wh=27, bl=-4, temp=2, tint=6, vib=-57, sat=58,
              tex=93, cla=19, dhz=15, vig=(-20, 29, 50, 91, 0)),
    "N": dict(ten="ly_bach_mem_min", tac_gia="李白", bai="7685465215236149903",
              mo_ta="Nen xam studio: toi nhe, mo bong, den sau, da min (ro net am), khu nhieu manh",
              exp=-0.40, con=16, hl=-30, sh=48, wh=42, bl=-46, temp=-5, tint=6, vib=-15, sat=50,
              tex=60, cla=-49, dhz=6, sharp=(67, 1.3, 42, 0), nr=(31, 57, 8), cnr=(92, 90, 96)),
    "O": dict(ten="ban_lam_can_sang", tac_gia="板蓝根", bai="7686776263989712485",
              mo_ta="Nen xam toi: sang len 1/3 stop, giu mau goc, ket cau vua, vien toi rat mem",
              exp=0.33, con=4, hl=-6, sh=15, wh=19, bl=-17,
              tex=39, cla=-22, dhz=8, vig=(-11, 91, 100, 100, 0),
              sharp=(64, 1.0, 34, 0), nr=(29, 34, 0)),
    "P": dict(ten="mo_luc_tuong_phan", tac_gia="模力耗尽", bai="7693839138064133605",
              mo_ta="Robot do/trang anh den gat: toi, tuong phan cao, lam net manh, khu nhieu manh",
              exp=-0.50, con=40, hl=-16, sh=26, wh=-7, bl=-26, temp=-7, tint=15, vib=-19, sat=17,
              tex=-31, cla=30, dhz=0, vig=(-12, 50, 50, 50, 6),
              sharp=(112, 0.9, 75, 0), nr=(95, 70, 0), cnr=(92, 51, 96)),
    "Q": dict(ten="tri_tu_trong_trong", tac_gia="知子", bai="7495244068897836325",
              mo_ta="Robot trang tren ke: ha vung sang rat manh, net va trong (khu suong +23)",
              exp=-0.29, con=33, hl=-76, sh=-11, wh=38, bl=-20, temp=4, tint=13, vib=-24, sat=18,
              tex=62, cla=33, dhz=23, sharp=(105, 1.0, 25, 0)),
    "R": dict(ten="mat_ly_toi_diu", tac_gia="蜜璃酱", bai="7568855213731602938",
              mo_ta="RX-78 nen toi: giam tuong phan, trang sang den sau, mau dam vua, xoa sac sai",
              exp=-0.50, con=-31, hl=-17, sh=16, wh=47, bl=-36, tint=-5, vib=-27, sat=46,
              tex=4, cla=27, dhz=13, vig=(-17, 37, 50, 0, 0), sharp=(40, 2.1, 37, 0), ca=True,
              ghi_chu="So luong lam net bi che trong anh, de mac dinh 40; nhiet do mau khong thay, de 0"),
    "S": dict(ten="viet_mau_ruc", tac_gia="SnapTik", bai="7530568754204314898",
              mo_ta="Cong thuc tieng Viet cu: nang bong, mau ruc (bao hoa +74, rung dong -100), vien toi",
              exp=-0.42, con=38, hl=-14, sh=57, wh=34, bl=0, temp=11, tint=28, vib=-100, sat=74,
              tex=9, cla=8, dhz=16, vig=(-39, 0, 33, 90, 0)),
    # 2026-12-31: hoc tu dot bai huong dan moi
    "U": dict(ten="nen_den_gat", tac_gia="小小没话说", bai="7651966088175321329",
              mo_ta="Nen den: toi han, vung sang noi, lanh, ket cau manh",
              exp=-1.34, con=29, hl=68, sh=-50, wh=42, bl=-28, temp=-20, vib=-33, sat=24,
              tex=40, cla=60, dhz=-30, sharp=(91, 2.0, 85, 72),
              lut_exp=-0.75),   # LUT ha it hon XMP: anh von toi ma ha 1.34 stop thi mat mo hinh
    "V": dict(ten="trong_lanh_chi_tiet", tac_gia="湖南李市民", bai="7719512611812903653",
              mo_ta="Giam tuong phan, trang keo cao, hoi lanh, ket cau rat manh",
              exp=-0.61, con=-62, hl=-17, sh=24, wh=65, bl=0, temp=-10, tint=5, vib=-23, sat=20,
              tex=75, cla=47, dhz=17, vig=(-6, 34, 50, 0, 0), sharp=(68, 1.0, 25, 0)),
    "W": dict(ten="ruc_lanh_giu_sang", tac_gia="灰尘铺满了", bai="7674630051921769306",
              mo_ta="Ha vung sang rat manh, mau dam, hoi lanh, xanh duong sau",
              exp=0.06, con=6, hl=-93, sh=23, wh=39, bl=-32, temp=-10, tint=2, vib=-28, sat=41,
              tex=34, cla=11, sharp=(83, 1.0, 25, 0), nr=(48, 50, 0),
              ghi_chu="Bai goc con keo rieng mau xanh duong: bao hoa +51, do sang -7"),
    "X": dict(ten="mo_mang_tim", tac_gia="薛定猫", bai="7703136045067408762",
              mo_ta="Sang, mem, den nang len, toi nga tim, sang nga xanh. Gan dung bai Photoshop",
              exp=0.28, con=-7, hl=-10, sh=20, wh=10, temp=-22, tint=9, vib=5, sat=-5,
              tex=10, cla=-45, vig=(-8, 50, 50, 0, 0), grain=(16, 25, 50),
              nang=0.07, nhuom=((0.05, -0.02, 0.05), (-0.02, 0.0, 0.05)), chi_lut=True),
}


# ---------------- XMP Lightroom ----------------
def _f(v, dec=0):
    s = f"{v:.{dec}f}" if dec else str(int(round(v)))
    return s if s.startswith("-") or float(s) == 0 else "+" + s


def xmp_text(k):
    p = PRESETS[k]
    ten_lr = f"{k} - {p['tac_gia']} ({p['ten'].replace('_', ' ')})"
    a = {
        "PresetType": "Normal", "Cluster": "", "UUID": uuid.uuid5(uuid.NAMESPACE_URL, "anh-mo-hinh/" + k + p["bai"]).hex.upper(),
        "SupportsAmount": "False", "SupportsColor": "True", "SupportsMonochrome": "True",
        "SupportsHighDynamicRange": "True", "SupportsNormalDynamicRange": "True",
        "SupportsSceneReferred": "True", "SupportsOutputReferred": "True",
        "CameraModelRestriction": "", "Copyright": "", "ContactInfo": "",
        "Version": "15.0", "ProcessVersion": "11.0",
        "Exposure2012": _f(p.get("exp", 0), 2), "Contrast2012": _f(p.get("con", 0)),
        "Highlights2012": _f(p.get("hl", 0)), "Shadows2012": _f(p.get("sh", 0)),
        "Whites2012": _f(p.get("wh", 0)), "Blacks2012": _f(p.get("bl", 0)),
        "Texture": _f(p.get("tex", 0)), "Clarity2012": _f(p.get("cla", 0)), "Dehaze": _f(p.get("dhz", 0)),
        "Vibrance": _f(p.get("vib", 0)), "Saturation": _f(p.get("sat", 0)),
    }
    if p.get("temp", 0) or p.get("tint", 0):   # anh JPG/HEIC: thanh truot tuong doi -100..100
        a["IncrementalTemperature"] = _f(p.get("temp", 0))
        a["IncrementalTint"] = _f(p.get("tint", 0))
    if "vig" in p:
        am, mid, fe, ro, hi = p["vig"]
        a.update(PostCropVignetteAmount=_f(am), PostCropVignetteMidpoint=str(mid), PostCropVignetteFeather=str(fe),
                 PostCropVignetteRoundness=_f(ro), PostCropVignetteStyle="1", PostCropVignetteHighlightContrast=str(hi))
    if "grain" in p:
        a.update(GrainAmount=str(p["grain"][0]), GrainSize=str(p["grain"][1]), GrainFrequency=str(p["grain"][2]))
    if "sharp" in p:
        s = p["sharp"]
        a.update(Sharpness=str(s[0]), SharpenRadius=_f(s[1], 1), SharpenDetail=str(s[2]), SharpenEdgeMasking=str(s[3]))
    if "nr" in p:
        a.update(LuminanceSmoothing=str(p["nr"][0]), LuminanceNoiseReductionDetail=str(p["nr"][1]),
                 LuminanceNoiseReductionContrast=str(p["nr"][2]))
    if "cnr" in p:
        a.update(ColorNoiseReduction=str(p["cnr"][0]), ColorNoiseReductionDetail=str(p["cnr"][1]),
                 ColorNoiseReductionSmoothness=str(p["cnr"][2]))
    if p.get("ca"):
        a["AutoLateralCA"] = "1"
    a["HasSettings"] = "True"
    attrs = "\n".join(f'   crs:{kk}="{vv}"' for kk, vv in a.items())
    alt = lambda tag, txt: (f"   <crs:{tag}>\n    <rdf:Alt>\n     <rdf:li xml:lang=\"x-default\">{txt}</rdf:li>\n"
                            f"    </rdf:Alt>\n   </crs:{tag}>\n")
    mo_ta = f"{p['mo_ta']}. Nguon: {p['tac_gia']} [{p['bai']}]"
    return ('<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="Adobe XMP Core 7.0-c000 1.000000, 0000/00/00-00:00:00        ">\n'
            ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
            '  <rdf:Description rdf:about=""\n    xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"\n'
            f"{attrs}>\n" + alt("Name", ten_lr) + alt("ShortName", ten_lr) + alt("SortName", ten_lr)
            + alt("Group", NHOM) + alt("Description", mo_ta)
            + "  </rdf:Description>\n </rdf:RDF>\n</x:xmpmeta>\n")


# ---------------- LUT gan dung ----------------
def _lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def _srgb(x):
    x = np.clip(x, 0, None)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def _luma(x):
    return x[..., 0:1] * 0.2126 + x[..., 1:2] * 0.7152 + x[..., 2:3] * 0.0722


def _bell(y, c, w):
    return np.exp(-((y - c) / w) ** 2)


def lut_fn(p):
    def fn(x):
        # 1) phoi sang + can bang trang trong khong gian tuyen tinh
        L = _lin(x) * 2 ** p.get("lut_exp", p.get("exp", 0))
        t, m = p.get("temp", 0) / 100, p.get("tint", 0) / 100
        g = np.array([1 + 0.22 * t, 1 - 0.18 * m, 1 - 0.22 * t])
        g = g / (0.2126 * g[0] + 0.7152 * g[1] + 0.0722 * g[2])
        L = L * g
        L = np.where(L < 0.8, L, 0.8 + 0.2 * np.tanh((L - 0.8) / 0.2))   # vai mem khi qua sang
        x = _srgb(L)
        # 2) sang toi (tuong phan, vung sang/toi, trang/den) theo do sang, giu mau
        y = np.clip(_luma(x), 0, 1)
        k = p.get("con", 0) / 100 * 0.9
        f = y + k * (y - 0.5) * y * (1 - y) * 2
        f = f + p.get("hl", 0) / 100 * 0.16 * _bell(y, 0.75, 0.2) + p.get("sh", 0) / 100 * 0.16 * _bell(y, 0.25, 0.2)
        f = f + p.get("wh", 0) / 100 * 0.10 * _bell(y, 0.95, 0.18) + p.get("bl", 0) / 100 * 0.07 * _bell(y, 0.04, 0.12)
        d = p.get("dhz", 0) / 100
        a = 0.05 * d
        f = (f - a) / (1 - a) if d > 0 else f
        f = np.clip(f, 0, 1)
        x = x * (f + 0.02) / (y + 0.02)
        # 3) do bao hoa + rung dong (vibrance: mau nhat bi anh huong nhieu hon)
        mx, mn = x.max(-1, keepdims=True), x.min(-1, keepdims=True)
        s = np.clip((mx - mn) / np.maximum(mx, 1e-4), 0, 1)
        v = p.get("vib", 0) / 100
        kv = 1 + v * (0.6 * (1 - s) + 0.2)
        ks = 1 + p.get("sat", 0) / 100 * 0.85 + 0.15 * d
        yy = _luma(x)
        x = yy + (x - yy) * ks * kv
        if "nhuom" in p:                       # nhuom rieng vung toi / vung sang
            import lut
            x = lut._split(np.clip(x, 0, 1), *p["nhuom"])
        if "nang" in p:                        # den nang len kieu film
            x = p["nang"] + x * (1 - p["nang"])
        return np.clip(x, 0, 1)
    return fn


def write_cube(k):
    p = PRESETS[k]
    r, g, b = np.meshgrid(*[np.linspace(0, 1, N)] * 3, indexing="ij")
    out = np.clip(lut_fn(p)(np.stack([r, g, b], -1)), 0, 1)
    path = os.path.join(PRESET, f"LUT_{k}_{p['ten']}.cube")
    with open(path, "w") as f:
        f.write(f'TITLE "{k} {p["ten"]}"\n# Gan dung preset Lightroom cua {p["bai"]} (chi mau + sang toi)\n'
                f"LUT_3D_SIZE {N}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n")
        for bi in range(N):
            for gi in range(N):
                for ri in range(N):
                    v = out[ri, gi, bi]
                    f.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
    return path


def tao():
    os.makedirs(LR_DIR, exist_ok=True)
    files = []
    for k, p in PRESETS.items():
        if p.get("chi_lut"):
            print(write_cube(k))
            continue
        fp = os.path.join(LR_DIR, f"{k}_{p['ten']}.xmp")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(xmp_text(k))
        files.append(fp)
        print(fp)
        print(write_cube(k))
    z = os.path.join(LR_DIR, "preset_mo_hinh_douyin.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for fp in files:
            zf.write(fp, os.path.basename(fp))
    print(z)


def so_sanh(paths):
    from PIL import Image, ImageOps, ImageDraw, ImageFont
    import lut
    W = 300
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 22)
    rows = []
    for pth in paths:
        im = ImageOps.exif_transpose(Image.open(pth)).convert("RGB")
        im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
        arr = np.asarray(im)
        tiles = [("0 goc", im)] + [(k + " " + PRESETS[k]["tac_gia"], Image.fromarray(lut.apply(arr, k))) for k in PRESETS]
        rows.append(tiles)
    H = rows[0][0][1].height
    cols = len(rows[0])
    S = Image.new("RGB", (cols * (W + 6), sum(r[0][1].height + 6 for r in rows)), "white")
    y = 0
    for r in rows:
        for i, (lab, t) in enumerate(r):
            S.paste(t, (i * (W + 6), y))
            d = ImageDraw.Draw(S)
            so = lab.split(" ")[0]
            d.rectangle([i * (W + 6), y, i * (W + 6) + 16 * len(so) + 14, y + 30], fill="black")
            d.text((i * (W + 6) + 7, y + 3), so, font=font, fill="yellow")
        y += r[0][1].height + 6
    out_dir = os.path.join(ROOT, "ket qua", "preset")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "so_sanh_preset_douyin%s.jpg" % os.environ.get("DUOI_RA", ""))
    S.save(out, quality=90)
    print(out)


# ---------------- Mo phong day du (de xem truoc, gan giong Lightroom hon LUT) ----------------
MO_TA_VI = {
    "L": "Sáng trắng vàng: hạ bóng, rõ nét mạnh, màu đậm, hạt nhẹ",
    "M": "Kết cấu rất mạnh, nâng bóng tối, màu trầm mà đậm",
    "N": "Đen sâu, da mịn, khử nhiễu mạnh – hợp nền xám studio",
    "O": "Sáng lên nhẹ, giữ màu gốc, viền tối rất mềm",
    "P": "Tối, tương phản cao, làm nét mạnh",
    "Q": "Hạ vùng sáng rất mạnh, trong và nét",
    "R": "Giảm tương phản, trắng sáng, đen sâu",
    "S": "Nâng bóng, màu rực, viền tối đậm",
    "U": "Nền đen: tối hẳn, vùng sáng nổi, lạnh",
    "V": "Dịu tương phản, trắng cao, chi tiết rất rõ",
    "W": "Giữ vùng sáng, màu đậm, hơi lạnh",
    "X": "Mơ màng: sáng, mềm, ám tím nhẹ",
}


def mo_phong(img, k):
    """img uint8 RGB -> uint8 RGB: LUT (mau + sang toi) + ket cau, ro net, khu suong, khu nhieu, lam net, vien toi, hat."""
    import cv2, lut
    p = PRESETS[k]
    H, W = img.shape[:2]
    s = W / 1080
    x = lut.apply(img, k).astype(np.float32) / 255
    bl = lambda a, sg: cv2.GaussianBlur(a, (0, 0), max(sg, 0.3))
    if "nr" in p:
        x = x + (cv2.bilateralFilter(x, 0, 0.06, 3 * s) - x) * (p["nr"][0] / 100 * 0.6)
    Y = _luma(x)[..., 0]
    Y2 = Y + p.get("tex", 0) / 100 * 0.8 * (Y - bl(Y, 5 * s))
    Y2 = Y2 + p.get("cla", 0) / 100 * 0.6 * (Y - bl(Y, 25 * s)) * (4 * Y * (1 - Y))
    Y2 = Y2 + p.get("dhz", 0) / 100 * 0.5 * (Y - bl(Y, 80 * s))
    x = np.clip(x * ((Y2 + 0.01) / (Y + 0.01))[..., None], 0, 1)
    if "sharp" in p:
        a, r = p["sharp"][0], p["sharp"][1]
        x = np.clip(x + p["sharp"][0] / 100 * 0.7 * (x - bl(x, r * s)), 0, 1)
    if "vig" in p:
        am, mid, fe = p["vig"][0], p["vig"][1], p["vig"][2]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        r0, w = 0.3 + 0.9 * mid / 100, 0.1 + 0.9 * fe / 100
        t = np.clip((r - (r0 - w / 2)) / w, 0, 1)
        x = x * (1 + am / 100 * 0.9 * (t * t * (3 - 2 * t)))[..., None]
    if "grain" in p:
        rng = np.random.default_rng(7)
        n = bl(rng.standard_normal((H, W)).astype(np.float32), p["grain"][1] / 100 * 2 * s + 0.5)
        n = n / (n.std() + 1e-6)
        x = x + (p["grain"][0] / 100 * 0.05 * n)[..., None]
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


def _font(path, size):
    from PIL import ImageFont
    return ImageFont.truetype(path, size)


def demo(paths, fps=30):
    """Video doc 1080x1920: moi preset quet tu anh goc sang anh da chinh tren tung anh; kem bang so sanh lon."""
    import subprocess
    from PIL import Image, ImageOps, ImageDraw
    FW, FH, PH, TOP = 1080, 1920, 1440, 240
    f_big = _font("C:/Windows/Fonts/arialbd.ttf", 120)
    f_cn = _font("C:/Windows/Fonts/msyhbd.ttc", 64)
    f_vi = _font("C:/Windows/Fonts/arialbd.ttf", 40)
    f_tag = _font("C:/Windows/Fonts/arialbd.ttf", 34)
    goc = []
    for pth in paths:
        im = ImageOps.exif_transpose(Image.open(pth)).convert("RGB")
        im = ImageOps.fit(im, (FW, PH), Image.LANCZOS)
        goc.append(np.asarray(im))
    out_dir = os.path.join(ROOT, "ket qua", "preset")
    os.makedirs(out_dir, exist_ok=True)

    def khung(photo, k):
        c = Image.new("RGB", (FW, FH), (14, 14, 16))
        c.paste(Image.fromarray(photo), (0, TOP))
        d = ImageDraw.Draw(c)
        if k:
            d.text((50, 50), k, font=f_big, fill=(255, 214, 60))
            d.text((50 + d.textlength(k, font=f_big) + 30, 78), PRESETS[k]["tac_gia"], font=f_cn, fill="white")
            fs = 40
            while d.textlength(MO_TA_VI[k], font=_font("C:/Windows/Fonts/arialbd.ttf", fs)) > FW - 80:
                fs -= 2
            d.text((FW // 2, TOP + PH + 120), MO_TA_VI[k], font=_font("C:/Windows/Fonts/arialbd.ttf", fs),
                   fill=(230, 230, 230), anchor="mm")
        return np.asarray(c)

    ff = __import__("imageio_ffmpeg").get_ffmpeg_exe()
    out = os.path.join(out_dir, "DEMO_preset_douyin.mp4")
    pr = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{FW}x{FH}", "-r", str(fps), "-i", "-", *__import__("clip_fx").XUAT709, "-c:v", "libx264", "-preset", "medium",
                           "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    # mo dau: chu gioi thieu tren anh goc
    c = Image.fromarray(khung(goc[0], None))
    d = ImageDraw.Draw(c)
    d.text((FW // 2, 110), "8 PRESET LIGHTROOM", font=_font("C:/Windows/Fonts/arialbd.ttf", 70), fill=(255, 214, 60), anchor="mm")
    d.text((FW // 2, TOP + PH + 120), "Trái vạch: đã chỉnh  •  Phải vạch: ảnh gốc", font=f_vi, fill="white", anchor="mm")
    intro = np.asarray(c)
    for _ in range(int(1.6 * fps)):
        pr.stdin.write(intro.tobytes())
    sheet = []
    for k in PRESETS:
        row = []
        for g in goc:
            sau = mo_phong(g, k)
            row.append(sau)
            A, B = khung(g, k), khung(sau, k)
            n_wait, n_wipe, n_hold = int(0.35 * fps), int(0.8 * fps), int(0.9 * fps)
            for i in range(n_wait + n_wipe + n_hold):
                t = np.clip((i - n_wait) / n_wipe, 0, 1)
                t = t * t * (3 - 2 * t)
                pos = int(round(t * FW))
                fr = A.copy()
                fr[TOP:TOP + PH, :pos] = B[TOP:TOP + PH, :pos]
                if 0 < pos < FW:
                    fr[TOP:TOP + PH, max(pos - 2, 0):pos + 2] = 255
                fr = Image.fromarray(fr)
                d = ImageDraw.Draw(fr)
                if pos < FW - 160:
                    d.text((FW - 24, TOP + 20), "GỐC", font=f_tag, fill="white", anchor="ra", stroke_width=2, stroke_fill="black")
                if pos > 160:
                    d.text((24, TOP + 20), "SAU", font=f_tag, fill=(255, 214, 60), anchor="la", stroke_width=2, stroke_fill="black")
                pr.stdin.write(np.asarray(fr).tobytes())
        sheet.append((k, row))
    pr.stdin.close()
    pr.wait()
    # bang so sanh lon: moi cot 1 preset, moi hang 1 anh
    TW = 420
    th = lambda a: Image.fromarray(a).resize((TW, round(a.shape[0] * TW / a.shape[1])), Image.LANCZOS)
    cols = [("0", [th(g) for g in goc])] + [(k, [th(a) for a in row]) for k, row in sheet]
    h = cols[0][1][0].height
    S = Image.new("RGB", (len(cols) * (TW + 6), len(goc) * (h + 6)), "white")
    d = ImageDraw.Draw(S)
    for ci, (lab, ims) in enumerate(cols):
        for ri, im in enumerate(ims):
            S.paste(im, (ci * (TW + 6), ri * (h + 6)))
            d.rectangle([ci * (TW + 6), ri * (h + 6), ci * (TW + 6) + 46, ri * (h + 6) + 44], fill="black")
            d.text((ci * (TW + 6) + 23, ri * (h + 6) + 22), lab, font=f_tag, fill=(255, 214, 60), anchor="mm")
    sp = os.path.join(out_dir, "so_sanh_preset_douyin_mo_phong.jpg")
    S.save(sp, quality=90)
    print(out)
    print(sp)


# ---------------- Demo tong hop: bo cu A-K (so 1-11) + bo moi L-S (so rieng MOI 1-8) ----------------
CU = {"A": "Tối điện ảnh", "B": "Xanh lạnh studio", "C": "Tự nhiên tương phản", "D": "Film ấm mơ màng",
      "E": "Nền giấy ấm", "F": "Trắng sáng high-key", "G": "Teal-orange điện ảnh", "H": "Anime rực",
      "I": "Tối ngầu", "J": "Film cổ", "K": "Lạnh kim loại"}
VANG, XANH = (255, 214, 60), (90, 220, 255)


def danh_sach_tat_ca():
    """[(nhan so, chu LUT, ten hien thi, mo ta, mau, la_moi)]"""
    ds = [(str(i + 1), k, f"{k} · {v}", "Bộ cũ · chỉ đổi màu và sáng tối", VANG, False) for i, (k, v) in enumerate(CU.items())]
    ds += [(f"MỚI {i + 1}", k, f"{k} · {PRESETS[k]['tac_gia']}", MO_TA_VI[k], XANH, True) for i, k in enumerate(PRESETS)]
    return ds


def ap_preset(img, chu, la_moi):
    import lut
    return mo_phong(img, chu) if la_moi else lut.apply(img, chu)


def demo_tat_ca(paths, fps=30, ten="DEMO_tat_ca_preset", ds=None, the=None, mo_dau="19 PRESET MÀU", ten_bang="so_sanh_tat_ca_preset"):
    """ds: danh sach muc (xem danh_sach_tat_ca); the: {chi so muc: (tieu de, mau, dong duoi)} = the ngan cach truoc muc do"""
    import subprocess
    from PIL import Image, ImageOps, ImageDraw
    FW, FH, PH, TOP = 1080, 1920, 1440, 240
    AB = "C:/Windows/Fonts/arialbd.ttf"
    f_cn = _font("C:/Windows/Fonts/msyhbd.ttc", 56)
    f_tag = _font(AB, 34)
    goc = [np.asarray(ImageOps.fit(ImageOps.exif_transpose(Image.open(p)).convert("RGB"), (FW, PH), Image.LANCZOS)) for p in paths]
    ds = ds or danh_sach_tat_ca()
    if the is None:
        j = next(i for i, m in enumerate(ds) if m[5])
        the = {0: ("BỘ CŨ  ·  SỐ 1 – 11", VANG, "LUT tôi tự làm (A–K)"),
               j: ("BỘ MỚI  ·  MỚI 1 – 8", XANH, "Chép từ hướng dẫn Lightroom trên Douyin (L–S)")}
    out_dir = os.path.join(ROOT, "ket qua", "preset")
    os.makedirs(out_dir, exist_ok=True)

    def vua(d, txt, size, w):
        while d.textlength(txt, font=_font(AB, size)) > w:
            size -= 2
        return _font(AB, size)

    def khung(photo, muc=None, tieu_de=None, dong_duoi=None):
        c = Image.new("RGB", (FW, FH), (14, 14, 16))
        c.paste(Image.fromarray(photo), (0, TOP))
        d = ImageDraw.Draw(c)
        if muc:
            so, chu, ten_hien, mo_ta, mau, la_moi = muc
            f_so = _font(AB, 110)
            d.text((44, 120), so, font=f_so, fill=mau, anchor="lm")
            x = 44 + d.textlength(so, font=f_so) + 34
            d.text((x, 122), ten_hien, font=f_cn if la_moi else vua(d, ten_hien, 56, FW - x - 30), fill="white", anchor="lm")
            dong_duoi = mo_ta
        if tieu_de:
            d.text((FW // 2, 120), tieu_de[0], font=vua(d, tieu_de[0], 76, FW - 60), fill=tieu_de[1], anchor="mm")
        if dong_duoi:
            d.text((FW // 2, TOP + PH + 120), dong_duoi, font=vua(d, dong_duoi, 40, FW - 80), fill=(230, 230, 230), anchor="mm")
        return np.asarray(c)

    ff = __import__("imageio_ffmpeg").get_ffmpeg_exe()
    out = os.path.join(out_dir, ten + ".mp4")
    pr = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{FW}x{FH}", "-r", str(fps), "-i", "-", *__import__("clip_fx").XUAT709, "-c:v", "libx264", "-preset", "medium",
                           "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    ghi = lambda fr, n: [pr.stdin.write(fr.tobytes()) for _ in range(n)]
    ghi(khung(goc[0], tieu_de=(mo_dau, VANG), dong_duoi="Trái vạch: đã chỉnh  •  Phải vạch: ảnh gốc"), int(1.6 * fps))
    ket_qua = {}
    for idx, muc in enumerate(ds):
        if idx in the:
            tt, mau, dd = the[idx]
            ghi(khung(goc[0], tieu_de=(tt, mau), dong_duoi=dd), int(1.2 * fps))
        ket_qua[muc[0]] = []
        for g in goc:
            sau = ap_preset(g, muc[1], muc[5])
            ket_qua[muc[0]].append(sau)
            A, B = khung(g, muc), khung(sau, muc)
            n_wait, n_wipe, n_hold = int(0.25 * fps), int(0.7 * fps), int(0.75 * fps)
            for i in range(n_wait + n_wipe + n_hold):
                t = np.clip((i - n_wait) / n_wipe, 0, 1)
                t = t * t * (3 - 2 * t)
                pos = int(round(t * FW))
                fr = A.copy()
                fr[TOP:TOP + PH, :pos] = B[TOP:TOP + PH, :pos]
                if 0 < pos < FW:
                    fr[TOP:TOP + PH, max(pos - 2, 0):pos + 2] = 255
                fr = Image.fromarray(fr)
                d = ImageDraw.Draw(fr)
                if pos < FW - 160:
                    d.text((FW - 24, TOP + 20), "GỐC", font=f_tag, fill="white", anchor="ra", stroke_width=2, stroke_fill="black")
                if pos > 160:
                    d.text((24, TOP + 20), "SAU", font=f_tag, fill=muc[4], anchor="la", stroke_width=2, stroke_fill="black")
                pr.stdin.write(np.asarray(fr).tobytes())
    pr.stdin.close()
    pr.wait()
    print(out)
    # bang so sanh: moi anh 1 bang 5 cot x 4 hang (goc + 19 preset)
    TW, TH, C = 360, 480, 5
    f_lab = _font(AB, 30)
    f_lab_cn = _font("C:/Windows/Fonts/msyhbd.ttc", 22)
    for gi, g in enumerate(goc):
        o = [("GỐC", None, "Ảnh gốc", None, (255, 255, 255), False, g)] + [m + (ket_qua[m[0]][gi],) for m in ds]
        R = (len(o) + C - 1) // C
        S = Image.new("RGB", (C * (TW + 6), R * (TH + 6)), (14, 14, 16))
        d = ImageDraw.Draw(S)
        for i, (so, chu, ten_hien, _, mau, la_moi, a) in enumerate(o):
            x, y = (i % C) * (TW + 6), (i // C) * (TH + 6)
            S.paste(Image.fromarray(a).resize((TW, TH), Image.LANCZOS), (x, y))
            d.rectangle([x, y, x + TW, y + 64], fill=(0, 0, 0))
            d.text((x + 10, y + 4), so, font=f_lab, fill=mau)
            d.text((x + 10, y + 38), ten_hien, font=f_lab_cn if la_moi else _font(AB, 22), fill="white")
        sp = os.path.join(out_dir, f"{ten_bang}_anh{gi + 1}.jpg")
        S.save(sp, quality=88)
        print(sp)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "tao":
        tao()
    elif len(sys.argv) > 2 and sys.argv[1] == "demo_tat_ca":
        demo_tat_ca(sys.argv[2:])
    elif len(sys.argv) > 2 and sys.argv[1] == "demo":
        demo(sys.argv[2:])
    elif len(sys.argv) > 2 and sys.argv[1] == "so_sanh":
        so_sanh(sys.argv[2:])
    else:
        print(__doc__)
