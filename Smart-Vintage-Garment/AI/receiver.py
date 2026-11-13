import base64
import json

import cv2
import numpy as np
import paho.mqtt.client as mqtt

MQTT_BROKER = "broker.emqx.io"
MQTT_TOPIC = "garment/defect/piyaw"      # ต้องตรงกับฝั่งส่ง


def on_connect(client, userdata, flags, reason_code, properties):
    print(f"เชื่อมต่อแล้ว กำลังรอข้อมูลที่ {MQTT_TOPIC} ...")
    client.subscribe(MQTT_TOPIC, qos=1)


def on_message(client, userdata, msg):
    data = json.loads(msg.payload)
    print(f"\n📥 ได้รับ {data['event_id']} | {data['garment_type']} | {data['timestamp']}")
    for d in data["defects"]:
        print(f"   - {d['class']} {d['confidence']} bbox {d['bbox']}")

    # แปลง base64 กลับเป็นรูป
    img_bytes = base64.b64decode(data["image"])
    img = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)

    for d in data["defects"]:
        x1, y1, x2, y2 = d["bbox"]
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 255), 2)

    filename = f"./results/received_{data['event_id']}.jpg"
    cv2.imwrite(filename, img)
    print(f"   บันทึกรูปที่ได้รับไว้ที่ {filename}")


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(MQTT_BROKER, 1883, 60)
client.loop_forever()