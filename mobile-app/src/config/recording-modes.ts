/**
 * Recording Modes Configuration
 * 
 * Define los modos de grabación disponibles en la APK:
 * - bodycam: Operador de campo móvil (original VLLM-GraphQuery)
 * - counter_station: Tablet fija en counter de farmacia (MicIA Farmamia)
 * 
 * FASE C: Integración con DeviceService para configuración dinámica
 */

import { deviceService } from '../services/DeviceService';

// ============================================================================
// INTERFACES
// ============================================================================

export interface BodycamConfig {
  maxDuration: number;        // Máximo segundos de grabación
  quality: '720p' | '1080p';  // Calidad de video
  gpsEnabled: boolean;        // Capturar ubicación GPS
  autoUpload: boolean;        // Subir automáticamente al terminar
}

export interface CounterStationConfig {
  maxDuration: number;        // Máximo segundos de grabación
  quality: '1080p';           // Siempre alta calidad
  gpsEnabled: boolean;        // false (ubicación fija conocida)
  locationId: string;         // ID del punto: 'farmacia_centro_caja3'
  locationName: string;       // Nombre legible: 'Farmacia Centro - Caja 3'
  autoStart: boolean;         // Iniciar grabación automáticamente
  externalMicEnabled: boolean; // Usar micrófono externo USB
  syncTimestamp: boolean;     // Sincronizar timestamp audio/video
  audioSampleRate: number;    // 44100 Hz por defecto
  audioChannels: 1 | 2;       // Mono o estéreo
}

export interface RecordingMode {
  type: 'bodycam' | 'counter_station';
  bodycam?: BodycamConfig;
  counter_station?: CounterStationConfig;
}

// ============================================================================
// CONFIGURACIONES POR DEFECTO
// ============================================================================

export const BODYCAM_CONFIG: RecordingMode = {
  type: 'bodycam',
  bodycam: {
    maxDuration: 300,         // 5 minutos
    quality: '720p',
    gpsEnabled: true,
    autoUpload: true,
  },
};

export const COUNTER_STATION_CONFIG: RecordingMode = {
  type: 'counter_station',
  counter_station: {
    maxDuration: 600,         // 10 minutos
    quality: '1080p',
    gpsEnabled: false,        // Ubicación fija
    locationId: '',           // Se configura en setup
    locationName: '',         // Se configura en setup
    autoStart: false,         // El asesor inicia manualmente
    externalMicEnabled: true, // Usar micrófono externo
    syncTimestamp: true,      // Sincronizar audio/video
    audioSampleRate: 44100,
    audioChannels: 1,         // Mono para mejor captura de voz
  },
};

// ============================================================================
// HELPER FUNCTIONS
// ============================================================================

/**
 * Obtiene la configuración activa según el modo seleccionado
 */
export function getActiveConfig(mode: RecordingMode): BodycamConfig | CounterStationConfig {
  if (mode.type === 'bodycam' && mode.bodycam) {
    return mode.bodycam;
  }
  if (mode.type === 'counter_station' && mode.counter_station) {
    return mode.counter_station;
  }
  throw new Error(`Invalid recording mode configuration: ${mode.type}`);
}

/**
 * Valida que la configuración de counter_station tenga locationId
 */
export function validateCounterConfig(config: CounterStationConfig): boolean {
  return Boolean(config.locationId && config.locationId.length > 0);
}

/**
 * Genera el payload para upload según el modo
 */
export function generateUploadPayload(
  mode: RecordingMode,
  videoUri: string,
  audioUri?: string,
  syncTimestamp?: number,
): Record<string, any> {
  const basePayload = {
    session_type: mode.type,
    video_uri: videoUri,
  };

  if (mode.type === 'bodycam' && mode.bodycam) {
    return {
      ...basePayload,
      gps_enabled: mode.bodycam.gpsEnabled,
    };
  }

  if (mode.type === 'counter_station' && mode.counter_station) {
    return {
      ...basePayload,
      audio_uri: audioUri,
      location_id: mode.counter_station.locationId,
      location_name: mode.counter_station.locationName,
      sync_timestamp: syncTimestamp,
      external_mic: mode.counter_station.externalMicEnabled,
    };
  }

  return basePayload;
}

// ============================================================================
// LISTA DE UBICACIONES PREDEFINIDAS (se puede cargar desde API)
// ============================================================================

export interface PredefinedLocation {
  id: string;
  name: string;
  address: string;
  type: 'farmacia' | 'bodega' | 'punto_venta';
}

export const PREDEFINED_LOCATIONS: PredefinedLocation[] = [
  // Estos valores se cargarán desde la API en producción
  {
    id: 'farmacia_mia_centro_caja1',
    name: 'Farmacia MIA Centro - Caja 1',
    address: 'Av. Principal 123, Centro',
    type: 'farmacia',
  },
  {
    id: 'farmacia_mia_centro_caja2',
    name: 'Farmacia MIA Centro - Caja 2',
    address: 'Av. Principal 123, Centro',
    type: 'farmacia',
  },
  {
    id: 'farmacia_mia_norte_caja1',
    name: 'Farmacia MIA Norte - Caja 1',
    address: 'Av. Norte 456, Zona Norte',
    type: 'farmacia',
  },
];

// ============================================================================
// STORAGE KEYS
// ============================================================================

export const STORAGE_KEYS = {
  RECORDING_MODE: '@micia/recording_mode',
  COUNTER_CONFIG: '@micia/counter_config',
  SELECTED_LOCATION: '@micia/selected_location',
};

// ============================================================================
// FASE C: FUNCIONES CON DEVICESERVICE
// ============================================================================

/**
 * FASE C: Obtiene el intervalo de captura desde DeviceService
 */
export async function getCaptureIntervalFromDevice(): Promise<number> {
  try {
    const interval = await deviceService.getCaptureInterval();
    return interval;
  } catch (error) {
    console.log('[recording-modes] Using default interval (DeviceService error)');
    return 30000; // 30 segundos por defecto
  }
}

/**
 * FASE C: Obtiene el intervalo de captura en segundos
 */
export async function getCaptureIntervalSecondsFromDevice(): Promise<number> {
  const intervalMs = await getCaptureIntervalFromDevice();
  return Math.round(intervalMs / 1000);
}

/**
 * FASE C: Obtiene frames por segundo basado en el intervalo configurado
 */
export async function getFramesPerSecondFromDevice(): Promise<number> {
  const intervalMs = await getCaptureIntervalFromDevice();
  if (intervalMs <= 0) return 1;
  return 1000 / intervalMs;
}

/**
 * FASE C: Genera metadata del dispositivo para uploads
 */
export async function getDeviceMetadataForUpload(): Promise<Record<string, string>> {
  try {
    return await deviceService.getDeviceMetadata();
  } catch (error) {
    console.error('[recording-modes] Error getting device metadata:', error);
    return {
      deviceId: 'unknown',
      deviceName: 'Unknown Device',
    };
  }
}

/**
 * FASE C: Verifica si el dispositivo está registrado
 */
export async function isDeviceRegistered(): Promise<boolean> {
  try {
    return await deviceService.isRegistered();
  } catch (error) {
    return false;
  }
}

/**
 * FASE C: Obtiene configuración de grabación mejorada con datos del dispositivo
 */
export async function getEnhancedRecordingConfig(
  mode: RecordingMode
): Promise<RecordingMode & { deviceMetadata: Record<string, string> }> {
  const deviceMetadata = await getDeviceMetadataForUpload();
  
  return {
    ...mode,
    deviceMetadata,
  };
}

/**
 * FASE C: Calcula el máximo de frames basado en duración y configuración del dispositivo
 */
export async function calculateMaxFrames(
  maxDurationSeconds: number
): Promise<number> {
  const fps = await getFramesPerSecondFromDevice();
  return Math.ceil(maxDurationSeconds * fps);
}
