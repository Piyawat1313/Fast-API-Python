import os
import json 
import logging
import paho.mqtt.client as mqtt
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Column, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker


# --- setting log ---- 
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("backend")

# --- config --- 
DB_URL = os.getenv("DB_URL", "sqlite:///garment.db")
MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "garment/defect")

# ------ Database ---------- 
engine = create_engine(DB_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class Defect(Base):
    __tablename__ = "defects"

    id = Column(Integer, primary_key=True)
    garment_id = Column(String)
    garment_style = Column(String)
    defect_type = Column(String)
    confidence = Column(Float)
    bbox_x = Column(Integer)
    bbox_y = Column(Integer)
    bbox_w = Column(Integer)
    bbox_h = Column(Integer)
    image_url = Column(String)

    # pending | analyzed | failed
    status = Column(String, default="pending")
    restoration_method = Column(String, default="")
    estimated_cost = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

# สร้างตารางถ้ายังไม่มี
Base.metadata.create_all(engine)


# ---------- MQTT Subscriber ----------
def on_connect(client, userdata, flags, reason_code, properties):
    # subscribe ใน on_connect เพื่อให้ subscribe ใหม่อัตโนมัติเมื่อ reconnect
    client.subscribe(MQTT_TOPIC, qos=1)
    log.info("MQTT connected, subscribed to %s", MQTT_TOPIC)

def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload)
        bbox = data.get("bbox", {})
        d = Defect(
            garment_id = data.get("garment_id"),
            garment_style = data.get("garment_style"),
            defect_type = data.get("defect_type"),
            confidence = data.get("confidence"),
            bbox_x = bbox.get("x"),
            bbox_y = bbox.get("y"),
            bbox_w = bbox.get("w"),
            bbox_h = bbox.get("h"),
            image_url = data.get("image_url", ""),
            status="pending",
        )
        with SessionLocal() as db: # บันทึกข้อมูลดิบก่อนเสมอ
            db.add(d)
            db.commit()
            log.info("saved defect id=%s type=%s", d.id, d.defect_type)
    except Exception as e:
        log.error("bad message: %s", e)


def start_mqtt():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="garment-backend")
    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=10)
    client.connect_async(MQTT_HOST, MQTT_PORT) # broker ยังไม่พร้อมก็ลองใหม่เอง
    client.loop_start()  #รันใน background thread
    return client



# สร้างตัวแอป ---- Fast API -------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    client = start_mqtt() #server เริ่ม
    yield
    client.loop_stop()  # ตอน server ปิด
    client.disconnect()

app = FastAPI(title="Garment Backend", lifespan=lifespan)


# ให้ React (คนละ port) เรียก API ได้
app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
)

# ถ้ามีคนเรียก GET /health ให้ทำฟังก์ชันด้านล่าง
@app.get("/health")
def health():
    return {"ok" : True} #FastAPI แปลง dict เป็น JSON ให้อัตโนมัติ


@app.get("/api/defects")
def list_defects():
    with SessionLocal() as db:
        rows = db.query(Defect).order_by(Defect.id.desc()).all()
        return [r.to_dict() for r in rows]

@app.get("/api/defects/{defect_id}")
def get_defect(defect_id: int):
    with SessionLocal() as db:
        d = db.get(Defect, defect_id)
        if d is None:
            raise HTTPException(status_code=404, detail="not found")
        return d.to_dict()
