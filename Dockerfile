# MedVerify AI — deployment image
# Works on Hugging Face Spaces (Docker), Render, Fly.io and any container host.

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/user

WORKDIR /app

# System libraries required by OpenCV / EasyOCR.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libsm6 \
        libxext6 \
        libxrender1 \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /home/user \
    && chmod 777 /home/user

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# The container platform may run as a non-root user; make runtime writes work.
RUN mkdir -p uploads reports logs cache database data \
    && chmod -R 777 uploads reports logs cache database data

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health')"

CMD ["streamlit", "run", "app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true", \
     "--browser.gatherUsageStats=false"]
