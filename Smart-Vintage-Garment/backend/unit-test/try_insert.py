from main import SessionLocal, Events

with SessionLocal() as db:
    d = Events(
        garment_id="M65-001",
        garment_style="M-65",
        defect_type="Tear", 
        confidence=0.91,
        bbox_x=120, bbox_y=80, bbox_w=60, bbox_h=40,
        image_url="",
    )
    db.add(d)   #แค่เตรียม
    db.commit() #บันทึกจริง
    print("save id = ", d.id)