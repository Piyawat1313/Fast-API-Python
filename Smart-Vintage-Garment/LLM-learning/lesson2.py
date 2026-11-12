import time
from google import genai
from google.genai import types
from collections import Counter
from dotenv import load_dotenv
import os

load_dotenv()


API_KEY = os.getenv("API_KEY")
MODEL = os.getenv("MODEL")

client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(timeout=120000)
)

DEFECT_TH = {"stain": "รอยเปื้อน", "tear": "รอยขาด", "missing_button":"กระดุมหลุด"}

def build_prompt(garment_type, defects):
    # ==== นับจำนวนแต่ละรอยตำหนิว่ามีกี่อัน
    counts = Counter(d["type"] for d in defects)

    # ===== แปลงผลเป็นข้อความแล้วเอาไปรวมกัน
    lines = [] 
    for t, n in counts.items():
        name = DEFECT_TH.get(t, t)
        lines.append(f"- {name} จำนวน {n} จุด")

    defect_text = "\n".join(lines)  

    return f"""คุณคือช่างซ่อมเสื้อผ้าวินเทจที่มีประสบการณ์มากกว่า 30 ปี
ข้อมูลสินค้า:
- ประเภทเสื้อผ้า: {garment_type}
- ตำหนิที่ระบบ AI ตรวจพบ:
{defect_text}
จงแนะนำวิธีซ่อมแซมสไตล์วินเทจที่คงความคลาสสิกของเสื้อผ้าชิ้นนี้และคุ้มค่าที่สุด

ข้อกำหนด:
- ตอบเป็นภาษาไทย ไม่เกิน 5 บรรทัด
- ระบุชื่อเทคนิคการซ่อม
- ประเมินค่าใช้จ่ายโดยประมาณเป็นเงินบาท"""


# ===== ข้อมูลตัวอย่าง (เหมือนที่ AI จะส่งมา) =====
garment_type = "M-65 Field Jacket"
defects = [
    {"type": "stain", "confidence": 0.91},
    {"type": "tear", "confidence": 0.87},
    {"type": "stain", "confidence": 0.65},
]


prompt = build_prompt(garment_type, defects)

print("===== PROMPT ที่จะส่ง =====")
print(prompt)
print("===========================\n")

start = time.time()
response = client.models.generate_content(
    model=MODEL, 
    contents=prompt,
)

print(f"ใช้เวลา {time.time() - start:.1f} วินาที\n")
print(response.text)