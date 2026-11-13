# บทเรียน AI
1. [X] หา dataset และเทรนโมเดลใน Colab
    - หาในลิ้งนี้: `https://app.roboflow.com/piyawats-workspace-klezb/clothes-xdk0o-c3uwn/1/export`
2. [X] โหลดโมเดล ONNX แล้วลองกับรูป 1 รูป
3. [X] แปลงผลลัพธ์เป็นกรอบ แล้ววาดลงบนรูป
4. [X] แพ็คเป็น JSON แล้วส่งขึ้น MQTT
    - สิ่งที่ต้องส่งขึ้นไป
    ```json
        {
    "event_id": "EVT-1A2B3C4D",
    "garment_type": "Distressed T-Shirt",
    "timestamp": "2026-11-14T10:20:00Z",
    "image": "/9j/4AAQSkZJRgABAQ...(ยาวมาก)",
    "defects": [
        {"class": "Hole", "confidence": 0.47, "bbox": [220, 455, 237, 477]}
    ]
    }
    ```
    - การส่งรูปภาพเราจะแปลงรูปภาพเป็น base 64
    - base64 คือการแปลงข้อมูลไบนารี่เป็นข้อความ
    - ติดตั้ง paho-mqtt  
    ```bash
        pip install -U paho-mqtt
    ```


## ขั้นตอนการเอาโปรเจคไปทำต่อในเครื่องอื่น
1. ให้ทำการรัน requirements.txt ก่อน
```bash
pip install -r requirements.txt
```


## ไฟล์ไฟนใช้จริง
- lesson4.py

## ไฟล์ไหน Test
- lesson1.py
- lesson3.py
