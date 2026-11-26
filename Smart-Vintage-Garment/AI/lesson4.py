import base64
import json
import uuid
from datetime import datetime, timezone

import cv2
import numpy as np
import onnxruntime as ort
import paho.mqtt.client as mqtt
import os

# ===== CONFIG =====
MODEL_PATH = "best.onnx"
IMAGE_PATH = "test.jpg"
GARMENT_TYPE = "Distressed T-Shirt"        # ประเภทเสื้อ (บทนี้กำหนดเอง)
CLASS_NAMES = ["Hole", "Scratch", "Stain"]
CONF_THRESHOLD = 0.4
NMS_THRESHOLD = 0.45
MAX_SIDE = 3000                             # ย่อรูปให้ด้านยาวไม่เกินนี้

MQTT_BROKER = os.getenv("MQTT_BROKER", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "garment/defect")        # ตั้งชื่อเฉพาะตัว กันชนกับคนอื่นบน broker สาธารณะ

session = ort.InferenceSession(MODEL_PATH, providers=["CPUExecutionProvider"])
input_name = session.get_inputs()[0].name


# ===== ฟังก์ชันจากบทที่ 6-7 =====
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


def detect(img):
    """รับรูป 1 รูป คืนค่า list ของตำหนิ ในรูปแบบที่พร้อมใส่ JSON"""
    blob, r, dw, dh = preprocess(img)
    preds = session.run(None, {input_name: blob})[0][0].T
    boxes, scores = preds[:, :4], preds[:, 4:]
    class_ids = scores.argmax(axis=1)
    confs = scores.max(axis=1)

    keep = confs > CONF_THRESHOLD
    boxes, class_ids, confs = boxes[keep], class_ids[keep], confs[keep]
    if len(boxes) == 0:
        return []

    h, w = img.shape[:2]
    cx, cy, bw, bh = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    x1 = np.clip((cx - bw / 2 - dw) / r, 0, w)
    y1 = np.clip((cy - bh / 2 - dh) / r, 0, h)
    x2 = np.clip((cx + bw / 2 - dw) / r, 0, w)
    y2 = np.clip((cy + bh / 2 - dh) / r, 0, h)

    nms_boxes = [[int(a), int(b), int(c - a), int(d - b)] for a, b, c, d in zip(x1, y1, x2, y2)]
    idxs = np.array(cv2.dnn.NMSBoxes(nms_boxes, confs.tolist(), CONF_THRESHOLD, NMS_THRESHOLD)).flatten()

    defects = []
    for i in idxs:
        defects.append({
            "class": CLASS_NAMES[class_ids[i]],
            "confidence": round(float(confs[i]), 2),
            "bbox": [int(x1[i]), int(y1[i]), int(x2[i]), int(y2[i])],
        })
    return defects


# ===== ฟังก์ชันใหม่ของบทนี้ =====
def resize_max(img, max_side):
    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale < 1:
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
    return img


def to_base64(img):
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return base64.b64encode(buf).decode("ascii")


# ===== 1. ตรวจจับ =====
img = cv2.imread(IMAGE_PATH)
if img is None:
    raise SystemExit(f"อ่านรูป {IMAGE_PATH} ไม่ได้")
img = resize_max(img, MAX_SIDE)            # ย่อก่อนตรวจ พิกัด bbox จะได้ตรงกับรูปที่ส่ง
defects = detect(img)
print(f"พบตำหนิ {len(defects)} จุด")

# ===== 2. แพ็ค JSON =====
payload = {
    "event_id": f"EVT-{uuid.uuid4().hex[:8].upper()}",
    "garment_type": GARMENT_TYPE,
    "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "image": to_base64(img),
    "defects": defects,
}
json_text = json.dumps(payload)

# แสดงตัวอย่างโดยย่อช่อง image (ข้อความยาวหลายหมื่นตัวอักษร พิมพ์ทั้งหมดจะท่วมจอ)
preview = {**payload, "image": f"<base64 ยาว {len(payload['image']):,} ตัวอักษร>"}
print(json.dumps(preview, ensure_ascii=False, indent=2))
print(f"ขนาดข้อความทั้งหมด: {len(json_text) / 1024:.1f} KB")

# ===== 3. ส่งขึ้น MQTT =====
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.connect(MQTT_BROKER, MQTT_PORT, 60)
client.loop_start()
client.publish(MQTT_TOPIC, json_text, qos=1).wait_for_publish()
print(f"🚀 ส่งไปที่ {MQTT_TOPIC} แล้ว")
client.loop_stop()
client.disconnect()