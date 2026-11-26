import requests

data = {
    "garment_type": "Vintage 501 Jeans",
    "defects": [
        {"type": "tear", "confidence": 0.88},
        {"type": "missing_button", "confidence": 0.72},
    ],
}

print("กำลังส่งข้อมูลไปที่ LLM Service...")
r = requests.post("http://localhost:8000/analyze", json=data, timeout=150)

print("สถานะ:", r.status_code)
result = r.json()
print("วิธีซ่อม:", result["restoration_method"])
print("ราคา:", result["estimated_cost"], "บาท")