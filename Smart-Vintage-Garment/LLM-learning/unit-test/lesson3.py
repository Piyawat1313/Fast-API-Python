import json 
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
import time
from collections import Counter
import os
from dotenv import load_dotenv


load_dotenv()

# ==== บังคับให้ LLM ตอบเป็น JSON =====
API_KEY = os.getenv("API_KEY")
MODEL = os.getenv("MODEL")
client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(timeout=120000))

# ===  กำหนดข้อมูลเบื้องต้น === 
DEFECT_TH = {"stain": "รอยเปื้อน", "tear": "รอยขาด", "missing_button": "กระดุมหลุด"}


# ==== บังคับด้วย Schema ====
class Restoration(BaseModel):
    restoration_method: str = Field(description="วิธีซ่อมเป็นขั้นตอนสั้นๆ ภาษาไทย")
    estimated_cost: int = Field(description="ค่าใช้จ่ายโดยประมาณ หน่วยบาท")


# === สร้าง prompt === 
def build_prompt(garment_type, defects):
    counts = Counter(d["type"] for d in defects)
    lines = [f"- {DEFECT_TH.get(t,t)} จำนวน {n} จุด" for t, n in counts.items()]
    defect_text = "\n".join(lines)

    # ข้อกำหนดเปลี่ยนจาก "ไม่เกิน 5 บรรทัด" เป็นการอธิบายแต่ละช่อง
    return f"""คุณคือช่างซ่อมเสื้อผ้าวินเทจที่มีประสบการณ์มากกว่า 30 ปี

ข้อมูลสินค้า:
- ประเภทเสื้อผ้า: {garment_type}
- ตำหนิที่ระบบ AI ตรวจพบ:
{defect_text}

จงแนะนำวิธีซ่อมแซมสไตล์วินเทจที่คงความคลาสสิกของเสื้อผ้าชิ้นนี้และคุ้มค่าที่สุด

ข้อกำหนด:
- restoration_method: อธิบายวิธีซ่อมเป็นขั้นตอนสั้น ๆ ภาษาไทย
- estimated_cost: ราคาประเมินในประเทศไทย เป็นตัวเลขจำนวนเต็มหน่วยบาท"""


# กำหนดการส่งข้อมูลให้ LLM ตอบกลับมา  
garment_type = "M-65 Field Jacket"
defects = [
    {"type": "stain", "confidence": 0.91},
    {"type": "tear", "confidence": 0.87},
    {"type": "stain", "confidence": 0.65},
]

# จับเวลา
start = time.time()

# ให้ model ตอบกลับมาเป็นรูปแบบ JSON
response = client.models.generate_content(
    model=MODEL,
    contents=build_prompt(garment_type, defects),
    config=types.GenerateContentConfig(
        response_mime_type="application/json",   # ★ 4. ตอบเป็น JSON เท่านั้น
        response_schema=Restoration,              #      และต้องตรงตามแบบฟอร์มนี้
        temperature=0.4,                          #      คำตอบสม่ำเสมอขึ้น (อธิบายด้านล่าง)
    ),
)

print(f"ใช้เวลา {time.time() - start:.1f} วินาที\n")

print("===== ข้อความดิบ =====")
print(response.text)

result = response.parsed                      # ได้เป็น object Restoration พร้อมใช้
print("\n===== อ่านทีละช่อง =====")
print("วิธีซ่อม:", result.restoration_method)
print("ราคา:", result.estimated_cost, "บาท")
print("ราคา + ค่าส่ง 50 บาท =", result.estimated_cost + 50)