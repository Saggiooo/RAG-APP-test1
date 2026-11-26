# Agent RAG provider — immagine pesante (torch CPU, docling, transformers, tesseract)
FROM python:3.11-slim

# Dipendenze di sistema:
#  - tesseract + lingue ita/eng per l'OCR
#  - libgl1/libglib2.0 richieste da opencv (dipendenza di docling)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-ita tesseract-ocr-eng \
    libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Torch + torchvision CPU-only PRIMA dei requirements: evita le build CUDA (~5GB risparmiati)
# e garantisce che le due librerie siano compilate l'una per l'altra (torchvision::nms)
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

# Cache modelli HuggingFace su volume (evita il re-download a ogni rebuild)
ENV HF_HOME=/models
VOLUME ["/models"]

# Registry progetti persistente
ENV DATA_DIR=/data
VOLUME ["/data"]

EXPOSE 8906

# start-period alto: al primo avvio scarica embedder + reranker
HEALTHCHECK --interval=30s --timeout=10s --start-period=300s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8906/status', timeout=5)" || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8906"]
