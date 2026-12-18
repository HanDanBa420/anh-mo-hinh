# Dự án edit video mô hình (G:\anh mo hinh)

Người dùng nói tiếng Việt, làm video TikTok/Douyin dọc 9:16, dài 15–30 giây, từ ảnh/clip mô hình (Gundam, figure). Trả lời bằng tiếng Việt.

## Thư mục
- `anh lam edit` – ảnh để edit · `clip lam edit` – clip tự quay
- `mau` – ảnh mẫu, mỗi bài đăng 1 thư mục (`tác giả - tiêu đề ngắn [id]`, ảnh cũ là `mau cu [id]`): `1 mecha - gundam` (cả Kamen Rider), `2 figure - nhan vat` (figure gái, 素体, maid), `3 cos - nguoi that`, `4 khac`
- `mau video` – `1 edit mo hinh` (video mẫu canh nhịp 7655/7513/7705/7424… nằm đây), `2 cos - nguoi that`, `3 khac`. Công cụ tự tìm video mẫu trong thư mục con (`clip_edit.tim_mau`), plan cũ ghi `mau video/<tên>.mp4` vẫn chạy.
- `huong dan` – bài hướng dẫn tải từ Douyin: `1 pose - tao dang`, `2 chup anh - anh sang`, `3 chinh anh - hau ky`, `4 edit video - AE`, `5 phoi mau`, `6 lam mo hinh`, `7 review - nhap mon`
- Xếp file tải về (2026-12-16): nhạc nền bài đăng → `nhac` đặt tên `tác giả - tiêu đề [id bài]`, bỏ bài trùng nội dung; từ 2026-12-17 cuối tên mọi bài có thêm `(BPM, độ dài)`, vd `… [id] (109 BPM, 35s).m4a` (bài có giọng nói: `(LỜI NÓI, …)`), bài mới tự được ghi khi chạy `phan_loai_nhac.py` hoặc chọn ngẫu nhiên, nhật ký tên cũ → mới ở `_work/doi_ten_nhac.csv` (các danh sách cũ như `file trung/danh sach.txt` vẫn ghi tên trước khi thêm BPM); nhật ký chuyển ở `_work/sap_xep_2026-12-16.csv` (cũ → mới). `nhac` phải để phẳng, không tạo thư mục con.
- `file trung` – bản thừa của file tải 2 lần (giống hệt từng byte, hoặc ảnh mẫu cũ độ phân giải thấp của cùng bài), xem `file trung/danh sach.txt` (bản thừa → bản giữ lại). Bản giữ lại vẫn nằm đúng chỗ. 2026-12-18: bản video `SnapTik.Net_7424…mp4` và `…7655…mp4` từng để trong `nhac` đã chuyển vào đây, thay bằng mp3 tách ra (video mẫu gốc vẫn ở `mau video`).
- `nhac` – nhạc người dùng chọn (mp3/wav/m4a, hoặc video có nhạc), khoảng 260 bài. Nhạc của mọi video trong `mau video` đã tách thành mp3 ở đây (2026-12-18, `_tools/nhac_tu_video.py`: bỏ video có nhạc trùng bài đã có – so nhịp + phổ âm – rồi đo BPM/độ dài/lời nói, nhật ký `_work/nhac_tu_video.csv`); tải thêm video mẫu thì chạy lại lệnh này.
- `ket qua/video` – video xuất ra (luôn kèm bản `_khong_nhac`) · `_tools` – công cụ · `_work` – kế hoạch (plan .json) và file trung gian
- Python: `C:\teo\AppData\Local\Programs\Python\Python39\python.exe` (`C:\teo` là junction trỏ tới thư mục hồ sơ `C:\Users\teo`` – dùng đường dẫn này để tránh dấu `; đường dẫn cũ vẫn chạy). FFmpeg lấy từ imageio_ffmpeg. Skill `ffmpeg-skill` (cài bằng `npx ffmpeg-skill`) chạy bằng `py -3.14 <skill>/scripts/<tên>.py` và dùng ffmpeg/ffprobe 9.1 trên PATH (`C:\Users\teo`\tools\ffmpeg\bin`).
- Preset màu (2026-12-16): `preset/lightroom/*.xmp` = 8 preset Lightroom L–S chép ĐÚNG thông số từ bài hướng dẫn Douyin (一九年, 小露UU, 李白, 板蓝根, 模力耗尽, 知子, 蜜璃酱, công thức tiếng Việt 7530568754204314898), gói sẵn `preset_mo_hinh_douyin.zip` để nhập vào app Lightroom; `preset/LUT_L..S_*.cube` là bản gần đúng (chỉ màu + sáng tối) cho công cụ (`lut.apply(img, "N")`). Tạo lại/so sánh: `_tools/lr_preset.py tao | so_sanh <ảnh>`. Chỉ dùng khi người dùng kêu.
- LUT học từ ảnh mẫu (2026-12-17): `preset/LUT_T01..T11_*.cube` (demo đánh số riêng MẪU 1–11), học từ 129 bài trong `mau/1 mecha`, `mau/2 figure` + 17 video `mau video/1 edit mo hinh` (khung trích ở `_work/frames_hoc`), gom nhóm tông màu bằng `_tools/hoc_lut.py [số nhóm]`, demo `hoc_lut.py demo <ảnh..>`. Đánh số khi nói chuyện: bộ cũ 1–11 = A–K, MỚI 1–8 = L–S, MẪU 1–11 = T01–T11. Người dùng giữ hết cả 3 bộ (30 LUT). Dùng trong plan (cả ảnh lẫn clip): `"lut": "số 8" | "MỚI 3" | "MẪU 6" | "H" | "T06"`, `"lut_do_manh": 0..1` (`lut.giai_ma` đổi cách gọi số ra mã). Không có `"lut"` = giữ màu gốc.
- Dựng video từ ảnh: `python _tools/beat_edit2.py <plan.json>`; plan mẫu yêu thích: `_work/plan_neko_v7.json`. Dựng từ clip: `_tools/clip_edit.py` (chưa chạy trên clip thật lần nào).
- Người dùng tự chạy (ngoài app): `rua_raw.bat` (nhấp đúp = rửa mọi .dng trong `anh lam edit`, hoặc kéo thả .dng; hỏi làm nét/khử nhiễu/khử sương) và `dung_video.bat` (hỏi tiêu đề, độ dài, nhạc, kiểu chuyển cảnh 1 mạnh/2 mạnh nhưng chậm, cắt thưa/3 chill → `_tools/tao_plan.py` lấy mọi ảnh dọc theo thứ tự tên rồi chạy beat_edit2). Python ngoài app không thấy gói cài trong app (vùng riêng `Packages\Claude_*`): người dùng đã tự cài rawpy, numpy, pillow bằng `pip install --user`; dung_video cần thêm `imageio-ffmpeg`.

## Những điều người dùng đã dặn (mặc định, không cần hỏi lại)
**Nhịp và chuyển cảnh – "công thức v7" (thích nhất)**
- Nhịp dồn dập theo mẫu `SnapTik.Net_7655347721603255566.mp4` (thích hơn mẫu 7513).
- Mọi điểm cắt đều có chuyển cảnh (`ti_le_chuyen` 1.0, `so_kieu` 0, `chuyen_canh` "manh"); cảnh cận zoom 1.7 vào mặt.
- Thư viện chuyển cảnh `_tools/transitions.py` có 48 kiểu. Nhóm mạnh đang dùng 17 kiểu (2026-12-18 người dùng giữ cả 4 kiểu học từ mẫu V-Thor/爽掰 và cho vào nhóm mạnh: `bung_sang` bừng sáng, `bat_den` tắt đèn–bật đèn, `lia_cheo` lia chéo, `lia_tat_den` lia nhòe rồi tắt đèn; demo `ket qua/video/DEMO_chuyen_canh_hoc_VThor.mp4`; nhóm `thu` = kiểu mới đang chờ duyệt, không dùng khi dựng); 14 kiểu bị TẮT (không xóa, danh sách `TAT` trong transitions.py): trượt lên/xuống, xoay 360, dập nảy, chớp trắng, rung, ba dải, VHS, khung vuông (`khung_vuong`), bong bóng kính (`bong_kinh`), ống ngắm (`ong_ngam`), phát sáng mơ màng (`mo_mong`), loang mực (`loang_muc`), chớp đen (`chop_den`) – 6 kiểu cuối tắt 2026-12-14 – chỉ bật lại khi người dùng bảo. Ngoài ra chia 6 nhóm theo kiểu chuyển động (`NHOM` trong transitions.py: nhom_truot, nhom_zoom_xoay, nhom_khung, nhom_mem, nhom_ky_thuat_so, nhom_phim_co) – người dùng có thể nói "chỉ dùng nhóm 1 và 3". Nhóm nhẹ (20 kiểu) không dùng mặc định, chỉ dùng khi người dùng kêu (`chuyen_canh` "nhe"/"chill"/"dien_anh"...). Các kiểu người dùng chê (lật 3D, khối lập phương, vệt lóe, viền đen khép, vạch tốc độ, chém chéo, tia sáng, kéo giãn, gợn sóng, mở cửa, quét sáng/HUD/nhiễu TV, nhấp nháy, giật khung, âm bản, và mọi kiểu lấy từ D:\WORKSHOP) đã bị XÓA – không bao giờ thêm lại. Người dùng ghét chuyển cảnh màu mè. Kiểu mới phải làm demo đánh số cho người dùng chọn trước.

**Chuyển động trong cảnh**
- KHÔNG lắc, đung đưa, nghiêng, trôi (`hieu_ung` = []). Chỉ giữ zoom chậm sẵn có. Không rung khi zoom.
- Zoom vào đúng giữa mặt (tự dò mặt `_tools/face.py`; mặt nào dò sai thì chấm tay `"khoa": true`).

**Tiêu đề và viền**
- Luôn có title card hiện đầy đủ ngay khung hình đầu (làm ảnh bìa). Nếu chưa có tên thì hỏi hoặc đề xuất tên.
- Kiểu chữ: chữ Nhật to ở giữa + chữ Anh nhỏ bên dưới (vd 戦術メイド / TACTICAL MAID, kiểu `nhat_anh`), tối giản: không viền đen quanh chữ, chỉ bóng mờ nhẹ.
- Viền mảnh (`vien` "mong") chỉ hiện cùng tiêu đề ở đầu video, tắt cùng lúc với chữ.
- Mở đầu: ảnh nhân vật đầu tiên hiện dần (fade in 0.8 giây từ độ sáng 20%, `fade_vao`/`fade_tu`) trong khi chữ tiêu đề hiện đủ ngay khung đầu; giữ cảnh nhân vật đầu ít nhất 1.6 giây rồi mới cắt nhanh (`giu_dau`). Cảnh thứ 2 giữ ít nhất 1 giây (`giu_canh_2`). Kết: cảnh cuối giữ ~1.8 giây (`giu_cuoi`) rồi tối dần 1 giây (`fade_ra`).

**Lớp phủ**
- Bật mặc định 4 vệt sáng (`_tools/lop_phu`: vet_sang_phim, vet_sang_nhieu_mau, vet_sang_am_1, vet_sang_am_6), 4 lần × 1.4 giây, quét qua điểm cắt sau phần tiêu đề, độ mạnh `lop_phu_do` 0.45 + `lop_phu_gamma` 1.4 (2026-12-18 người dùng chê mức cũ 0.9 sáng quá che cả hình; gamma bớt vùng mờ sáng lan rộng, giữ vệt đậm). Các lớp phủ khác (mưa, cháy phim, lóa, bụi, VHS, glitch, GIF, sticker) đã bị loại.

**Âm thanh**
- Không hiệu ứng âm thanh (sfx tắt).
- Nhạc fade in 0.6 giây, fade out 1.2 giây; cắt hình đúng/nhỉnh trước beat, nhạc không được đi trước hình (`lech_nhac` 0.03).
- Không tải nhạc TikTok từ trang ngoài; dùng nhạc của video mẫu để canh nhịp và xuất thêm bản `_khong_nhac` để người dùng gắn nhạc trong app.

**Chọn nhạc**
- Nhạc để trong thư mục `nhac`. Trong plan ghi `"nhac": "<tên bài hoặc một phần tên>"` (hoặc `"ngau_nhien"`) → cắt cảnh theo beat bài đó, tự chọn đoạn sôi động nhất (`"nhac_tu"` để chọn giây bắt đầu), `"do_dai"` để đặt độ dài. Cắt theo LƯỚI NHỊP ĐỀU (`beat.grid`, khớp tempo + pha với onset, không dùng beat dò từng cái vì hay lệch); lưới được tinh chỉnh bằng hồi quy trên đỉnh onset (2026-12-17: lệch TB ~9 ms, hết trôi nhịp), phách không có tiếng trống thì không cắt, mẫu cắt trong ô nhịp ưu tiên phách có trống mạnh của từng bài và độ dày theo độ to từng ô nhịp: nhạc to → cắt mỗi phách (dồn dập), vừa → 2 lần/ô, nhạc lắng xuống → giữ cảnh nửa ô (~0.9 giây) rồi cắt nhanh lại cho hình "thở" (không 2 ô thở liền; dồn dập quá 4 ô thì thưa 1 chút). Độ dày `"mat_do"`: "day" | "vua" (mặc định) | "thua". Có `"nhac"` thì nó được ưu tiên hơn `"video_mau"`. Danh sách nhạc kèm BPM/độ dài/loại ở `nhac/_danh_sach_nhac.csv` (`_tools/phan_loai_nhac.py`, tự cập nhật bài mới); `"ngau_nhien"` tránh bài có giọng người nói (`loai` = loi_noi) và bài ngắn hơn video. Người dùng sửa tay cột `loai` + đánh `x` ở `sua_tay` thì giữ nguyên. 2026-12-17: 221 bài đều là nhạc, không bài thuyết minh.
- Bỏ bớt beat: `"canh_toi_thieu": <giây>` → chỉ giữ điểm cắt (vẫn đúng beat) sao cho mỗi cảnh dài ít nhất chừng đó; `"toc_do_chuyen": <hệ số>` làm chuyển cảnh chậm hơn (vd 1.6). Khi ít cảnh, mỗi cảnh dùng 1 ảnh khác nhau.
- Người dùng nói tên bài nào thì dùng bài đó; không nói thì vẫn theo nhịp mẫu 7655 như công thức v7.

**Xử lý ảnh**
- Giữ ảnh gốc: không chỉnh màu, không làm tối, không làm nét AI, KHÔNG đổi nền – trừ khi người dùng yêu cầu.
- Khi làm theo mẫu chỉ lấy nhịp, nhạc, chuyển cảnh; không bắt chước đến mức làm xấu ảnh.

**Chọn ảnh**
- Tự chọn và sắp xếp ảnh: bỏ ảnh ngang và ảnh lệch tông, xen kẽ nhân vật, mở đầu bằng ảnh toàn thân sạch. Không để cùng một ảnh nằm liền nhau.
- Nếu tên file được đánh số `01_`, `02_`… thì dựng đúng theo thứ tự số.

**Xóa vật thể / làm sạch nền (chỉ khi người dùng yêu cầu)**
- `_tools/xoa_vat.py <ảnh> --vung x0,y0,x1,y1` (tọa độ 0..1, nhiều vùng được) hoặc `--mask <png trắng=xóa>`; mặc định tự bảo vệ mô hình (rembg). Mẫu LaMa ONNX ở `_tools/models/lama_fp32.onnx`. Kết quả `ket qua/xoa vat`.
- Tốt cho vật nhỏ/vừa (logo, đèn, dây, hộp). Vùng quá lớn (vd cả bàn phím chiếm 40% ảnh) bị nhòe kiểu tranh vẽ → khi đó dùng `doi_nen.py` (nền studio) hoặc làm mờ nền. `inpaint(..., max_side=1100)` vẽ vùng dài theo từng khung nối tiếp (rõ hơn, hợp nền NÉT); mặc định vẽ 1 lần (hợp nền mờ bokeh, ít "bóng ma").

**Chỉnh ảnh tĩnh (2026-12-17; học từ `huong dan/3 chinh anh - hau ky`; chỉ làm khi người dùng yêu cầu)**
- Rửa RAW bản 2 `_tools/rua_raw.py` (cả `rua_raw.bat`, hỏi thêm mức kéo sáng/tối, đuôi file `_v2_…`): bù tối góc theo bảng GainMap có sẵn trong DNG điện thoại (góc tới ×4), giữ vùng cháy sáng, kéo sáng/tối kiểu Lightroom bằng lọc giữ cạnh, tự đặt điểm đen/trắng theo histogram, ép bóng nhẹ cho đen sâu, mặc định KHÔNG làm nét.
- Tách nền 1 lệnh `_tools/tach_nen.py <ảnh|dng..>` → `ket qua/tach nen/<tên>.png` (RGBA gốc), `_mat_na.png`, `_xem.jpg`. BiRefNet từng ô (`mat_na_net.py`: ô lệch bố cục – nhìn nhầm mô hình khác ở nền là chủ thể – chỉ được khoét, không được thêm; mảng khoét ăn sâu vào thân hoặc lan ra rìa ô thì bỏ, tránh vết cắt vòng cung/đường thẳng) + tự cắt khe nền lọt giữa lọn tóc (cụm giống nền, bị mô hình bao quanh, không quá tối; `--khong_sua_khe` để tắt) + tự BỎ ĐẾ (MobileSAM `_tools/sam.py`, mẫu ở `_tools/models/mobile_sam_*.onnx`: chấm vào điểm thấp nhất của mặt nạ → khoanh tấm đế; chỉ xóa khi vùng khoanh nằm ở đáy, rộng, ít màu; giày đứng trên đế được giữ bằng BiRefNet khung nhỏ quanh đầu ống chân; `--giu_de` để tắt. Người dùng muốn ảnh tách KHÔNG có đế và ĐỦ chân. Chạy tốt với đế mica dưới chân figure; RX-78 thanh đế trong và Barbatos đế mica đen + thanh chữ A chưa bỏ được – thuộc phần xóa chân đế, để sau) + không cắt khe ở 20% đáy mô hình + làm gọn vùng mờ xám lơ lửng (đế nhựa trong) + khử viền màu nền. Cache ô ở `_work/tach_nen/<tên>`.
- Hậu kỳ poster `_tools/hau_ky.py`: `phat_sang` (mắt/đèn phát sáng, `--vung`, `--mau`, `--mau_mat` khi mắt tối lẫn viền màu khác), `keo_vet` (vệt chuyển động ngang, mô hình giữ nét) – phát sáng và vệt chỉ làm khi người dùng kêu; `chan_de` (người dùng bảo ĐỂ SAU vì chưa đủ tốt) (xóa thanh đỡ trong `--vung`, giữ khối mô hình, LaMa vẽ lại nền; `--vung` 6+ số = đa giác bám thanh chéo; `--toi` cho đế nhựa đen to bản kiểu chữ A: xóa phần tối không màu trong vùng, kèm `--rong 0.06`; `--xoa_them <vùng>` xóa luôn bóng phản chiếu của đế trên mặt mica bóng – không xóa thì AI vẽ lại "bóng ma" thanh đỡ). Ví dụ đã chạy tốt (Barbatos `IMG_20261213_225203`): `--vung 0.462,0.53,0.535,0.83 --vung 0.468,0.62,0.502,0.62,0.447,0.845,0.393,0.845 --xoa_them 0.395,0.80,0.54,0.872 --rong 0.06 --toi`. Kết quả `ket qua/hau ky`.
- Bố cục / chỉnh nghiêng `_tools/bo_cuc.py <ảnh> [--ti_le 9:16] [--vi_tri tu_dong|giua|trai|phai] [--xuat 1,4] [--xoay <độ>]` (2026-12-17): đo nghiêng theo đường thẳng ở nền (đỉnh phân bố góc, bỏ đường trên mặt sàn), chỉ tự xoay khi tin cậy ≥ 0.4; phân tích chủ thể (khung, trọng tâm, trục thân, mặt, lưới 1/3, khoảng thở) → tờ `ket qua/bo cuc/<tên>_phan_tich.jpg` đánh số các khung đề xuất + `_bao_cao.txt`; `--xuat` số khung. NGƯỜI DÙNG DẶN "cứ cắt thoải mái, đừng vẽ AI": mặc định xoay xong cắt bỏ 4 góc khuyết, khung chỉ nằm trong ảnh, chủ thể rộng hơn khung thì cắt bớt hai bên (giữ đầu + trục thân). `--lap_goc`/`--mo_rong` (AI/nền mờ lấp mép) chỉ khi người dùng kêu; LaMa vẽ dải mép rộng bị vệt/soi gương. Ảnh nền rối, ít đường thẳng (vd maid) đo không chắc → không xoay, dùng `--xoay`. Máy dò mặt hay nhầm trên robot → khi phải cắt bớt thì lấy trục thân làm tâm.
- Spotlight/mờ nền `_tools/spotlight.py` (mức người dùng duyệt: khử nhiễu 2.5, không làm nét tần cao, mờ nền 0.2–0.4).

## Cách làm việc
- Tải/cài gì mới phải hỏi người dùng trước.
- Sau khi dựng, bộ dựng tự chạy `_tools/kiem_tra.py` (ffmpeg-skill): kiểm tra chuẩn TikTok, chuẩn hóa độ to về -14 LUFS nếu lệch > 1 LU hoặc đỉnh > -1 dBTP, xuất bản `_khong_nhac` và bản `_nhe` (khi > 30 MB). Tắt bằng `"kiem_tra": false`.
- Ảnh bìa + caption (2026-12-17): bộ dựng tự xuất `<video>_bia.jpg` (kiểu 2: khung đầu đã sáng + tiêu đề + viền, dải tối mềm dưới chữ khi nền sáng) và `<video>_caption.txt` (3 câu TikTok tiếng Việt, 3 câu Douyin tiếng Trung, hashtag, ghi chú nhạc) bằng `_tools/bia_caption.py`. Khi Claude dựng thì tự viết câu theo nội dung video vào plan `"caption": {"tiktok": [...], "douyin": [...]}`; tắt bằng `"anh_bia": false` / `"caption": false`.
- Sau khi dựng: xem lại vị trí mặt máy dò trên từng ảnh (chấm tay `khoa` nếu sai), trích khung hình kiểm tra, gửi bản nhẹ, báo ngắn gọn.

## Lưu lịch sử (git)
- Thư mục là kho git (nhánh `main`). `.gitignore` chỉ giữ công cụ (`_tools/*.py`, `.bat`), `CLAUDE.md`, LUT `preset/*.cube`, plan `_work/plan_*.json`, `chat claude/`; KHÔNG lưu ảnh, video, nhạc, mẫu AI.
- Người dùng muốn: mỗi lần sửa/thêm công cụ, plan hay quy tắc thì commit ngay (lời nhắn tiếng Việt, ngắn, nói đã đổi gì) để xem lịch sử. Remote: kho RIÊNG TƯ `https://github.com/HanDanBa420/anh-mo-hinh` (origin/main) → push ngay sau mỗi commit (`git push`). Credential helper đặt trong config cục bộ của kho vì đường dẫn gh có dấu `.

- GitHub CLI: `C:\Users\teo`\tools\gh\bin\gh.exe` (v2.107.0, đã thêm vào PATH người dùng). Người dùng tự đăng nhập bằng `gh auth login`.
