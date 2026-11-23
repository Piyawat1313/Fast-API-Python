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

- [ ] เรียก LLM Service
    - [ ] ข้อมูลมีคำแนะนำการซ่อมเพิ่มขึ้นมา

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


### การสร้าง requirements.txt 
```bash
pip freeze > requirements.txt
```