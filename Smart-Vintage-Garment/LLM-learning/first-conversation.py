
from google import genai
import time
from google.genai import types
import os
from dotenv import load_dotenv

load_dotenv()

# =========================== คุยกับ Gemini ครั้งแรก ======================
API_KEY = os.getenv("API_KEY") 

client = genai.Client(api_key=API_KEY)

print("กำลังถาม Gemini... (อาจใช้เวลา 10 - 30 วินาที)")
start = time.time()

response = client.models.generate_content(
    model="gemini-3.1-flash-lite",
    contents="แนะนำวิธีซ่อมกางเกงยีนส์ที่ขาดตรงเข่า แบบสั้น ๆ",
)

print(f"ได้คำตอบแล้ว ใช้เวลา {time.time() - start:.1f} วินาที\n")
print(response.text)