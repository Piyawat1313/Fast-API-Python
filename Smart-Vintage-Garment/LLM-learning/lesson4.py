import os
import time
import random
from collections import Counter
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from google import genai
from google.genai import types, errors




# อ่าน API Key ตอนรันไทม์ ไม่ใช้ dotenv
API_KEY = os.getenv("API_KEY")
MODEL = os.getenv("MODEL")
MODEL_FALLBACK = os.getenv("MODEL_FALLBACK")

client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(timeout=120000))

app = FastAPI(title="Vintage Restoration LLM Service")

DEFECT_TH = {"stain": "รอยเปื้อน", "tear": "รอยขาด", "missing_button": "กระดุมหลุด"}


# ===== แบบฟอร์มขาเข้า (จาก Backend) =====
class Defect(BaseModel):
    type: str
    confidence: float


class AnalyzeRequest(BaseModel):
    garment_type: str
    defects: list[Defect]


# ===== แบบฟอร์มขาออก (บังคับ Gemini และส่งกลับ Backend) =====
class Restoration(BaseModel):
    restoration_method: str = Field(description="วิธีซ่อมเป็นขั้นตอนสั้นๆ ภาษาไทย ระบุชื่อเทคนิค")
    estimated_cost: int = Field(description="ค่าแรงรวมค่าวัสดุโดยประมาณ หน่วยบาท")
    reason: str = Field(description="เหตุผลที่วิธีนี้คงความคลาสสิกและคุ้มค่า")


# สร้าง Prompt
def build_prompt(req: AnalyzeRequest) -> str:
    counts = Counter(d.type for d in req.defects)
    lines = [f"- {DEFECT_TH.get(t, t)} จำนวน {n} จุด" for t, n in counts.items()]
    defect_text = "\n".join(lines)

    return f"""คุณคือช่างซ่อมเสื้อผ้าวินเทจที่มีประสบการณ์มากกว่า 30 ปี

ข้อมูลสินค้า:
- ประเภทเสื้อผ้า: {req.garment_type}
- ตำหนิที่ระบบ AI ตรวจพบ:
{defect_text}

จงแนะนำวิธีซ่อมแซมสไตล์วินเทจที่คงความคลาสสิกของเสื้อผ้าชิ้นนี้และคุ้มค่าที่สุด

ข้อกำหนด:
- restoration_method: อธิบายวิธีซ่อมเป็นขั้นตอนสั้น ๆ ภาษาไทย
- estimated_cost: ราคาประเมินในประเทศไทย เป็นตัวเลขจำนวนเต็มหน่วยบาท
- reason: เหตุผลสั้น ๆ"""


RETRY_CODES = {429, 500, 503, 504}  # error ชั่วคราว 
TRIES_PER_MODEL = 2

def call_gemini(prompt: str):
    models = [m for m in (MODEL, MODEL_FALLBACK) if m] 
    last_error = None
    for model in models:
        for attempt in range(1, TRIES_PER_MODEL + 1):
            try:
                return client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=Restoration,
                        temperature=0.4,
                    ),
                )
            except errors.APIError as e:
                last_error = e
                if e.code not in RETRY_CODES:
                    raise
                wait = 2 ** attempt + random.random()
                print(f"[LLM] {model} ได้ {e.code} (ครั้งที่ {attempt}) รอ {wait:.1f} วินาที")
                time.sleep(wait)
        print(f"[LLM] ข้ามจาก {model} ไปโมเดลถัดไป")
    raise last_error


# ===== Endpoints =====
@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL, "api_key_set": bool(API_KEY)}


# แก้ไขข้อมูล
@app.post("/analyze", response_model=Restoration)
def analyze(req: AnalyzeRequest):
    if not API_KEY:
        raise HTTPException(status_code=500, detail="ยังไม่ได้ตั้งค่า API_KEY")

    if not req.defects:
        raise HTTPException(status_code=400, detail="ไม่มีข้อมูลตำหนิ")

    print(f"[LLM] ได้รับ {req.garment_type}: {[d.type for d in req.defects]}")

    # จับเวลา
    start = time.time()

    try: 
        response = call_gemini(build_prompt(req))
        result = response.parsed
    except Exception as e:
        print(f"[LLM] ❌ ผิดพลาด: {e}")
        raise HTTPException(status_code=502, detail=f"LLM error: {e}")

    if result is None:
        raise HTTPException(status_code=502, detail="LLM ตอบกลับไม่ตรงรูปแบบ JSON")

    print(f"[LLM] ✅ {result.estimated_cost} บาท ({time.time() - start:.1f} วินาที)")
    return result