# 🎯 MicIA Multimodal - Pipeline de Fusión Audio-Video

Sistema de análisis inteligente de interacciones en punto de venta combinando audio y video para farmacias.

---

## 📋 Descripción

MicIA Multimodal extiende el pipeline de análisis de audio (MicIA) agregando procesamiento de video para detectar:

- **Productos mencionados verbalmente** (audio)
- **Productos tomados sin mencionar** (video - compras impulsivas)
- **Acciones del cliente y asesor** (video)
- **Oportunidades de cross-selling perdidas** (fusión audio-video)
- **Clasificación de tipo de venta** (consultiva, directa, impulsiva, etc.)

---

## 🏗️ Arquitectura

```
┌─────────────┐
│   APK       │  →  Graba audio + video sincronizado
│ (Android)   │      (modo counter station o bodycam)
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   BL-API    │  →  Recibe uploads, gestiona sesiones
│  (FastAPI)  │      API REST para frontend/APK
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   Redis     │  →  Cola de trabajos para procesamiento
│   (Queue)   │      asíncrono
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────────────┐
│        PIPELINE-SERVICE (LangGraph)         │
│                                             │
│  ┌────────────┐  ┌────────────┐            │
│  │   Audio    │  │   Video    │            │
│  │ Pipeline   │  │ Pipeline   │            │
│  │            │  │            │            │
│  │ • WhisperX │  │ • FFmpeg   │            │
│  │ • Anonimiz │  │ • LLaVA    │            │
│  │ • LLM      │  │ • LLM      │            │
│  └─────┬──────┘  └─────┬──────┘            │
│        │                │                   │
│        └────────┬───────┘                   │
│                 ▼                           │
│       ┌─────────────────┐                   │
│       │  Fusion Pipeline│                   │
│       │                 │                   │
│       │ • Product Fusion│                   │
│       │ • Classifier    │                   │
│       │ • Opportunities │                   │
│       └────────┬────────┘                   │
└────────────────┼────────────────────────────┘
                 │
                 ▼
        ┌────────────────┐
        │    MongoDB     │  →  Almacena resultados,
        │   (Database)   │      sesiones, métricas
        └────────────────┘
```

---

## 🚀 Inicio Rápido - Despliegue Local

### Requisitos

- **Docker Desktop** instalado y corriendo ([descargar](https://www.docker.com/products/docker-desktop))
- **8 GB RAM** mínimo (16 GB recomendado)
- **20 GB espacio en disco**
- **GPU Nvidia** (opcional, para análisis de video con LLaVA)

### Paso 1: Clonar/Copiar el proyecto

```bash
cd micia_multimodal
```

### Paso 2: Iniciar servicios

#### En Windows:

```bash
start_services.bat
```

#### En Linux/Mac:

```bash
chmod +x start_services.sh
./start_services.sh
```

### Paso 3: Verificar que todo esté corriendo

```bash
# Ver estado de servicios
docker-compose ps

# Ver logs en tiempo real
docker-compose logs -f

# Verificar salud de servicios
curl http://localhost:8000/health        # BL-API
curl http://localhost:9000/minio/health  # MinIO
```

### Servicios disponibles:

| Servicio | URL | Credenciales |
|----------|-----|--------------|
| BL-API | http://localhost:8000 | - |
| MongoDB | http://localhost:27017 | development/development |
| MinIO Console | http://localhost:9001 | minioadmin/minioadmin123 |
| Redis | http://localhost:6379 | - |
| LLaVA (GPU) | http://localhost:8001 | - |

---

## 📱 Instalación de la APK

Sigue la guía completa en: **[docs/APK_INSTALLATION_GUIDE.md](docs/APK_INSTALLATION_GUIDE.md)**

### Resumen rápido:

```bash
# 1. Ir a la carpeta de la app
cd mobile-app

# 2. Instalar dependencias
npm install

# 3. Compilar APK con EAS (recomendado)
eas build --platform android --profile preview

# 4. Descargar el APK del link que te da EAS

# 5. Instalar en el teléfono
adb install micia-multimodal.apk
```

---

## 🧪 Probar el Sistema E2E

### 1. Configurar la APK

1. Instala la APK en tu teléfono
2. Abre la app
3. Ve a **Ajustes**
4. Ingresa la URL del servidor: `http://TU_IP_LOCAL:8000`
   - Ejemplo: `http://192.168.1.100:8000`
5. Selecciona modo **Counter Station**
6. Ingresa un `location_id`: `farmacia_test_caja1`

### 2. Grabar una sesión de prueba

1. En la APK, presiona **Iniciar Grabación**
2. Simula una interacción:
   - Habla como asesor: "Buenos días, ¿en qué puedo ayudarle?"
   - Habla como cliente: "Necesito paracetamol"
   - Toma un objeto (simula producto)
3. Presiona **Detener Grabación**
4. La app subirá automáticamente el video y audio al servidor

### 3. Ver el progreso

```bash
# Ver logs del worker
docker-compose logs -f pipeline-service

# O consultar la API
curl http://localhost:8000/api/sessions/SESSIONS_ID/status
```

### 4. Ver resultados

```bash
# Obtener resultados de la sesión
curl http://localhost:8000/api/sessions/SESSION_ID/results

# O acceder a MongoDB directamente
docker-compose exec mongodb mongosh -u development -p development --authenticationDatabase admin development

# En mongosh:
> db.sessions.find().pretty()
> db.analyses.find().pretty()
```

---

## 📊 Acceder al Dashboard

### Obtener datos de gráficos:

```bash
# KPIs de fusión
curl http://localhost:8000/api/charts/kpis

# Dashboard completo
curl http://localhost:8000/api/charts/dashboard

# Distribución de tipo de compra
curl http://localhost:8000/api/charts/data/purchase_type_distribution

# Top productos impulso
curl http://localhost:8000/api/charts/impulse-products
```

---

## 🔧 Configuración Avanzada

### Habilitar LLaVA (requiere GPU Nvidia)

1. Edita `docker-compose.yml`
2. Descomenta la sección del servicio `llava`
3. Asegúrate de tener **nvidia-docker** instalado
4. En `pipeline-service`, cambia:

```yaml
environment:
  LLAVA_ENABLED: "true"
  LLAVA_BASE_URL: "http://llava:8000/v1"
```

5. Reinicia servicios:

```bash
docker-compose down
docker-compose up -d
```

### Habilitar servicios de seguridad (EAAS, Anonimización)

Si tienes acceso a estos servicios:

```yaml
# En docker-compose.yml, en pipeline-service:
environment:
  ANON_ENABLED: "true"
  ANON_SERVICE_URL: "http://anon-service:8080"
  
  EAAS_ENABLED: "true"
  EAAS_URL: "http://eaas-api-service/eaas/"
  EAAS_USERNAME: "tu_usuario"
  EAAS_PASSWORD: "tu_password"
  EAAS_CLIENT_UUID: "tu_client_uuid"
```

### Agregar más workers

Para procesar múltiples sesiones en paralelo, descomenta en `docker-compose.yml`:

```yaml
worker-2:
  # ... (ya está definido, solo descoménta)
```

---

## 📁 Estructura del Proyecto

```
micia_multimodal/
├── mobile-app/                  # APK de grabación (React Native + Expo)
│   ├── src/
│   │   ├── screens/            # Pantallas de la app
│   │   ├── components/         # Componentes reutilizables
│   │   └── services/           # Servicios (upload, storage)
│   └── app.json                # Configuración Expo
│
├── bl-api/                      # API principal (FastAPI)
│   ├── app/
│   │   ├── api/                # Endpoints
│   │   │   ├── sessions/       # API de sesiones
│   │   │   ├── charts/         # API de gráficos
│   │   │   └── decrypt/        # API de desencriptación
│   │   └── services/           # Servicios auxiliares
│   ├── scripts/                # Scripts de inicialización
│   └── Dockerfile
│
├── pipeline-service/            # Procesamiento (LangGraph)
│   ├── graph/
│   │   ├── nodes/              # Nodos del grafo
│   │   │   ├── anonymize_node.py
│   │   │   ├── encrypt_node.py
│   │   │   ├── video_nodes.py
│   │   │   └── fusion_nodes.py
│   │   └── farmamia_fusion_graph.py
│   ├── workers/                # Workers de procesamiento
│   ├── config/                 # Configuración
│   │   ├── prompts/            # Prompts certificados
│   │   └── business_rules.py  # Reglas de negocio
│   ├── tests/                  # Tests unitarios e integración
│   └── Dockerfile
│
├── docs/                        # Documentación
│   ├── APK_INSTALLATION_GUIDE.md
│   └── (otros documentos)
│
├── docker-compose.yml           # Orquestación de servicios
├── start_services.bat           # Script de inicio (Windows)
├── start_services.sh            # Script de inicio (Linux/Mac)
└── README.md                    # Este archivo
```

---

## 🧪 Ejecutar Tests

```bash
# Tests del pipeline
cd pipeline-service
pip install -r requirements-test.txt
pytest

# Solo tests unitarios
pytest -m unit

# Solo tests E2E
pytest -m e2e

# Con coverage
pytest --cov=graph --cov=app --cov-report=html

# Tests de la API
cd bl-api
pip install pytest pytest-asyncio httpx
pytest
```

---

## 🐛 Troubleshooting

### Los servicios no inician

```bash
# Verificar Docker
docker info

# Ver logs de error
docker-compose logs

# Reiniciar todo
docker-compose down
docker system prune -f
docker-compose up -d
```

### MongoDB no se conecta

```bash
# Verificar que esté corriendo
docker-compose ps mongodb

# Reiniciar solo MongoDB
docker-compose restart mongodb

# Acceder manualmente
docker-compose exec mongodb mongosh -u development -p development
```

### La APK no se conecta al servidor

1. Verifica que estés en la **misma red WiFi**
2. Obtén tu IP local:
   - Windows: `ipconfig`
   - Linux/Mac: `ifconfig` o `ip addr`
3. En la APK, usa: `http://TU_IP:8000` (no `localhost`)
4. Verifica el firewall no bloquee el puerto 8000

### El procesamiento falla

```bash
# Ver logs del worker
docker-compose logs -f pipeline-service

# Verificar que todos los servicios estén listos
docker-compose ps

# Verificar conectividad entre servicios
docker-compose exec pipeline-service ping mongodb
docker-compose exec pipeline-service ping redis
```

---

## 📚 Documentación Adicional

- **[APK Installation Guide](docs/APK_INSTALLATION_GUIDE.md)** - Guía completa de instalación APK
- **[API Sessions](docs/API_SESSIONS.md)** - Documentación de endpoints
- **[User Guide](docs/USER_GUIDE_COUNTER.md)** - Manual de usuario de la APK
- **[Plan de Desarrollo](PLAN_DESARROLLO_INTEGRACION_MICIA_VLLM.md)** - Plan técnico completo

---

## 🆘 Soporte

Si encuentras problemas:

1. Revisa los logs: `docker-compose logs -f`
2. Verifica el estado: `docker-compose ps`
3. Consulta `docs/TROUBLESHOOTING_FUSION.md`
4. Revisa los tests: `pytest -v`

---

## 📄 Licencia

© 2026 Telconet S.A. - Todos los derechos reservados

