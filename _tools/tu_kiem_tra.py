"""Tu kiem tra phan mem tren chinh Python cua may (khong sua gi, chi doc va thu tren anh nho trong thu muc tam).
In bang OK / THIEU cho tung the, kem lenh cai goi thieu.
"""
import os, sys, time, importlib.util, tempfile, shutil, subprocess, traceback, glob

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
GOI = {"numpy": "numpy", "PIL": "pillow", "cv2": "opencv-python-headless", "rawpy": "rawpy",
       "onnxruntime": "onnxruntime", "rembg": "rembg", "scipy": "scipy", "sklearn": "scikit-learn"}
kq = []          # (the, viec, ok, ghi chu)


def co(m):
    return importlib.util.find_spec(m) is not None


def thu(the, viec, ham):
    t = time.time()
    try:
        ghi = ham() or ""
        kq.append((the, viec, True, "%s (%.1fs)" % (ghi, time.time() - t)))
    except Exception as e:
        kq.append((the, viec, False, "%s: %s" % (type(e).__name__, str(e)[:160])))
    print(("  OK   " if kq[-1][2] else "  LOI  ") + the + " · " + viec + " – " + kq[-1][3], flush=True)


sys.stdout.reconfigure(encoding="utf-8", errors="replace")
print("Python:", sys.executable, sys.version.split()[0], flush=True)
print("\n1) Goi Python", flush=True)
for m, pip in GOI.items():
    print("  %-5s %-14s %s" % ("co" if co(m) else "THIEU", m, "" if co(m) else "(pip install --user %s)" % pip), flush=True)

tam = tempfile.mkdtemp(prefix="kiem_tra_")
anh = None
for g in ("anh lam edit/*.jp*g", "mau/2 figure - nhan vat/*/*.jp*g", "mau/1 mecha - gundam/*/*.jp*g"):
    fs = sorted(glob.glob(os.path.join(ROOT, g)))
    if fs:
        anh = os.path.join(tam, "thu.jpg")
        from PIL import Image
        im = Image.open(fs[0]).convert("RGB")
        im.thumbnail((900, 900))
        im.save(anh, quality=90)
        break
print("\n2) Thu tung viec (anh thu: %s)" % (anh or "khong co anh"), flush=True)


def ffmpeg():
    import imageio_ffmpeg
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    r = subprocess.run([exe, "-version"], capture_output=True, timeout=30)
    if r.returncode:
        raise RuntimeError("ffmpeg khong chay")
    return os.path.basename(exe)


def nhac():
    import clip_edit as CE, beat as BT
    f = CE.tim_nhac("ngau_nhien", 1, 15)
    info = BT.analyze(f)
    return "%s – %d BPM" % (os.path.basename(f)[:30], round(info["bpm"]))


def mat():
    import face
    r = face.find(anh)
    return "tim thay mat" if r else "khong thay mat (van chay)"


def khung():
    import chu_the as CT
    r = CT.tinh(anh)
    return "khung mo hinh %s" % (r["bbox"] if r else "khong thay")


def lut():
    import lut as L
    from PIL import Image
    import numpy as np
    L.apply(np.asarray(Image.open(anh).convert("RGB"), np.float32) / 255.0, "H")
    return "LUT H"


def raw():
    import rawpy  # noqa
    import rua_raw  # noqa
    return "nap duoc"


def lama():
    import onnxruntime as ort
    p = os.path.join(__import__("noi_luu").MODELS, "lama_fp32.onnx")
    if not os.path.isfile(p):
        raise FileNotFoundError("thieu models/lama_fp32.onnx")
    ort.InferenceSession(p, providers=["CPUExecutionProvider"])
    return "mau LaMa"


def tach():
    from rembg import new_session
    new_session("birefnet-general")
    import tach_nen  # noqa
    return "mau BiRefNet"


def sam():
    import onnxruntime as ort
    for n in ("mobile_sam_image_encoder.onnx", "sam_mask_decoder_multi.onnx"):
        ort.InferenceSession(os.path.join(__import__("noi_luu").MODELS, n), providers=["CPUExecutionProvider"])
    return "MobileSAM"


def hoc():
    import sklearn  # noqa
    return "scikit-learn"


thu("Dựng video", "ffmpeg", ffmpeg)
thu("Dựng video", "đọc nhạc + đo nhịp", nhac)
if anh:
    thu("Dựng video", "dò mặt", mat)
    thu("Dựng video", "khung mô hình (robot)", khung)
    thu("Chỉnh ảnh", "áp LUT", lut)
thu("Rửa RAW", "rawpy", raw)
thu("Tách nền / Xóa vật", "xóa vật (LaMa)", lama)
thu("Tách nền / Xóa vật", "tách nền (BiRefNet)", tach)
thu("Tách nền / Xóa vật", "bỏ đế (MobileSAM)", sam)
thu("Công cụ khác", "học LUT", hoc)


def sang_tao():
    import truyen_tranh as TT, sang_tao as ST, truyen_dong, the_dong, anh_3d, dung_hinh, phim, phim_tu, mau_phim, quy_trinh  # noqa
    import numpy as np
    TT.muc(np.full((60, 60, 3), 128, np.uint8), np.ones((60, 60), np.float32), 0, 0)
    ST.mat_sau().close()
    TT.bong_bong("Thử chữ có dấu: ẰẶỆỔỮ!", 600)
    return "truyen tranh, the bai, video"


def lyr():
    import lyric as LY
    if not os.path.isdir(LY.GOI) or not os.path.isfile(os.path.join(LY.MAU, "model.bin")):
        raise FileNotFoundError("thieu Whisper, van dan loi co san gio duoc")
    return "Whisper"


def bo_suu_tap():
    import bst, loi_bai
    return "%d trang, %d bai co loi" % (len(bst.ds()), len(loi_bai.doc()))


def dien_thoai():
    import wifi_dt
    return "da ghep %d may" % len(wifi_dt.doc()["may"])


thu("Chỉnh ảnh", "nhóm Sáng tạo", sang_tao)
thu("Nhạc", "lấy lyric", lyr)
thu("Bộ sưu tập", "đọc dữ liệu", bo_suu_tap)
thu("Nối điện thoại", "đọc cấu hình", dien_thoai)
shutil.rmtree(tam, ignore_errors=True)

print("\n3) Tom tat", flush=True)
the = {}
for t, v, ok, g in kq:
    the.setdefault(t, []).append((v, ok))
for t, ds in the.items():
    loi = [v for v, ok in ds if not ok]
    print("  %-20s %s" % (t, "OK" if not loi else "CHUA CHAY DUOC: " + ", ".join(loi)), flush=True)
thieu = [GOI[m] for m in GOI if not co(m)]
if thieu:
    print("\nCai goi thieu (bam nut 'Cai goi thieu' tren trang, hoac chay):\n  \"%s\" -m pip install --user %s"
          % (sys.executable, " ".join(thieu)), flush=True)
print("\nXONG KIEM TRA", flush=True)
