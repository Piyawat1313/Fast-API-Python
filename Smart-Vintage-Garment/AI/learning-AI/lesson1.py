import cv2 
import numpy as np
import onnxruntime as ort

MODEL_PATH = "best.onnx"
IMAGE_PATH = "test.jpg"
CLASS_NAMES = ["Hole", "Scratch", "Stain"]

# =====================================================================
# 6.1 ส่องดูโมเดล: รับอะไร ส่งอะไรออกมา
# =====================================================================
session = ort.InferenceSession(MODEL_PATH, providers=["CPUExecutionProvider"])

inp = session.get_inputs()[0]
out = session.get_outputs()[0]
print("ขาเข้า :", inp.name, inp.shape)
print("ขาออก :", out.name, out.shape)

n_clasess = out.shape[1] - 4
print(f"โมเดลนี้มี {n_clasess} คลาส")

# 6.2 จัดรูปให้ตรงกับที่โมเดลต้องการ
def letterbox(img, size=640):
    h, w = img.shape[:2]
    r = min(size / w, size / h)
    nw, nh = int(round(w * r)), int(round(h * r))
    resized = cv2.resize(img, (nw, nh))

    # ผืนสีเทา 640x640
    canvas = np.full((size, size, 3), 114, dtype=np.uint8)

    # ระยะขอบซ้ายและบน
    dw, dh = (size - nw) //2, (size - nh) // 2

    # วางรูปตรงกลาง
    canvas[dh:dh + nh, dw:dw + nw] = resized
    return canvas, r, dw, dh

img = cv2.imread(IMAGE_PATH)

if img is None:
    raise SystemExit(f"อ่านรูป {IMAGE_PATH} ไม่ได้ กรุณาเช็คชื่อไฟล์อีกครั้ง")
print("\nรูปต้นฉบับ:", img.shape)

padded, r, dw, dh = letterbox(img)
cv2.imwrite("letterboxed.jpg", padded)
print(f"letterbox: {padded.shape} | อัตราย่อ {r:.3f} | ขอบซ้าย {dw} ขอบบน {dh}")


# 1. BGR -> RGB
blob = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB)

# 2. (640,640,3) -> (3,640,640)
blob = blob.transpose(2, 0, 1)

# 3. 0-255 -> 0.0-1.0
blob = blob.astype(np.float32) / 255.0

# 4. (3,640,640) -> (1,3,640,640)
blob = blob[np.newaxis]
print("blob:", blob.shape, blob.dtype)


# 6.3 รันโมเดล
output = session.run(None, {inp.name: blob})[0]
print("\nผลลัพธ์:", output.shape)


# 6.4 อ่านผลลัพธ์

# (7, 8400) -> (8400, 7) แต่ละแถว = 1 กรอบ
preds = output[0].T
print("preds:", preds.shape)

# cx, cy, w, h
boxes = preds[:, :4]

# คะแนนของแต่ละคลาส
scores = preds[:, 4:]
print("scores:", scores.shape)

best_score_each = scores.max(axis=1)
i = best_score_each.argmax()
cls_id = scores[i].argmax()

print(f"\nกรอบที่มั่นใจที่สุด: แถวที่ {i}")
print(f"  คลาส : {cls_id} = {CLASS_NAMES[cls_id]}")
print(f"  คะแนน: {best_score_each[i]:.2f}")
print("  กรอบ (cx, cy, w, h):", boxes[best_score_each > 0.1].round(0))

print("\nกรอบที่คะแนนเกิน 0.4 มีทั้งหมด:", (best_score_each > 0.4).sum(), "กรอบ")