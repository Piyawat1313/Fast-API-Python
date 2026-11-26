# ภาพรวมของ backend
!["requirement"](./backend.jpg)


## Todo List
- [X] ตั้งโปรเจกต์ + API เปล่าๆ
    - [X] เปิด /health ในเบราว์เซอร์ได้

- [X] ต่อ Database + สร้างตาราง
    - [X] มีไฟล์ DB และตาราง defects

- [X] API ดึงข้อมูล /api/defects
    - [X] เห็น JSON ที่เราใส่ไปเอง

- [X] MQTT Subscriber
    - [X] ส่งข้อความ MQTT แล้วข้อมูลเข้า DB เอง

- [X] เรียก LLM Service
    - [X] ข้อมูลมีคำแนะนำการซ่อมเพิ่มขึ้นมา

- [ ] Docker Compose
    - [ ] รันทั้งระบบด้วยคำสั่งเดียว


## ตั้งโปรเจกต์ + API แรก
1. `สร้างโฟลเดอร์และ virtual environment`
```bash
python -m venv venv --> สร้างสภาพแวดล้อมเสมือน
```
2. `เปิดใช้งาน venv`
```bash
venv\Scripts\activate
```
3. `ติดตั้งไลบรารี`
```bash
pip install fastapi "uvicorn[standard]"
```
- FastAPI คือ framework สร้าง API
- Uvicorn คือตัวรัน server ที่เปิดพอร์ตรอรับ request

4. `การรันโปรแกรม`
```bash
uvicorn main:app --port 8080 --reload
```
- `main:app คือไฟล์ main.py ตัวแปร app`
- `--reload คือแก้โค้ดแล้ว server รีสตาร์ทเอง`


## ต่อ Database + สร้างตาราง 
1. `ติดตั้งไลบรารี`
```bash
pip install sqlalchemy
```
2. `อธิบายโค้ดที่เขียน`
- `SQLAlchemy:` ตัวกลางที่ให้เราเขียน Python แทน SQL ตำแหน่งเดียวกับ GORM ใน Go
- `DB_URL:` ที่อยู่ DB ค่าเริ่มต้นคือไฟล์ garment.db ตอนขึ้น Docker เราจะส่งค่าใหม่เข้ามาเปลี่ยนเป็น Postgres โดยไม่ต้องแก้โค้ด
- `engine:` ตัวเชื่อมต่อ DB
- `SessionLocal:` โรงงานสร้าง "session" แต่ละครั้งที่ต้องอ่าน/เขียนข้อมูลเราจะเปิด session หนึ่งอัน
- `class Defect:` ตัวแทนของตารางหนึ่งตาราง แต่ละ Column คือหนึ่งคอลัมน์
- `status:` เริ่มที่ pending พอ LLM ตอบแล้วเปลี่ยนเป็น analyzed หรือ failed ถ้าล้มเหลว
- `to_dict():` แปลง 1 แถวเป็น dict เพื่อส่งเป็น JSON
- `create_all:` สั่งสร้างตารางจากคลาสที่เราเขียน
3. `รันและตรวจสอบ` 
```bash
uvicorn main:app --port 8080 --reload
```
4. `การเช็คตารางว่ามีจริงๆ`
```bash
python -c "import sqlite3; print(sqlite3.connect('garment.db').execute(\"select name from sqlite_master where type='table'\").fetchall())"
```


## API ดึงข้อมูล 
1. อธิบายโค้ด
- `CORSMiddleware:` ถ้าไม่ใส่ เบราว์เซอร์จะบล็อกเมื่อ React Backend เพราะต่าง origin
- `order_by(Defect.id.desc()):` เรียงจากใหม่ไปเก่า ให้รายการล่าสุดอยู่บนสุดของ Dashboard
- `.all():` ดึงทุกแถวเป็น list
- `r.to_dict():` แปลงแถว DB เป็น dict เพื่อให้ FastAPI ส่งเป็น JSON
- `/api/defects/{defect_id}:` {defect_id} คือตัวแปรใน URL เช่น /api/defects/1 และ : int ทำให้ FastAPI ตรวจชนิดให้เอง
- `HTTPException(404):` ถ้าไม่เจอข้อมูล ตอบ 404 แทนที่จะ error ใส่หน้าผู้ใช้


## MQTT Subscriber
1. `MQTT:` MQTT ทำงานแบบ ไปรษณีย์ที่มีตู้กลาง มี 3 บทบาท

|บทบาท|who|หน้าที่|
|------|----|----|
|`Broker`|`Mosquitto`|`ตู้กลางรับส่งข้อความ`|
|`Publisher`|`AI`|`ส่งข้อความเข้า topic garment/defect`|
|`Subsciber`|`Backend`|`สมัครรอฟัง topic นั้น มีข้อความเข้ามาได้รับทันที`|

2. `อธิบายโค้ด`
- `on_connect:` ถูกเรียกเมื่อต่อ broker สำเร็จ แล้วสมัครรับ topic ตรงนี้ เพื่อให้ reconnect แล้วสมัครใหม่เอง
- `qos=1:` รับประกันว่าข้อความถึงอย่างน้อย 1 ครั้ง (ไม่หายเงียบๆ)
- `on_message:` ถูกเรียกทุกครั้งที่มีข้อความเข้า topic
- `json.loads(msg.payload):` แปลงข้อความ (bytes) เป็น dict
- `try/except:` ถ้า AI ส่ง JSON เสียมา โปรแกรมต้องไม่ล่ม แค่ log แล้วข้าม
- `connect_async + loop_start():` ต่อ broker ใน thread เบื้องหลัง ไม่บล็อก FastAPI
- `lifespan:` โค้ดก่อน yield รันตอน server เริ่ม โค้ดหลัง yield รันตอนปิด

3. `ถ้าติดปัญหา`
- `ไม่มี log MQTT connected:` Mosquitto ยังไม่รัน (เช็ก netstat -an | findstr 1883)
- `ConnectionRefusedError:` Mosquitto ยังไม่รัน (เช็ก netstat -an | findstr 1883)
- `ส่งแล้วไม่มี saved defect:` topic สะกดไม่ตรง หรือ JSON เสีย ดู log bad message
- `TypeError เรื่อง CallbackAPIVersion:` paho-mqtt เป็นเวอร์ชันเก่า รัน pip install -U "paho-mqtt>=2.0"


## เรียก LLM Service 
1. install Library
```bash
pip install requests
```
2. ทำ Rollback model กันไม่ให้เกิด 503 
3. 

## Docker Compose Todo List
- [X] แพ็ค Backend เป็น container ตัวเดียว
    - [X] /health ตอบจาก container

- [X] แพ็ค LLM Service
    - [X] /health ของ LLM ตอบจาก container

- [X] แพ็ค AI
    - [X] สคริปต์ AI รันใน container ได้

- [X] docker-compose.yml ต่อ Mosquitto + Backend
    - [X] สองตัวคุยกันเองในเครือข่าย Docker

- [ ] เพิ่ม LLM + AI เข้า compose
    - [ ] ครบทั้ง 4 ส่วน

- [ ] docker compose up คำสั่งเดียว
    - [ ] ข้อมูลไหลจาก AI → analyzed

### แพ็ค Backend เป็น container
`Image:` แพ็กเกจสำเร็จรูป เหมือนไฟล์ติดตั้ง
`Container:` image ที่กำลังรันอยู่ เหมือนโปรแกรมที่เปิดใช้งาน
`Dockerfile:` สูตรบอกว่าจะสร้าง image ยังไง

### เช็กว่ามี Docker พร้อมใช้
```bash
docker --version
docker info
```
- ถ้า docker info ขึ้นข้อมูลยาวๆ แปลว่าพร้อม 
- ถ้าขึ้น error ว่าเชื่อมต่อ daemon ไม่ได้ แปลว่า Docker Desktop ยังไม่เปิดเสร็จ

### สร้างไฟล์ 3 ไฟล์ในโฟลเดอร์ backend
1. requirements.txt
2. Dockerfile
3. .dockerignore

### Build image
```bash
cd backend
docker build -t garment-backend .
```
### รัน container
```bash
docker run --rm -p 8080:8080 garment-backend 
```

### ทดสอบ 
เปิด http://localhost:8080/health ต้องเห็น {"ok":true}

เปิด http://localhost:8080/api/events ต้องเห็น [] (ว่างเปล่า เพราะ DB อยู่ใน container ใหม่ ไม่ใช่ garment.db ของเครื่องเรา)



## แพ็ค LLM Service
LLM ต่างจาก Backend ตรงที่ต้องใช้ API key ซึ่งห้ามฝังลงใน image เราจะส่งคีย์ให้ตอน รัน ผ่าน environment แทน

### สร้างไฟล์ 3 ไฟล์ในโฟลเดอร์ LLM-learning
1. requirements.txt
2. Dockerfile
3. .dockerignore

### Build
```bash
docker build -t garment-llm .
```

### รัน พร้อมส่งคีย์เข้าไป
```bash
 docker run --rm -p 8000:8000 --env-file .env garment-llm
```

### ทดสอบ 
1. เปิด http://localhost:8000/health ต้องเห็น "api_key_set": true และชื่อโมเดลที่ถูกต้อง
2. เปิด http://localhost:8000/docs → POST /analyze → Try it out ใส่
```bash
{
  "garment_type": "Distressed T-Shirt",
  "defects": [{"type": "hole", "confidence": 0.8}]
}
```

## แพ็ค AI

### สร้างไฟล์ 3 ไฟล์ในโฟลเดอร์ AI
1. requirements.txt
2. Dockerfile
3. .dockerignore

### Build
```bash
 docker build -t garment-ai .
```

### run 
```bash
docker run --rm garment-ai
```
- `กรณีต่อเข้า Mosquitto บนเครื่องตัวเอง:`
```bash
docker run --rm -e MQTT_BROKER=host.docker.internal garment-ai
```
- `กรณีต่อเข้า Public Broker (เช่น HiveMQ):`
```bash
docker run --rm -e MQTT_BROKER=broker.hivemq.com garment-ai
```


## docker-compose.yml ต่อ Mosquitto + Backend
1. สร้างไฟล์ตั้งค่า Mosquitto
2. สั่ง Build และรันทั้งระบบขึ้นมาพร้อมกัน
```bash
docker compose up -d --build
```
3. เช็ก Log การเชื่อมต่อของ Backend กับ Mosquitto
```bash
docker compose logs -f
```
4. ทดสอบยิงข้อมูลจาก Container AI เข้าวงเครือข่ายเดียวกัน
```bash
docker run --rm --network smart-vintage-garment_garment-net -e MQTT_BROKER=mosquitto garment-ai
```
5. ค้นหาชื่อ Network ที่ Docker Compose สร้างขึ้น
```bash
docker network ls 
```
6. รัน Container garment-ai ให้ยิงข้อมูลเข้า mosquitto ในวงเดียวกัน
```bash
 docker run --rm --network smart-vintage-garment_garment-net -e MQTT_BROKER=mosquitto garment-ai
```

## เพิ่ม LLM + AI เข้า compose
1. เข้าไปเพิ่ม container ที่ไฟล์ docker-compose.yml
2. สั่ง Build และสตาร์ททั้งระบบขึ้นมาพร้อมกัน
```bash
docker compose up -d --build
```
3. ตรวจสอบ Log การทำงานครบวงจร (AI -> Mosquitto -> Backend -> LLM)
```bash
docker compose logs -f
```

### การสร้าง requirements.txt 
```bash
pip freeze > requirements.txt
```