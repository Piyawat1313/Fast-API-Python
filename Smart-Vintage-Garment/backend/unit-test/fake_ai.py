import json
import paho.mqtt.client as mqtt

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.connect("localhost", 1883)

msg = {
    "garment_id": "M65-001",
    "garment_style": "M-65",
    "defect_type": "Tear",
    "confidence": 0.91,
    "bbox": {"x": 120, "y": 80, "w": 60, "h": 40},
    "image_url": "",
}
client.publish("garment/defect", json.dumps(msg), qos=1)
client.disconnect()
print("sent!")