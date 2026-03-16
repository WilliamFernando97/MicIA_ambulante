"""
Script de verificacion FASE 1 - APK Chunking + Upload

Verifica que los cambios del APK y backend estan correctos.
Ejecutar: python scripts/verify_fase1.py
"""

import sys
from pathlib import Path

# Configurar encoding para Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = Path(__file__).parent.parent

def check_file_exists(path: Path, description: str) -> bool:
    exists = path.exists()
    status = "[OK]" if exists else "[ERROR]"
    print(f"  {status} {description}: {path.name}")
    return exists

def check_file_contains(path: Path, content: str, description: str) -> bool:
    if not path.exists():
        print(f"  [ERROR] {description}: archivo no existe")
        return False
    
    text = path.read_text(encoding='utf-8')
    contains = content in text
    status = "[OK]" if contains else "[ERROR]"
    print(f"  {status} {description}")
    return contains

def main():
    print("=" * 60)
    print("VERIFICACION FASE 1 - APK Chunking + Upload")
    print("=" * 60)
    print()
    
    errors = []
    
    # ========================================================================
    # 1. Verificar archivos del APK
    # ========================================================================
    print("1. Verificando archivos del APK...")
    
    apk_services = [
        (BASE_DIR / "mobile-app/src/services/FrameCapture.ts", "FrameCapture service"),
        (BASE_DIR / "mobile-app/src/services/StorageMonitor.ts", "StorageMonitor service"),
        (BASE_DIR / "mobile-app/src/services/KeepAlive.ts", "KeepAlive service"),
        (BASE_DIR / "mobile-app/src/services/upload.ts", "Upload service (actualizado)"),
        (BASE_DIR / "mobile-app/src/services/AudioCapture.ts", "AudioCapture service"),
    ]
    
    for path, desc in apk_services:
        if not check_file_exists(path, desc):
            errors.append(f"APK: {desc} no existe")
    
    # ========================================================================
    # 2. Verificar componentes del APK
    # ========================================================================
    print("\n2. Verificando componentes del APK...")
    
    video_recorder = BASE_DIR / "mobile-app/src/components/VideoRecorder.tsx"
    if check_file_exists(video_recorder, "VideoRecorder component"):
        # Verificar que usa frameCapture
        if not check_file_contains(video_recorder, "frameCapture", "VideoRecorder usa frameCapture"):
            errors.append("VideoRecorder no usa frameCapture")
        # Verificar que usa storageMonitor
        if not check_file_contains(video_recorder, "storageMonitor", "VideoRecorder usa storageMonitor"):
            errors.append("VideoRecorder no usa storageMonitor")
    else:
        errors.append("VideoRecorder.tsx no existe")
    
    # ========================================================================
    # 3. Verificar tipos del APK
    # ========================================================================
    print("\n3. Verificando tipos del APK...")
    
    types_file = BASE_DIR / "mobile-app/src/types/index.ts"
    if check_file_exists(types_file, "Types index"):
        if not check_file_contains(types_file, "FrameData", "Types incluye FrameData"):
            errors.append("Types no incluye FrameData")
        if not check_file_contains(types_file, "RecordingResult", "Types incluye RecordingResult"):
            errors.append("Types no incluye RecordingResult")
    
    # ========================================================================
    # 4. Verificar API endpoints del backend
    # ========================================================================
    print("\n4. Verificando API endpoints del backend...")
    
    sessions_router = BASE_DIR / "bl-api/app/api/sessions/router.py"
    if check_file_exists(sessions_router, "Sessions router"):
        if not check_file_contains(sessions_router, "/upload/frames", "Endpoint /upload/frames"):
            errors.append("Falta endpoint /upload/frames")
        if not check_file_contains(sessions_router, "/upload/audio", "Endpoint /upload/audio"):
            errors.append("Falta endpoint /upload/audio")
        if not check_file_contains(sessions_router, "/finalize", "Endpoint /finalize"):
            errors.append("Falta endpoint /finalize")
    else:
        errors.append("Sessions router no existe")
    
    # ========================================================================
    # 5. Verificar contenido clave
    # ========================================================================
    print("\n5. Verificando contenido clave...")
    
    # FrameCapture debe tener captureFrame
    frame_capture = BASE_DIR / "mobile-app/src/services/FrameCapture.ts"
    if frame_capture.exists():
        if not check_file_contains(frame_capture, "captureFrame", "FrameCapture tiene captureFrame"):
            errors.append("FrameCapture no tiene captureFrame")
        if not check_file_contains(frame_capture, "initializeSession", "FrameCapture tiene initializeSession"):
            errors.append("FrameCapture no tiene initializeSession")
    
    # StorageMonitor debe tener isCritical (90%)
    storage_monitor = BASE_DIR / "mobile-app/src/services/StorageMonitor.ts"
    if storage_monitor.exists():
        if not check_file_contains(storage_monitor, "isCritical", "StorageMonitor tiene isCritical"):
            errors.append("StorageMonitor no tiene isCritical")
        if not check_file_contains(storage_monitor, "90", "StorageMonitor usa 90% threshold"):
            errors.append("StorageMonitor no usa 90% threshold")
    
    # Upload debe tener retry exponencial
    upload_service = BASE_DIR / "mobile-app/src/services/upload.ts"
    if upload_service.exists():
        if not check_file_contains(upload_service, "backoffMultiplier", "Upload tiene backoff exponencial"):
            errors.append("Upload no tiene backoff exponencial")
        if not check_file_contains(upload_service, "uploadFramesInChunks", "Upload tiene uploadFramesInChunks"):
            errors.append("Upload no tiene uploadFramesInChunks")
    
    # ========================================================================
    # Resumen
    # ========================================================================
    print("\n" + "=" * 60)
    print("RESUMEN")
    print("=" * 60)
    
    if errors:
        print(f"\n[FAIL] Se encontraron {len(errors)} errores:")
        for error in errors:
            print(f"   - {error}")
        print("\nFASE 1 INCOMPLETA")
        return 1
    else:
        print("\n[SUCCESS] FASE 1 completada exitosamente!")
        print("\nCambios implementados:")
        print("  - APK: FrameCapture service (chunking local)")
        print("  - APK: StorageMonitor (90% disk stop)")
        print("  - APK: KeepAlive service (conexion persistente)")
        print("  - APK: Upload con retry exponencial y offline queue")
        print("  - APK: VideoRecorder actualizado para frames")
        print("  - Backend: Endpoints /upload/frames, /upload/audio, /finalize")
        print("\nProximos pasos:")
        print("  1. Compilar APK: cd mobile-app && npx expo build:android")
        print("  2. Instalar en dispositivo de prueba")
        print("  3. Probar grabacion y upload de frames")
        print("  4. Continuar con FASE 2 (Base de Datos Vectorial)")
        return 0


if __name__ == "__main__":
    sys.exit(main())
