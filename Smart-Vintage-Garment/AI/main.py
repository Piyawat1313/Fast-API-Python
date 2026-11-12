import os
import json
import time
import uuid
import base64
from datetime import datetime, timezone
 
import cv2
import numpy as np
import onnxruntime as ort
import paho.mqtt.client as mqtt
 
# =====================================================================
# CONFIG
# =====================================================================
MODEL_PATH = os.getenv("MODEL_PATH", "best.onnx")
IMAGE_DIR = os.getenv("IMAGE_DIR", "./images")

CLASS_NAMES = os.getenv("CLASS_NAMES", "stain,tear").split(",")
CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD", "0.4"))
NMS_THRESHOLD = 0.45
INPUT_SIZE = 640
OUTPUT_SIZE = 800
INTERVAL = float(os.getenv("INTERVAL", "5"))
LOOP = os.getenv("LOOP", "0") == "1"
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp")

MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.emqx.io")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "garment/defect")


# =====================================================================
# PRE / POST PROCESSING
# =====================================================================
def letterbox(img, size=INPUT_SIZE):
    """ย่อรูปโดยคงสัดส่วน แล้วเติมขอบสีเทาให้เป็นสี่เหลี่ยมจัตุรัส (แบบเดียวกับตอนเทรน YOLO)"""
    h, w = img.shape[:2]
    r = min(size / w, size / h)
    nw, nh = int(round(w * r)), int(round(h * r))
    dw, dh = (size - nw) // 2, (size - nh) // 2
    canvas = np.full((size, size, 3), 114, np.uint8)
    canvas[dh:dh + nh, dw:dw + nw] = cv2.resize(img, (nw, nh))
    return canvas, r, dw, dh
 
 
def postprocess(raw_output, img_shape, r, dw, dh):
    """แปลง output ของ YOLOv8 เป็น list ของ (class_id, confidence, [x1, y1, x2, y2]) บนรูปต้นฉบับ"""
    preds = np.squeeze(raw_output).T          # (8400, 4 + จำนวนคลาส)
    scores = preds[:, 4:]
    class_ids = np.argmax(scores, axis=1)
    confs = scores[np.arange(len(scores)), class_ids]
    keep = confs > CONF_THRESHOLD
    preds, class_ids, confs = preds[keep], class_ids[keep], confs[keep]
    if len(preds) == 0:
        return []
 
    # (cx, cy, w, h) บนภาพ 640 -> ตัดขอบ letterbox -> หารสเกลกลับเป็นพิกัดรูปต้นฉบับ
    h, w = img_shape[:2]
    cx, cy, bw, bh = preds[:, 0], preds[:, 1], preds[:, 2], preds[:, 3]
    x1 = np.clip((cx - bw / 2 - dw) / r, 0, w)
    y1 = np.clip((cy - bh / 2 - dh) / r, 0, h)
    x2 = np.clip((cx + bw / 2 - dw) / r, 0, w)
    y2 = np.clip((cy + bh / 2 - dh) / r, 0, h)
 
    nms_boxes = [[int(a), int(b), int(c - a), int(d - b)] for a, b, c, d in zip(x1, y1, x2, y2)]
    idxs = cv2.dnn.NMSBoxes(nms_boxes, confs.tolist(), CONF_THRESHOLD, NMS_THRESHOLD)
    return [
        (int(class_ids[i]), float(confs[i]), [float(x1[i]), float(y1[i]), float(x2[i]), float(y2[i])])
        for i in np.array(idxs).flatten()
    ]
 
 
def detect(session, input_name, img):
    padded, r, dw, dh = letterbox(img)
    blob = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB).transpose(2, 0, 1)[None].astype(np.float32) / 255.0
    output = session.run(None, {input_name: blob})[0]
    return postprocess(output, img.shape, r, dw, dh)
 
 
def resize_for_output(img):
    h, w = img.shape[:2]
    scale = min(1.0, OUTPUT_MAX_SIDE / max(h, w))
    if scale < 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
    return img, scale
 
 
def to_base64_jpeg(img):
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return base64.b64encode(buf).decode("ascii")
 
 
def list_images(root):
    """คืนค่า (path, garment_type) โดยใช้ชื่อโฟลเดอร์ย่อยเป็นประเภทเสื้อผ้า"""
    items = []
    root_abs = os.path.abspath(root)
    for dirpath, _, files in os.walk(root):
        garment = "Unknown Garment" if os.path.abspath(dirpath) == root_abs else os.path.basename(dirpath)
        for f in sorted(files):
            if f.lower().endswith(IMAGE_EXTS):
                items.append((os.path.join(dirpath, f), garment))
    return items
 
 
def class_name_of(cid):
    return CLASS_NAMES[cid] if cid < len(CLASS_NAMES) else f"class_{cid}"
 
 
# =====================================================================
# MAIN
# =====================================================================
def main():
    print("กำลังโหลดโมเดล...")
    session = ort.InferenceSession(MODEL_PATH, providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name
    n_classes = session.get_outputs()[0].shape[1] - 4
    print(f"โมเดลมี {n_classes} คลาส | CLASS_NAMES = {CLASS_NAMES}")
    if n_classes != len(CLASS_NAMES):
        print("⚠️ จำนวนคลาสในโมเดลไม่ตรงกับ CLASS_NAMES ตรวจ data.yaml อีกครั้ง")
 
    images = list_images(IMAGE_DIR)
    if not images:
        print(f"Error: ไม่พบรูปใน {IMAGE_DIR}")
        return
    print(f"พบรูป {len(images)} รูป")
 
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    while True:
        try:
            client.connect(MQTT_BROKER, MQTT_PORT, 60)
            break
        except Exception as e:
            print(f"รอ MQTT Broker... ({e})")
            time.sleep(2)
    client.loop_start()
 
    try:
        while True:
            for path, garment in images:
                img = cv2.imread(path)
                if img is None:
                    print(f"⚠️ อ่านรูปไม่ได้: {path}")
                    continue
 
                detections = detect(session, input_name, img)
                out_img, scale = resize_for_output(img)
                defects = [
                    {
                        "class": class_name_of(cid),
                        "confidence": round(conf, 2),
                        # bbox อยู่ในพิกัดของรูปที่ส่งออกไป เพื่อให้ Frontend วาดกรอบได้ตรง
                        "bbox": [int(v * scale) for v in box],
                    }
                    for cid, conf, box in detections
                ]
                payload = {
                    "event_id": f"EVT-{uuid.uuid4().hex[:8].upper()}",
                    "garment_type": garment,
                    "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "image": to_base64_jpeg(out_img),
                    "defects": defects,
                }
                client.publish(MQTT_TOPIC, json.dumps(payload), qos=1).wait_for_publish()
                print(f"[AI] 🚀 {os.path.basename(path)} | {garment} | {[d['class'] for d in defects]}")
                time.sleep(INTERVAL)
            if not LOOP:
                break
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()
 
 
if __name__ == "__main__":
    main()
 