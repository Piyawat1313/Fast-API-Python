import os
import json 
import logging
import threading
import base64
import requests
import paho.mqtt.client as mqtt


from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import JSON, Column, DateTime, Text, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker


# --- setting log ---- 
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("backend")

# --- config --- 
DB_URL = os.getenv("DB_URL", "sqlite:///garment.db")
MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "garment/defect")
LLM_URL = os.getenv("LLM_URL", "http://host.docker.internal:8000")

# ------ Database ---------- 
engine = create_engine(DB_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class Events(Base):
    """1 แถว = 1 ภาพเสื้อผ้าที่ AI ตรวจ (มีตำหนิได้หลายจุด)"""

    __tablename__ = "events"

    id = Column(Integer, primary_key=True)
    event_id = Column(String, unique=True, index=True)
    garment_type = Column(String)
    captured_at = Column(String)
    image = Column(Text)
    defects = Column(JSON)
    status = Column(String, default="pending")  # pending | analyzed | failed | no_defect
    restoration_method = Column(Text, default="")
    estimated_cost = Column(Integer)
    reason = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns if c.name != "image"}
        d["image_url"] = f"/api/events/{self.id}/image" if self.image else None
        return d

# สร้างตารางถ้ายังไม่มี
Base.metadata.create_all(engine)


# ---------- เรียก LLM Service (HTTP POST) ----------
def ask_llm(ev: Events) -> dict:
    payload = {
        "garment_type": ev.garment_type,
        "defects": [
            {"type": str(d["class"]).lower(), "confidence": d["confidence"]}
            for d in ev.defects
        ],
    }
    resp = requests.post(f"{LLM_URL}/analyze", json=payload, timeout=130)
    resp.raise_for_status()
    return resp.json()


def analyze_event(pk: int):
    """เรียก LLM แล้วอัปเดตผลลง DB"""
    with SessionLocal() as db:
        ev = db.get(Events, pk)
        if ev is None:
            return
        try:
            res = ask_llm(ev)
            ev.restoration_method = res.get("restoration_method", "")
            ev.estimated_cost = res.get("estimated_cost")
            ev.reason = res.get("reason", "")
            ev.status = "analyzed"
        except Exception as e:
            log.error("LLM error: %s", e)
            ev.status = "failed"
        db.commit()
        log.info("event %s (%s) -> %s", ev.id, ev.event_id, ev.status)

def run_async(pk: int):
    threading.Thread(target=analyze_event, args=(pk,), daemon=True).start() 





# ---------- MQTT Subscriber ----------
def on_connect(client, userdata, flags, reason_code, properties):
    # subscribe ใน on_connect เพื่อให้ subscribe ใหม่อัตโนมัติเมื่อ reconnect
    client.subscribe(MQTT_TOPIC, qos=1)
    log.info("MQTT connected, subscribed to %s", MQTT_TOPIC)

def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload)
        defects = data.get("defects", [])
        with SessionLocal() as db:

            if db.query(Events).filter_by(event_id=data["event_id"]).first():
                log.info("duplicate %s skipped", data["event_id"])
                return

            ev = Events(
                event_id = data["event_id"],
                garment_type = data.get("garment_type"),
                captured_at = data.get("timestamp"),
                image = data.get("image", ""),
                defects = defects,
                status = "pending" if defects else "no_defect",
            )
            db.add(ev)
            db.commit()
            pk = ev.id
            log.info("saved %s: %s defects", ev.event_id, len(defects))
    except Exception as e:
        log.error("bad message: %s", e)
        return

    # ไม่มีตำหนิ ไม่ต้องเรียก LLM
    if defects:
        run_async(pk)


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


@app.get("/api/defects/{defect_id}")
def get_defect(defect_id: int):
    with SessionLocal() as db:
        d = db.get(Events, defect_id)
        if d is None:
            raise HTTPException(status_code=404, detail="not found")
        return d.to_dict()

@app.get("/api/events")
def list_events():
    with SessionLocal() as db:
        return [e.to_dict() for e in db.query(Events).order_by(Events.id.desc()).all()]


@app.get("/api/events/{pk}")
def get_event(pk: int):
    with SessionLocal() as db:
        ev = db.get(Events, pk)
        if ev is None:
            raise HTTPException(status_code=404, detail="not found")
        return ev.to_dict()


@app.get("/api/events/{pk}/image")
def get_image(pk: int):
    with SessionLocal() as db:
        ev = db.get(Events, pk)
        if ev is None or not ev.image:
            raise HTTPException(status_code=404, detail="no image")
        return Response(content=base64.b64decode(ev.image), media_type="image/jpeg")


@app.post("/api/events/{pk}/analyze", status_code=202)
def retry_analyze(pk: int):
    with SessionLocal() as db:
        if db.get(Events, pk) is None:
            raise HTTPException(status_code=404, detail="not found")
    run_async(pk)
    return {"message": "analysis started"}