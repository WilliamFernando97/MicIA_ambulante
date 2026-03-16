/**
 * Config Index - MicIA Mobile App
 * 
 * Exporta todas las configuraciones y funciones helper.
 * FASE C: Funciones con DeviceService
 * FASE D: Exportaciones finales
 */

// ============================================================================
// RECORDING MODES
// ============================================================================

export {
  // Interfaces
  type BodycamConfig,
  type CounterStationConfig,
  type RecordingMode,
  type PredefinedLocation,
  
  // Configuraciones por defecto
  BODYCAM_CONFIG,
  COUNTER_STATION_CONFIG,
  
  // Funciones helper
  getActiveConfig,
  validateCounterConfig,
  generateUploadPayload,
  
  // Ubicaciones predefinidas
  PREDEFINED_LOCATIONS,
  
  // Storage keys
  STORAGE_KEYS,
  
  // FASE C: Funciones con DeviceService
  getCaptureIntervalFromDevice,
  getCaptureIntervalSecondsFromDevice,
  getFramesPerSecondFromDevice,
  getDeviceMetadataForUpload,
  isDeviceRegistered,
  getEnhancedRecordingConfig,
  calculateMaxFrames,
} from './recording-modes';

// ============================================================================
// CONFIG CONSTANTS
// ============================================================================

/**
 * Configuración de la aplicación
 */
export const APP_CONFIG = {
  // Versión de la app
  VERSION: '2.0.0',
  BUILD: '1',
  
  // API
  API_TIMEOUT: 30000,
  UPLOAD_TIMEOUT: 300000,
  
  // Captura
  DEFAULT_CAPTURE_INTERVAL_MS: 30000,
  MIN_CAPTURE_INTERVAL_MS: 4000,
  MAX_CAPTURE_INTERVAL_MS: 300000,
  
  // Cola
  MAX_RETRY_ATTEMPTS: 3,
  RETRY_INITIAL_DELAY_MS: 2000,
  RETRY_MAX_DELAY_MS: 300000,
  
  // Historial
  MAX_HISTORY_ITEMS: 1000,
  HISTORY_RETENTION_DAYS: 30,
  
  // Compresión
  TARGET_IMAGE_SIZE_KB: 500,
  MIN_IMAGE_SIZE_KB: 200,
  MAX_IMAGE_SIZE_KB: 2000,
  
  // Almacenamiento
  STORAGE_WARNING_PERCENT: 80,
  STORAGE_CRITICAL_PERCENT: 90,
  
  // Keep-alive
  PING_INTERVAL_MS: 30000,
  MAX_CONSECUTIVE_FAILURES: 3,
};

/**
 * Colores de la aplicación
 */
export const COLORS = {
  // Primarios
  primary: '#3b82f6',
  secondary: '#1e293b',
  
  // Estados
  success: '#10b981',
  warning: '#f59e0b',
  error: '#ef4444',
  info: '#0ea5e9',
  
  // Neutros
  background: '#0f172a',
  surface: '#1e293b',
  text: '#fff',
  textSecondary: '#94a3b8',
  textMuted: '#64748b',
  border: '#334155',
  
  // Estados de badge
  capturing: '#6b7280',
  compressing: '#0ea5e9',
  uploading: '#3b82f6',
  uploaded: '#10b981',
  pending: '#f59e0b',
  failed: '#ef4444',
  cancelled: '#374151',
  processing: '#8b5cf6',
  completed: '#10b981',
};

/**
 * Dimensiones y espaciado
 */
export const SPACING = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
};

export const BORDER_RADIUS = {
  sm: 4,
  md: 8,
  lg: 12,
  xl: 16,
  full: 9999,
};

/**
 * Tipografía
 */
export const FONT_SIZES = {
  xs: 10,
  sm: 12,
  md: 14,
  lg: 16,
  xl: 18,
  '2xl': 20,
  '3xl': 24,
  '4xl': 28,
};
