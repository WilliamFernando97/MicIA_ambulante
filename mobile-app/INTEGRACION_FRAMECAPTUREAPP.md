# Integración de Mejoras de FrameCaptureApp

## Resumen

Este documento describe las mejoras implementadas en `micia_multimodal/mobile-app` adaptadas del proyecto `FrameCaptureApp_codigo`.

**Fecha de integración:** Enero 2026  
**Versión:** 2.0.0

---

## Fases de Implementación

### FASE A: Servicios de Soporte (Backend)

| Servicio | Archivo | Descripción |
|----------|---------|-------------|
| QueueService | `src/services/QueueService.ts` | Sistema de cola robusto con máx. 3 reintentos y backoff exponencial |
| ImageCompressor | `src/services/ImageCompressor.ts` | Compresión inteligente adaptativa (objetivo: 200-500KB) |
| HistoryService | `src/services/HistoryService.ts` | Historial de capturas con filtros y estadísticas |
| DeviceService | `src/services/DeviceService.ts` | Gestión de dispositivo con UUID persistente |

### FASE B: Pantallas UI

| Componente | Archivo | Descripción |
|------------|---------|-------------|
| StatusBadge | `src/components/StatusBadge.tsx` | Badges de estado con colores (9 estados soportados) |
| CaptureStats | `src/components/CaptureStats.tsx` | Dashboard de estadísticas de capturas |
| HistoryScreen | `src/screens/HistoryScreen.tsx` | Historial local con filtros y acciones |
| SettingsScreen | `src/screens/SettingsScreen.tsx` | Configuración de dispositivo e intervalo |

### FASE C: Integración

| Integración | Archivos Modificados | Descripción |
|-------------|---------------------|-------------|
| Compresión en FrameCapture | `FrameCapture.ts` | Compresión automática de frames capturados |
| Historial en Upload | `upload.ts` | Tracking de estados de upload |
| Modo silencioso | `AudioCapture.ts` | Evitar sonidos de interfaz durante captura |
| DeviceService en Config | `recording-modes.ts` | Intervalo configurable desde settings |

### FASE D: Tipos y Exportaciones

| Archivo | Descripción |
|---------|-------------|
| `src/types/index.ts` | Todos los tipos actualizados |
| `src/services/index.ts` | Exportaciones centralizadas de servicios |
| `src/components/index.ts` | Exportaciones centralizadas de componentes |
| `src/config/index.ts` | Exportaciones de configuración y constantes |

---

## Características Implementadas

### 1. Sistema de Cola Robusto (QueueService)

```typescript
// Agregar frame a cola
await queueService.addFrame(localUri, sessionId, timestamp);

// Procesar cola con función de upload
const result = await queueService.processQueue(uploadFn);

// Obtener estadísticas
const stats = queueService.getStats();
// { total, pending, uploading, uploaded, failed, totalSizeBytes }
```

**Características:**
- Máximo 3 reintentos por item
- Backoff exponencial (2s → 4s → 8s...)
- Persistencia en AsyncStorage
- Listener de red para reintentar automáticamente
- Limpieza automática de archivos locales

### 2. Compresión Inteligente (ImageCompressor)

```typescript
// Comprimir imagen
const result = await compressImage(uri, { targetSizeKB: 500 });

// Resultado
// { uri, originalSizeKB, compressedSizeKB, reductionPercent, quality, width, attempts }
```

**Niveles de compresión:**
| Tamaño Original | Calidad | Ancho | Nombre |
|-----------------|---------|-------|--------|
| < 200 KB | 85% | 1920px | minimal |
| 200-500 KB | 80% | 1920px | light |
| 500KB-1MB | 65% | 1280px | medium |
| 1MB-2MB | 55% | 1280px | high |
| > 2MB | 45% | 960px | aggressive |

### 3. Historial de Capturas (HistoryService)

```typescript
// Agregar frame
await historyService.addFrame(frameId, sessionId, 'capturing');

// Filtrar por fecha
const today = await historyService.getToday();

// Obtener estadísticas
const stats = await historyService.getTodayStats();
```

**Filtros disponibles:**
- Por fecha (`fecha`, `fechaStart`, `fechaEnd`)
- Por tipo (`frame`, `audio`, `session`)
- Por estado (`capturing`, `uploading`, `uploaded`, `pending`, `failed`)
- Por sesión (`sessionId`)
- Con límite (`limit`)

### 4. Gestión de Dispositivo (DeviceService)

```typescript
// Registrar dispositivo
await deviceService.registerDevice('Farmacia-Caja1');

// Configurar intervalo
await deviceService.setCaptureIntervalSeconds(30);

// Obtener metadata para upload
const metadata = await deviceService.getDeviceMetadata();
```

**Configuraciones:**
- `captureIntervalMs`: Intervalo de captura (4s - 5min)
- `compressionEnabled`: Habilitar compresión
- `audioEnabled`: Habilitar audio
- `autoUpload`: Subida automática
- `locationEnabled`: Captura de ubicación

### 5. Modo Silencioso (AudioCapture)

```typescript
// Inicializar con modo silencioso
await audioCapture.initialize({ silentMode: true });

// Activar/desactivar dinámicamente
await audioCapture.setSilentMode(true);

// Verificar estado
const isSilent = audioCapture.isSilentModeEnabled();
```

### 6. StatusBadge (UI)

```tsx
// Badge completo
<StatusBadge status="uploaded" size="medium" />

// Solo punto de color
<StatusDot status="pending" />

// Solo icono
<StatusIcon status="failed" />

// Obtener color
const color = getStatusColor('uploading'); // '#3b82f6'
```

**Estados soportados:**
| Estado | Color | Icono |
|--------|-------|-------|
| capturing | Gris | 📸 |
| compressing | Azul claro | 🗜️ |
| uploading | Azul | ⬆️ |
| uploaded | Verde | ✅ |
| pending | Naranja | ⏳ |
| failed | Rojo | ❌ |
| cancelled | Gris oscuro | 🚫 |
| processing | Púrpura | ⚙️ |
| completed | Verde | ✅ |

### 7. CaptureStats (Dashboard)

```tsx
// Dashboard completo
<CaptureStats todayOnly={true} expanded={true} />

// Versión compacta para headers
<CaptureStatsCompact onPress={() => navigate('History')} />
```

---

## Estructura de Archivos

```
src/
├── components/
│   ├── CaptureStats.tsx      # [NUEVO] Dashboard de estadísticas
│   ├── CounterRecordingUI.tsx
│   ├── index.ts              # [NUEVO] Exportaciones
│   ├── StatusBadge.tsx       # [NUEVO] Badges de estado
│   ├── UploadProgress.tsx
│   └── VideoRecorder.tsx
│
├── config/
│   ├── index.ts              # [NUEVO] Exportaciones + constantes
│   └── recording-modes.ts    # [MODIFICADO] + funciones DeviceService
│
├── screens/
│   ├── CounterSetupScreen.tsx
│   ├── HistoryScreen.tsx     # [MODIFICADO] + HistoryService
│   ├── LoginScreen.tsx
│   ├── RecordScreen.tsx
│   └── SettingsScreen.tsx    # [MODIFICADO] + DeviceService
│
├── services/
│   ├── api.ts
│   ├── AudioCapture.ts       # [MODIFICADO] + modo silencioso
│   ├── auth.ts
│   ├── DeviceService.ts      # [NUEVO]
│   ├── FrameCapture.ts       # [MODIFICADO] + compresión
│   ├── HistoryService.ts     # [NUEVO]
│   ├── ImageCompressor.ts    # [NUEVO]
│   ├── index.ts              # [MODIFICADO] + exportaciones
│   ├── KeepAlive.ts
│   ├── QueueService.ts       # [NUEVO]
│   ├── StorageMonitor.ts
│   └── upload.ts             # [MODIFICADO] + historial
│
└── types/
    └── index.ts              # [MODIFICADO] + nuevos tipos
```

---

## Uso Rápido

### Importar servicios

```typescript
import {
  queueService,
  imageCompressor,
  historyService,
  deviceService,
  frameCapture,
  audioCapture,
} from './services';
```

### Importar componentes

```typescript
import {
  StatusBadge,
  CaptureStats,
  getStatusColor,
} from './components';
```

### Importar configuración

```typescript
import {
  APP_CONFIG,
  COLORS,
  getCaptureIntervalFromDevice,
} from './config';
```

---

## Testing

Para verificar la integración:

1. **Verificar servicios:**
   ```typescript
   // En consola o test
   console.log(queueService.getStats());
   console.log(await historyService.getTodayStats());
   console.log(await deviceService.getDeviceInfo());
   ```

2. **Verificar compresión:**
   ```typescript
   const result = await compressImage(testImageUri);
   console.log(`Reducción: ${result.reductionPercent}%`);
   ```

3. **Verificar historial:**
   ```typescript
   const items = await historyService.getToday();
   console.log(`Items hoy: ${items.length}`);
   ```

---

## Notas de Compatibilidad

- Las funciones existentes se mantienen compatibles
- Los nuevos campos en interfaces son opcionales (`?`)
- AsyncStorage keys tienen sufijo `_v1` para versionado
- La compresión está habilitada por defecto pero es configurable

---

## Próximos Pasos Recomendados

1. [ ] Agregar tests unitarios para nuevos servicios
2. [ ] Implementar sincronización con backend
3. [ ] Agregar notificaciones push para cola de uploads
4. [ ] Implementar limpieza automática de historial antiguo
5. [ ] Agregar métricas de uso de almacenamiento
