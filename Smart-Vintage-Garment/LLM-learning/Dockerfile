FROM  python:3.12-slim

WORKDIR /app

COPY requirements.txt . 

RUN  pip install --no-cache-dir -r requirements.txt

COPY lesson4.py . 

CMD ["uvicorn", "lesson4:app", "--host", "0.0.0.0", "--port", "8000"]
