"""
Mock AI: ส่งข้อมูลปลอมตามรูปแบบจริงขึ้น MQTT ทุก ๆ INTERVAL วินาที
ใช้ทดสอบ Backend + LLM + Frontend ระหว่างที่ยังเทรนโมเดลไม่เสร็จ
"""
import os
import json
import time
import uuid
import base64
import random
from datetime import datetime, timezone

import cv2
import numpy as np
import paho.mqtt.client as mqtt

MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.emqx.io")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "garment/defect")
INTERVAL = float(os.getenv("INTERVAL", "10"))

GARMENTS = {
    "M-65 Field Jacket": (60, 90, 70),       # สีเขียวขี้ม้า (BGR)
    "Vintage 501 Jeans": (120, 70, 30),      # สียีนส์
    "Denim Trucker Jacket": (150, 100, 50),
    "Flannel Shirt": (40, 40, 160),          # สีแดง
}
DEFECT_TYPES = ["stain", "tear", "missing_button"]


def make_fake_sample():
    garment, color = random.choice(list(GARMENTS.items()))
    w, h = 640, 480
    img = np.full((h, w, 3), 235, np.uint8)
    cv2.rectangle(img, (120, 60), (520, 440), color, -1)  # ตัวเสื้อ
    cv2.putText(img, garment, (130, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (50, 50, 50), 2)

    defects = []
    for _ in range(random.randint(0, 3)):
        cls = random.choice(DEFECT_TYPES)
        cx, cy = random.randint(170, 470), random.randint(110, 390)
        r = random.randint(15, 35)
        if cls == "stain":
            cv2.circle(img, (cx, cy), r, (30, 60, 90), -1)
        elif cls == "tear":
            cv2.line(img, (cx - r, cy - r), (cx + r, cy + r), (20, 20, 20), 4)
        else:
            cv2.circle(img, (cx, cy), 8, (200, 200, 200), 2)
            r = 12
        defects.append({
            "class": cls,
            "confidence": round(random.uniform(0.55, 0.95), 2),
            "bbox": [cx - r, cy - r, cx + r, cy + r],  # [x1, y1, x2, y2]
        })
    return garment, img, defects


def to_base64_jpeg(img):
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return base64.b64encode(buf).decode("ascii")


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
while True:
    try:
        client.connect(MQTT_BROKER, MQTT_PORT, 60)
        break
    except Exception as e:
        print(f"รอ MQTT Broker... ({e})")
        time.sleep(2)
client.loop_start()
print(f"Mock AI เริ่มส่งข้อมูลไปที่ {MQTT_BROKER} topic={MQTT_TOPIC} ทุก {INTERVAL} วินาที (Ctrl+C เพื่อหยุด)")

try:
    while True:
        garment, img, defects = make_fake_sample()
        payload = {
            "event_id": f"EVT-{uuid.uuid4().hex[:8].upper()}",
            "garment_type": garment,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "image": to_base64_jpeg(img),
            "defects": defects,
        }
        client.publish(MQTT_TOPIC, json.dumps(payload), qos=1).wait_for_publish()
        print(f"[MOCK] 🚀 {payload['event_id']} | {garment} | {[d['class'] for d in defects]}")
        time.sleep(INTERVAL)
except KeyboardInterrupt:
    pass
finally:
    client.loop_stop()
    client.disconnect()