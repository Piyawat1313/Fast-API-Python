FROM python:3.12-slim


WORKDIR /app 

COPY requirements.txt . 

RUN pip install --no-cache-dir -r requirements.txt 

COPY lesson4.py best.onnx test.jpg ./

CMD ["python", "lesson4.py"]