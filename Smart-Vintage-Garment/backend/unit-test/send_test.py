import json
import paho.mqtt.client as mqtt

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.connect("localhost", 1883)
client.loop_start()

msg = {
    "event_id": "EVT-TEST0010",
    "garment_type": "Distressed T-Shirt",
    "timestamp": "2026-11-24T10:00:00Z",
    "image": "",
    "defects": [
        {"class": "Stain", "confidence": 0.85, "bbox": [10, 20, 110, 120]},
        {"class": "Hole", "confidence": 0.72, "bbox": [200, 50, 260, 110]},
    ],
}
client.publish("garment/defect", json.dumps(msg), qos=1).wait_for_publish()
print("sent!")
client.loop_stop()
client.disconnect()