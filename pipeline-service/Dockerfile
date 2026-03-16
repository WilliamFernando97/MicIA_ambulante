FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias del sistema (incluyendo FFmpeg para video)
RUN apt-get update && apt-get install -y \
    gcc \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# Copiar archivos de dependencias
COPY requirements.txt .

# Instalar dependencias Python
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código de la aplicación
COPY . .

# Crear directorios temporales
RUN mkdir -p /tmp/audio /tmp/video

# Comando por defecto (puede ser sobreescrito)
CMD ["python", "-m", "workers.pipeline_worker"]
