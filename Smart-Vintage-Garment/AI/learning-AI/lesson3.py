import cv2
import numpy as np
import onnxruntime as ort

MODEL_PATH = "best.onnx"
IMAGE_PATH = "test.jpg"
CLASS_NAMES = ["Hole", "Scratch", "Stain"]

# คะแนนขั้นต่ำ
CONF_THRESHOLD = 0.2

# IoU เกินเท่านี้ = กรอบซ้ำ
NMS_THRESHOLD = 0.45
COLORS = {"Hole": (0, 0, 255), "Scratch": (0, 165, 255), "Stain": (255, 0, 255)} # BGR

session = ort.InferenceSession(MODEL_PATH, providers=["CPUExecutionProvider"])
input_name = session.get_inputs()[0].name

def letterbox(img, size=640):
    h, w = img.shape[:2]
    r = min(size / w, size / h)
    nw, nh = int(round(w * r)), int(round(h * r))
    canvas = np.full((size, size, 3), 114, dtype=np.uint8)
    dw, dh = (size - nw) // 2, (size - nh) // 2
    canvas[dh:dh + nh, dw:dw + nw] = cv2.resize(img, (nw, nh))
    return canvas, r, dw, dh

def preprocess(img):
    padded, r, dw, dh = letterbox(img)
    blob = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB).transpose(2, 0, 1)
    blob = blob.astype(np.float32)[np.newaxis] / 255.0
    return blob, r, dw, dh

# รันโมเดล
img = cv2.imread(IMAGE_PATH)
if img is None:
    raise SystemExit(f"อ่านรูป {IMAGE_PATH} ไม่ได้")
blob, r, dw, dh = preprocess(img)

preds = session.run(None, {input_name: blob})[0][0].T
boxes = preds[:, :4]
scores = preds[:, 4:]

# แต่ละกรอบ คลาสไหนคะแนนสูงสุด
class_ids = scores.argmax(axis=1)

# และคะแนนนั้นเท่าไร
confs = scores.max(axis=1)
print(f"กรอบทั้งหมด : {len(preds)}")


# ตัดกรอบที่ไม่มั่นใจ
keep = confs > CONF_THRESHOLD
boxes, class_ids, confs = boxes[keep], class_ids[keep], confs[keep]
print(f"ผ่านเกณฑ์ conf {CONF_THRESHOLD} : {len(boxes)}")


# แปลงพิกัดกลับเป็นรูปจริง
h, w = img.shape[:2]
cx, cy, bw, bh = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
x1 = np.clip((cx - bw / 2 - dw) / r, 0, w)
y1 = np.clip((cy - bh / 2 - dh) / r, 0, h)
x2 = np.clip((cx + bw / 2 - dw) / r, 0, w)
y2 = np.clip((cy + bh / 2 - dh) / r, 0, h)


# NMS ตัดกรอบซ้ำ
nms_boxes = [[int(a), int(b), int(c - a), int(d - b)] for a, b, c, d in zip(x1, y1, x2, y2)]
idxs = cv2.dnn.NMSBoxes(nms_boxes, confs.tolist(), CONF_THRESHOLD, NMS_THRESHOLD)
idxs = np.array(idxs).flatten()
print(f"หลัง NMS           : {len(idxs)}")



# วาดกรอบและสรุปผล
print("\nตำหนิที่พบ:")
for i in idxs:
    name = CLASS_NAMES[class_ids[i]]
    color = COLORS.get(name, (0, 255, 0))
    p1, p2 = (int(x1[i]), int(y1[i])), (int(x2[i]), int(y2[i]))

    cv2.rectangle(img, p1, p2, color, 2)
    label = f"{name} {confs[i]:.2f}"
    cv2.putText(img, label, (p1[0], max(p1[1] - 6, 14)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
    print(f"  - {label}  bbox [x1, y1, x2, y2] = [{p1[0]}, {p1[1]}, {p2[0]}, {p2[1]}]")

cv2.imwrite("./results/result.jpg", img)
print("\nบันทึกภาพผลลัพธ์ที่ result.jpg")
