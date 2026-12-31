# -*- coding: utf-8 -*-
"""Tai mau AI ve noi luu da chon (xem noi_luu.py; co doi chieu ma SHA-256) va tao san cac thu muc can dung.
Chay: python tai_mau.py            mau tach nen, do mat, xoa vat (khoang 250 MB)
      python tai_mau.py --lyric    them phan tu nghe loi bai hat (khoang 1,8 GB, khong bat buoc)"""
import hashlib, os, subprocess, sys, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); MAU = __import__("noi_luu").MODELS; HF = "https://huggingface.co/%s/resolve/main/%s"
CAN = [("lbpcascade_animeface.xml", "https://raw.githubusercontent.com/nagadomi/lbpcascade_animeface/master/lbpcascade_animeface.xml", "9376d30ac38db6bda2a68b88b3b76bbd7e6aa33af47f7f5c76bc88ca75f1ce30"),
       ("mobile_sam_image_encoder.onnx", HF % ("Acly/MobileSAM", "mobile_sam_image_encoder.onnx"), "580f5fb648ea1062c0aabc26217aed56921985f03f0cbbd852bba81d760cc749"),
       ("sam_mask_decoder_multi.onnx", HF % ("Acly/MobileSAM", "sam_mask_decoder_multi.onnx"), "8976b90a87ba50a6a72217a5ff994f7d25ce16f2229fcc1ed259e1294c622ffe"),
       ("lama_fp32.onnx", HF % ("Carve/LaMa-ONNX", "lama_fp32.onnx"), "1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6")]
WH = "Systran/faster-whisper-medium"
LYRIC = [("whisper-medium/" + n, HF % (WH, n), h) for n, h in (("config.json", ""), ("tokenizer.json", ""), ("vocabulary.txt", ""), ("model.bin", "9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae"))]
THU_MUC = ["anh lam edit", "clip lam edit", "anh goc RAW", "nhac", "ket qua/video", "ket qua/raw", "_work"]

def ma(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def tai(ten, url, h):
    p = os.path.join(MAU, ten); os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p) and (not h or ma(p) == h): print("Co san:", ten); return True
    tam = p + ".tai"; print("Dang tai:", ten, flush=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r, open(tam, "wb") as f:
            tong, co, moc = int(r.headers.get("Content-Length") or 0), 0, 0
            for b in iter(lambda: r.read(1 << 20), b""):
                f.write(b); co += len(b)
                if tong and co * 10 // tong > moc: moc = co * 10 // tong; print("  %d%%" % (moc * 10), flush=True)
        if h and ma(tam) != h: raise ValueError("file tai ve khong dung ma")
        os.replace(tam, p); return True
    except Exception as e:
        if os.path.exists(tam): os.remove(tam)
        print("  LOI:", e); return False

if __name__ == "__main__":
    for d in THU_MUC: os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    L = CAN + (LYRIC if "--lyric" in sys.argv else []); hong = [t for t, u, h in L if not tai(t, u, h)]
    if "--lyric" in sys.argv and subprocess.call([sys.executable, "-m", "pip", "install", "--upgrade", "--target", __import__("noi_luu").GOI_WHISPER, "faster-whisper==1.2.1"]): hong.append("faster-whisper")
    if hong: sys.exit("Chua tai duoc: " + ", ".join(hong) + ". Kiem tra mang roi chay lai, phan da tai duoc giu nguyen.")
    print("Da du mau AI.")
