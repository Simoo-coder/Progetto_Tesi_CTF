
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py read_worker.py ./

# Cartella degli allegati
COPY uploads /uploads

RUN useradd -m -u 1000 backenduser \
    && chown -R backenduser:backenduser /uploads

USER backenduser

EXPOSE 9100
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "9100"]
