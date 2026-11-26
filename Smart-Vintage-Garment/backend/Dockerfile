# เริ่มจาก Python เวอร์ชันเล็ก
FROM python:3.12-slim

# ทำงานในโฟลเดอร์ /app ภายใน container
WORKDIR /app

# ติดตั้งไลบรารีก่อน แล้วค่อยคัดลอกโค้ด เพื่อให้ Docker จำ cache เวลาแก้โค้ดจะไม่ต้องติดตั้งใหม่ทั้งหมด
COPY requirements.txt . 

# --host 0.0.0.0 สำคัญมาก ถ้าใช้ 127.0.0.1 จะไม่มีใครเข้าถึง container จากข้างนอกได้
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py . 
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]