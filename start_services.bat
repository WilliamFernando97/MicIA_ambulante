@echo off
REM ============================================================================
REM Script de inicio de servicios MicIA Multimodal (Windows)
REM ============================================================================

echo.
echo ========================================
echo   MicIA Multimodal - Inicio de Servicios
echo ========================================
echo.

REM Verificar Docker
docker --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Docker no esta instalado o no esta en el PATH
    echo Por favor instala Docker Desktop desde: https://www.docker.com/products/docker-desktop
    pause
    exit /b 1
)

echo [1/5] Verificando Docker...
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Docker no esta corriendo
    echo Por favor inicia Docker Desktop
    pause
    exit /b 1
)
echo      OK - Docker esta corriendo

echo.
echo [2/5] Deteniendo servicios anteriores (si existen)...
docker-compose down 2>nul

echo.
echo [3/5] Construyendo imagenes...
docker-compose build

echo.
echo [4/5] Iniciando servicios...
docker-compose up -d

echo.
echo [5/5] Esperando que los servicios esten listos...
timeout /t 10 /nobreak >nul

echo.
echo ========================================
echo   Servicios Iniciados
echo ========================================
echo.
echo MongoDB:        http://localhost:27017
echo Redis:          http://localhost:6379
echo MinIO Console:  http://localhost:9001  (minioadmin/minioadmin123)
echo BL-API:         http://localhost:8000
echo LLaVA (GPU):    http://localhost:8001  (si esta habilitado)
echo.
echo Para ver logs:  docker-compose logs -f
echo Para detener:   docker-compose down
echo.

REM Inicializar MongoDB
echo Inicializando MongoDB...
timeout /t 5 /nobreak >nul
docker-compose exec -T mongodb mongosh -u development -p development --authenticationDatabase admin development < bl-api/scripts/init_mongodb_fusion.py 2>nul

echo.
echo ========================================
echo   LISTO! El sistema esta corriendo
echo ========================================
echo.
echo Puedes hacer peticiones a: http://localhost:8000/api/sessions/upload
echo.

pause

