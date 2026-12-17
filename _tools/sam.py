"""MobileSAM (ONNX, _tools/models): khoanh vung theo diem cham. Dung de bo de / chan de khi tach nen.
    m = sam.khoanh(img_rgb_uint8, diem=[(x, y), ...], nhan=[1, 0, ...])  -> list (mat na bool, diem tin cay)
nhan 1 = giu (thuoc vat can khoanh), 0 = bo."""
import os
import numpy as np, cv2

_D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models')
_enc = _dec = None


def _tai():
    global _enc, _dec
    if _enc is None:
        import onnxruntime as ort
        p = ['CPUExecutionProvider']
        _enc = ort.InferenceSession(os.path.join(_D, 'mobile_sam_image_encoder.onnx'), providers=p)
        _dec = ort.InferenceSession(os.path.join(_D, 'sam_mask_decoder_multi.onnx'), providers=p)


class Anh:
    """Ma hoa anh 1 lan, khoanh nhieu lan."""
    def __init__(self, img):
        _tai()
        self.H, self.W = img.shape[:2]
        self.k = 1024 / max(self.H, self.W)
        r = cv2.resize(img, (round(self.W * self.k), round(self.H * self.k)), interpolation=cv2.INTER_AREA)
        self.emb = _enc.run(None, {'input_image': r.astype(np.float32)})[0]

    def khoanh(self, diem, nhan):
        pc = np.array([[[x * self.k, y * self.k] for x, y in diem] + [[0, 0]]], np.float32)
        pl = np.array([list(nhan) + [-1]], np.float32)
        m, iou, _ = _dec.run(None, {'image_embeddings': self.emb, 'point_coords': pc, 'point_labels': pl,
                                     'mask_input': np.zeros((1, 1, 256, 256), np.float32),
                                     'has_mask_input': np.zeros(1, np.float32),
                                     'orig_im_size': np.array([self.H, self.W], np.float32)})
        return [(m[0, i] > 0, float(iou[0, i])) for i in range(m.shape[1])]
