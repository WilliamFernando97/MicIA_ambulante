#!/bin/bash
# ============================================================================
# Script de inicio de servicios MicIA Multimodal (Linux/Mac)
# ============================================================================

set -e

echo ""
echo "========================================"
echo "  MicIA Multimodal - Inicio de Servicios"
echo "========================================"
echo ""

# Verificar Docker
if ! command -v docker &> /dev/null; then
    echo "ERROR: Docker no está instalado"
    echo "Por favor instala Docker desde: https://www.docker.com/get-docker"
    exit 1
fi

echo "[1/5] Verificando Docker..."
if ! docker info &> /dev/null; then
    echo "ERROR: Docker no está corriendo"
    echo "Por favor inicia el servicio de Docker"
    exit 1
fi
echo "     ✓ OK - Docker está corriendo"

echo ""
echo "[2/5] Deteniendo servicios anteriores (si existen)..."
docker-compose down 2>/dev/null || true

echo ""
echo "[3/5] Construyendo imágenes..."
docker-compose build

echo ""
echo "[4/5] Iniciando servicios..."
docker-compose up -d

echo ""
echo "[5/5] Esperando que los servicios estén listos..."
sleep 10

echo ""
echo "========================================"
echo "  Servicios Iniciados"
echo "========================================"
echo ""
echo "MongoDB:        http://localhost:27017"
echo "Redis:          http://localhost:6379"
echo "MinIO Console:  http://localhost:9001  (minioadmin/minioadmin123)"
echo "BL-API:         http://localhost:8000"
echo "LLaVA (GPU):    http://localhost:8001  (si está habilitado)"
echo ""
echo "Para ver logs:  docker-compose logs -f"
echo "Para detener:   docker-compose down"
echo ""

# Inicializar MongoDB
echo "Inicializando MongoDB..."
sleep 5
docker-compose exec -T mongodb python /docker-entrypoint-initdb.d/init.py --sample-data 2>/dev/null || true

echo ""
echo "========================================"
echo "  ✓ LISTO! El sistema está corriendo"
echo "========================================"
echo ""
echo "Puedes hacer peticiones a: http://localhost:8000/api/sessions/upload"
echo ""

