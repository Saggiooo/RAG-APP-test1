# Backend orchestratore (FastAPI) — immagine leggera
FROM python:3.11-slim

WORKDIR /app

# Dipendenze prima del codice: sfrutta la cache dei layer Docker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

# Dati persistenti (projects.json, chats, index_state) su volume
ENV DATA_DIR=/data
VOLUME ["/data"]

EXPOSE 8765

HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/health', timeout=3)" || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8765"]
