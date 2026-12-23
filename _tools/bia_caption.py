# -*- coding: utf-8 -*-
"""Sau moi lan dung video: xuat anh bia + file caption/hashtag (goi tu beat_edit2 / clip_edit).

  <video>_bia.jpg      anh bia 1080x1920 = canh dau (da sang han) + tieu de + vien mong,
                       co dai toi mem ngay duoi chu cho de doc (kieu 2 nguoi dung chon 2026-12-17);
                       nen sau chu da toi thi tu khong lam toi nua.
  <video>_caption.txt  3 cau TikTok (tieng Viet), 3 cau Douyin (tieng Trung), hashtag, ghi chu khi dang.

Plan:
  "anh_bia": false           tat anh bia
  "bia_luc": 0.9             giay lay khung lam bia (mac dinh: vua het fade in, truoc diem cat dau)
  "caption": false           tat file caption
  "caption": {"tiktok": [...], "douyin": [...], "tag_tiktok": "#..", "tag_douyin": "#..", "loai": "mecha"|"figure"}
                             ghi cau rieng (khi Claude dung thi Claude viet cau theo noi dung video)
"""
import os, re, subprocess
import numpy as np
from PIL import Image


def thoi_diem(plan, bounds, cut_half, mac_dinh):
    """giay lay khung bia: sau fade in, truoc khi chuyen canh dau bat dau"""
    t = float(plan.get("bia_luc", mac_dinh))
    if len(bounds) > 2:
        t = min(t, bounds[1] - cut_half[1] - 0.05)
    return max(0.0, t)


def _alpha(ve_chu, shape):
    """do do phu cua lop chu: ve len nen den va nen trang roi so sanh"""
    den = ve_chu(np.zeros(shape, np.uint8)).astype(np.float32)
    trang = ve_chu(np.full(shape, 255, np.uint8)).astype(np.float32)
    return np.clip(1 - (trang - den).mean(axis=2) / 255.0, 0, 1)


def anh_bia(base, ve_chu, path, vien=None):
    """base: khung hinh RGB uint8 CHUA co chu; ve_chu(frame) -> frame co tieu de (None = giu nguyen)"""
    f = base.astype(np.float32)
    H, W = base.shape[:2]
    if ve_chu is not None:
        a = _alpha(ve_chu, base.shape)
        rows = np.where(a[:int(H * 0.85), int(W * 0.15):int(W * 0.85)].max(axis=1) > 0.15)[0]   # bo dong @/goc o mep duoi
        if len(rows):
            y0, y1 = rows.min() / H, rows.max() / H
            c, s = (y0 + y1) / 2, max(0.05, (y1 - y0) / 2 * 1.3)
            y = np.linspace(0, 1, H)
            band = np.exp(-((y - c) / s) ** 2)[:, None, None]
            L = float((f[np.abs(y - c) < s] @ np.array([0.299, 0.587, 0.114])).mean() / 255)
            k = 0.45 * float(np.clip((L - 0.3) / 0.4, 0, 1))     # nen toi thi khong can lam toi
            f = f * (1 - band * k)
        out = ve_chu(np.clip(f, 0, 255).astype(np.uint8))
    else:
        out = np.clip(f, 0, 255).astype(np.uint8)
    if vien:
        import clip_fx as CF
        out = CF.border(out, vien)
    Image.fromarray(np.ascontiguousarray(out)).save(path, quality=95)
    return path


def _khung_tu_video(video, t):
    import imageio_ffmpeg
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}",
                        "-i", video, "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                       capture_output=True)
    import io
    return np.asarray(Image.open(io.BytesIO(r.stdout)).convert("RGB"))


MECHA = re.compile(r"gundam|gunpla|zaku|barbatos|dynames|freedom|exia|unicorn|sazabi|mecha|robot|kamen|rider|"
                   r"\brx\b|\bmg\b|\bhg\b|\brg\b|\bpg\b|mgex|機|ガンダム|高达|机甲", re.I)


# Kho cau: moi video lay 3 cau (gioi thieu / hoi nguoi xem / cam xuc), tranh cau da dung o 12 video gan nhat. {t} = ten
CAU = {
 "vi": {
  "mo": {"mecha": ["{t} – lên hình 📸", "{t}, soi từng góc một 🔍", "Hôm nay tới lượt {t} 🤖", "{t} dưới ánh đèn 💡", "Cho {t} lên sóng ⚡"],
         "figure": ["{t} – lên hình 📸", "Hôm nay nhân vật chính là {t} 🌟", "{t}, mỗi góc một vẻ ✨", "Một bộ ảnh cho {t} 📷", "{t} đã sẵn sàng 🎬"]},
  "hoi": {"mecha": ["Góc nào ngầu nhất? Comment giúp mình 👇", "Chấm {t} mấy điểm trên 10? 👇", "Bạn thích dáng đứng hay dáng chiến đấu? 👇", "Tiếp theo nên chụp con nào? 👇", "Nhìn khung nào bạn muốn lưu lại? 👇"],
          "figure": ["Ảnh nào làm bạn dừng lướt? 👇", "Bạn chọn pose đầu hay pose cuối? 👇", "Chấm bộ này mấy điểm trên 10? 👇", "Nên chụp thêm concept gì cho em ấy? 👇", "Khung nào đáng làm hình nền nhất? 👇"]},
  "cam": {"nhanh": ["Xem hết mới thấy cú chốt 🔥", "Bật loa lên rồi hãy xem 🔊", "Đứng yên thôi mà vẫn đầy khí thế 🔥", "Xem lại lần hai vẫn thấy chi tiết mới 👀", "Chớp mắt là lỡ một góc đẹp ⚡"],
          "cham": ["Chậm lại vài giây thôi 🌙", "Để dành cho cuối ngày ☕", "Đeo tai nghe rồi xem nhé 🎧", "Không cần vội, cứ ngắm 🌿", "Một chút yên tĩnh giữa ngày dài 🌙"]}},
 "zh": {
  "mo": {"mecha": ["{t}，出镜 📸", "{t}，每个角度都看看 🔍", "今天轮到{t} 🤖", "灯光下的{t} 💡", "{t}，出击 ⚡"],
         "figure": ["{t}，出镜 📸", "今天的主角是{t} 🌟", "{t}，每个角度都不一样 ✨", "给{t}拍一组 📷", "{t}，准备好了 🎬"]},
  "hoi": {"mecha": ["哪个角度最帅？评论区告诉我 👇", "满分10分，打几分？👇", "喜欢站姿还是战斗姿势？👇", "下一台拍什么？👇", "哪一张想存下来？👇"],
          "figure": ["哪一张让你停下来了？👇", "喜欢第一张还是最后一张？👇", "满分10分，打几分？👇", "下次想看什么主题？👇", "哪张适合当壁纸？👇"]},
  "cam": {"nhanh": ["看到最后 🔥", "打开声音再看 🔊", "站着不动也很有气势 🔥", "再看一遍还有新细节 👀", "别眨眼 ⚡"],
          "cham": ["慢下来几秒钟 🌙", "留给一天的结尾 ☕", "戴上耳机看 🎧", "不着急，慢慢看 🌿", "忙碌里的一点安静 🌙"]}}}


def _cau_gan_day(tm, bo_qua, n=12):
    """noi dung caption cua n video gan nhat (de khong lap lai cau)"""
    try:
        bq = os.path.splitext(os.path.basename(bo_qua))[0]
        fs = [os.path.join(tm, f) for f in os.listdir(tm) if f.endswith("_caption.txt") and not f.startswith(bq)]
        fs = sorted(fs, key=os.path.getmtime)[-n:]
        return [open(f, encoding="utf-8", errors="ignore").read() for f in fs]
    except OSError:
        return []


def _boc(kho, loai, kieu, ten, da, seed):
    import random
    rng = random.Random(seed)
    ra = []
    for k, nhom in (("mo", loai), ("hoi", loai), ("cam", kieu)):
        ds = [c.replace("{t}", ten) for c in kho[k][nhom]]
        rng.shuffle(ds)
        ra.append(min(ds, key=lambda c: sum(c.split(ten)[-1] in x if c.split(ten)[-1].strip() else 0 for x in da)))   # it dung nhat
    return ra


def _ten_nhac(src):
    if not src:
        return ""
    n = os.path.splitext(os.path.basename(str(src)))[0]
    n = re.sub(r"\s*\[\d+\]\s*$", "", n)
    return ("nhạc của video mẫu " + n) if n.lower().startswith("snaptik") else n


def caption(plan, video, nhac_src=None):
    c = plan.get("caption", True)
    if c is False:
        return None
    c = c if isinstance(c, dict) else {}
    en = (plan.get("tieu_de") or "").strip()
    jp = (plan.get("tieu_de_nhat") or "").strip()
    loai = c.get("loai") or ("mecha" if MECHA.search(f"{en} {jp} {plan.get('phu_de', '')}") else "figure")
    ten = en or jp or "video"
    kieu = "cham" if (plan.get("_pc") or plan.get("phong_cach")) in ("chill", "dien_anh") else "nhanh"
    da = _cau_gan_day(os.path.dirname(video), video)
    seed = os.path.basename(video)
    viet, trung = _boc(CAU["vi"], loai, kieu, ten, da, seed), _boc(CAU["zh"], loai, kieu, jp or ten, da, seed)
    if loai == "mecha":
        tt = "#gundam #gunpla #gunplavn #mecha #mohinh #modelkit #toyphotography"
        dy = "#高达 #高达模型 #拼装模型 #模型 #模型摄影 #机甲"
    else:
        tt = "#figure #actionfigure #anime #figurephotography #toyphotography #mohinh #figurevn"
        dy = "#手办 #可动人偶 #模型摄影 #手办摄影 #二次元"
    tag_ten = "#" + re.sub(r"[^a-z0-9]", "", en.lower()) if re.search(r"[A-Za-z0-9]", en) else ""
    tt = " ".join(x for x in (tag_ten, tt) if x)
    tag_jp = "#" + re.sub(r"\s+", "", jp) if jp else ""
    dy = " ".join(x for x in (tag_jp, dy) if x)
    tu_viet = "tiktok" in c or "douyin" in c
    viet, trung = c.get("tiktok", viet), c.get("douyin", trung)
    tt, dy = c.get("tag_tiktok", tt), c.get("tag_douyin", dy)

    goc = os.path.splitext(os.path.basename(video))[0]
    nhac = _ten_nhac(nhac_src)
    dong = [f"{ten} – caption và hashtag gợi ý" + ("" if tu_viet else " (câu máy chọn trong kho, đổi mỗi video)"),
            f"Video: {goc}.mp4  ·  Ảnh bìa: {goc}_bia.jpg", "",
            "=== TikTok (tiếng Việt) – chọn 1 câu ==="] + [f"{i}. {s}" for i, s in enumerate(viet, 1)] + [
            "", "=== Douyin (tiếng Trung) – chọn 1 câu ==="] + [f"{i}. {s}" for i, s in enumerate(trung, 1)] + [
            "", "=== Hashtag ===", f"TikTok:  {tt}", f"Douyin:  {dy}", "",
            "=== Ghi chú khi đăng ==="]
    if nhac:
        dong.append(f"- Nhạc: đăng bản {goc}_khong_nhac.mp4 rồi gắn nhạc trong app (bài đang dùng: {nhac}) "
                    "để được tính lượt dùng nhạc.")
    dong.append(f"- Ảnh bìa: chọn {goc}_bia.jpg từ thư viện máy, đừng chọn khung trong video (khung đầu đang tối dần).")
    p = os.path.join(os.path.dirname(video), goc + "_caption.txt")
    open(p, "w", encoding="utf-8").write("\n".join(dong) + "\n")
    return p


def sau_dung(plan, video, base=None, ve_chu=None, t_bia=0.9, nhac_src=None):
    """goi o cuoi bo dung. base = khung chua co chu (None -> lay khung tu video da dung, giu nguyen chu)"""
    goc = os.path.splitext(video)[0]
    try:
        if plan.get("anh_bia", True):
            if base is None:
                anh_bia(_khung_tu_video(video, t_bia), None, goc + "_bia.jpg")
            else:
                anh_bia(base, ve_chu, goc + "_bia.jpg", plan.get("vien") if plan.get("tieu_de") else None)
            print(f"Anh bia: {goc}_bia.jpg", flush=True)
        p = caption(plan, video, nhac_src)
        if p:
            print(f"Caption: {p}", flush=True)
    except Exception as e:                      # khong de loi anh bia/caption lam hong video da dung
        print(f"(Khong tao duoc anh bia/caption: {e})", flush=True)
