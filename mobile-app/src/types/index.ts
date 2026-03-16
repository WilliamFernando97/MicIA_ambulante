/**
 * Types - MicIA Mobile App
 * 
 * Tipos compartidos para la aplicacion movil.
 * ACTUALIZADO segun reunion para soportar frames + audio separados.
 * 
 * FASE A: Nuevos tipos para QueueService, HistoryService, DeviceService
 */

// ============================================================================
// USER & AUTH
// ============================================================================

export interface User {
  id: number;
  username: string;
  email: string;
  role: 'operator' | 'analyst' | 'admin';
  is_active: boolean;
  created_at: string;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

// ============================================================================
// LOCATION
// ============================================================================

export interface Location {
  latitude: number;
  longitude: number;
  accuracy?: number;
  timestamp?: number;
}

// ============================================================================
// UPLOAD
// ============================================================================

export interface UploadProgress {
  loaded: number;
  total: number;
  percentage: number;
}

// ============================================================================
// SESSION (NUEVO - Frames + Audio)
// ============================================================================

export interface FrameData {
  path: string;
  timestamp: number;
}

export interface RecordingResult {
  sessionId: string;
  frames: FrameData[];
  framesDirectory: string;
  audioUri?: string;
  syncTimestamp: number;
  duration: number;
  totalFrames: number;
  totalSizeBytes: number;
}

export interface SessionUploadParams {
  sessionId: string;
  frames: FrameData[];
  framesDirectory: string;
  audioUri?: string;
  location?: Location | null;
  locationId?: string;
  locationName?: string;
  syncTimestamp: number;
  sessionType: 'bodycam' | 'counter_station';
  duration: number;
  totalFrames: number;
  totalSizeBytes: number;
}

export interface SessionUploadResponse {
  session_id: string;
  status: 'processing' | 'pending' | 'error';
  frames_received: number;
  audio_received: boolean;
  message?: string;
}

export interface SessionStatus {
  session_id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
  current_stage: string;
  created_at: string;
  completed_at?: string;
  error?: string;
}

export interface SessionResults {
  session_id: string;
  status: string;
  unified_timeline?: TimelineEntry[];
  correlation_metrics?: CorrelationMetrics;
  audio_analysis?: any;
  detected_products?: DetectedProduct[];
}

// ============================================================================
// TIMELINE & ANALYSIS
// ============================================================================

export interface TimelineEntry {
  timestamp_start_ms: number;
  timestamp_end_ms: number;
  duration_ms: number;
  audio?: {
    text: string;
    speaker: string;
  };
  video?: {
    productos_vistos: DetectedProduct[];
    productos_count: number;
  };
  correlacion?: {
    tipo: string;
    producto_audio: string;
    producto_video: string;
    confianza: 'alta' | 'media' | 'baja';
  } | null;
}

export interface DetectedProduct {
  sku: string;
  nombre: string;
  categoria: string;
  confidence: number;
  timestamp: number;
  frame_path?: string;
  bbox?: number[];
  match_type: 'milvus_vector_search' | 'no_match' | 'yolo_fallback';
}

export interface CorrelationMetrics {
  total_segmentos: number;
  segmentos_con_audio: number;
  segmentos_con_video: number;
  segmentos_con_correlacion: number;
  productos_correlacionados: number;
  productos_totales_video: number;
  productos_unicos: number;
  cobertura_audio_video: number;
  processing_time_ms: number;
}

// ============================================================================
// LEGACY (mantener por compatibilidad)
// ============================================================================

export interface Video {
  id: string;
  filename: string;
  file_size: number;
  duration_seconds: number;
  upload_date: string;
  processing_status: 'pending' | 'processing' | 'completed' | 'failed';
  uploaded_by: number;
  gps_latitude?: number;
  gps_longitude?: number;
}

export interface VideoUploadResponse {
  video_id: string;
  filename: string;
  status: string;
  message: string;
}

// ============================================================================
// QUEUE SERVICE TYPES (FASE A)
// ============================================================================

export type QueueItemType = 'frame' | 'audio' | 'session';

export type QueueItemStatus = 
  | 'pending'       // Esperando para procesar
  | 'uploading'     // Subiendo actualmente
  | 'uploaded'      // Subido exitosamente
  | 'failed'        // Falló después de máx. reintentos
  | 'cancelled';    // Cancelado por el usuario

export interface QueueItem {
  id: string;
  type: QueueItemType;
  localUri: string;
  sessionId: string;
  timestamp: number;
  createdAt: string;
  status: QueueItemStatus;
  retryCount: number;
  maxRetries: number;
  nextRetryDelay: number;
  lastRetryAt: string | null;
  error?: string;
  metadata?: Record<string, any>;
}

export interface QueueStats {
  total: number;
  pending: number;
  uploading: number;
  uploaded: number;
  failed: number;
  totalSizeBytes: number;
}

// ============================================================================
// HISTORY SERVICE TYPES (FASE A)
// ============================================================================

export type CaptureType = 'frame' | 'audio' | 'session';

export type CaptureStatus = 
  | 'capturing'     // Capturando actualmente
  | 'compressing'   // Comprimiendo
  | 'uploading'     // Subiendo
  | 'uploaded'      // Subido exitosamente
  | 'pending'       // Pendiente de subida
  | 'failed';       // Falló

export interface HistoryItem {
  id: string;
  type: CaptureType;
  sessionId: string;
  timestamp: string;
  fecha: string;
  status: CaptureStatus;
  fileSizeKB?: number;
  compressedSizeKB?: number;
  duration?: number;
  error?: string;
  uploadedAt?: string;
  s3Path?: string;
  metadata?: Record<string, any>;
}

export interface HistoryStats {
  total: number;
  byStatus: {
    capturing: number;
    compressing: number;
    uploading: number;
    uploaded: number;
    pending: number;
    failed: number;
  };
  byType: {
    frame: number;
    audio: number;
    session: number;
  };
  totalSizeKB: number;
  compressedSizeKB: number;
  savingsPercent: number;
}

export interface HistoryFilter {
  fecha?: string;
  fechaStart?: string;
  fechaEnd?: string;
  type?: CaptureType;
  status?: CaptureStatus;
  sessionId?: string;
  limit?: number;
}

// ============================================================================
// DEVICE SERVICE TYPES (FASE A)
// ============================================================================

export interface DeviceInfo {
  deviceId: string;
  deviceName: string;
  modelName: string;
  osName: string;
  osVersion: string;
  appVersion: string;
  registeredAt: string;
  updatedAt: string;
}

export interface DeviceSettings {
  captureIntervalMs: number;
  audioEnabled: boolean;
  compressionEnabled: boolean;
  maxStorageMB: number;
  autoUpload: boolean;
  locationEnabled: boolean;
}

// ============================================================================
// IMAGE COMPRESSOR TYPES (FASE A)
// ============================================================================

export interface CompressionConfig {
  targetSizeKB: number;
  minSizeKB: number;
  maxSizeKB: number;
  maxAttempts: number;
}

export interface CompressionResult {
  uri: string;
  originalSizeKB: number;
  compressedSizeKB: number;
  reductionPercent: number;
  quality: number;
  width: number;
  attempts: number;
}

// ============================================================================
// FRAME CAPTURE TYPES (FASE C - Actualizados)
// ============================================================================

export interface CapturedFrame {
  uri: string;
  timestamp: number;         // Timestamp en ms desde inicio de sesión
  absoluteTimestamp: number; // Timestamp absoluto (Date.now())
  width: number;
  height: number;
  fileSize: number;
  // FASE C: Datos de compresión
  originalSize?: number;     // Tamaño original antes de compresión
  compressedSize?: number;   // Tamaño después de compresión
  wasCompressed?: boolean;   // Si fue comprimido
}

export interface FrameCaptureConfig {
  framesPerSecond: number;    // Frames por segundo a capturar
  quality: number;            // Calidad JPEG 0-1
  maxFrames: number;          // Máximo de frames a guardar
  imageWidth: number;         // Ancho de imagen
  // FASE C: Opciones de compresión
  compressionEnabled: boolean; // Habilitar compresión inteligente
  targetSizeKB: number;       // Tamaño objetivo en KB
  trackHistory: boolean;      // Registrar en historial
}

export interface FrameCaptureSession {
  sessionId: string;
  startTime: number;
  frames: CapturedFrame[];
  config: FrameCaptureConfig;
  status: 'idle' | 'capturing' | 'paused' | 'stopped';
  framesDirectory: string;
}

export interface FrameCaptureStats {
  framesCaptures: number;
  totalSizeBytes: number;
  averageFrameSizeBytes: number;
  duration: number;
  fps: number;
  // FASE C: Estadísticas de compresión
  originalSizeBytes: number;
  compressedSizeBytes: number;
  savingsPercent: number;
  framesCompressed: number;
}

// ============================================================================
// AUDIO CAPTURE TYPES (FASE C - Actualizados)
// ============================================================================

export interface AudioCaptureConfig {
  sampleRate: number;
  numberOfChannels: 1 | 2;
  bitRate: number;
  extension: '.wav' | '.m4a' | '.aac';
}

export interface AudioCaptureResult {
  uri: string;
  duration: number;           // en milisegundos
  fileSize: number;           // en bytes
  format: string;
  timestamp: number;          // timestamp de inicio
}

export interface AudioCaptureStatus {
  isRecording: boolean;
  durationMillis: number;
  metering?: number;          // nivel de audio (-160 a 0 dB)
}

// ============================================================================
// UI COMPONENT TYPES (FASE B)
// ============================================================================

export type BadgeStatus = 
  | 'capturing'
  | 'compressing'
  | 'uploading'
  | 'uploaded'
  | 'pending'
  | 'failed'
  | 'cancelled'
  | 'processing'
  | 'completed';

export type BadgeSize = 'small' | 'medium' | 'large';

export interface StatusBadgeProps {
  status: BadgeStatus;
  size?: BadgeSize;
  showIcon?: boolean;
  showText?: boolean;
  customText?: string;
}

// ============================================================================
// RECORDING MODES TYPES (FASE C)
// ============================================================================

export interface BodycamConfig {
  maxDuration: number;
  quality: '720p' | '1080p';
  gpsEnabled: boolean;
  autoUpload: boolean;
}

export interface CounterStationConfig {
  maxDuration: number;
  quality: '1080p';
  gpsEnabled: boolean;
  locationId: string;
  locationName: string;
  autoStart: boolean;
  externalMicEnabled: boolean;
  syncTimestamp: boolean;
  audioSampleRate: number;
  audioChannels: 1 | 2;
}

export interface RecordingMode {
  type: 'bodycam' | 'counter_station';
  bodycam?: BodycamConfig;
  counter_station?: CounterStationConfig;
}

export interface PredefinedLocation {
  id: string;
  name: string;
  address: string;
  type: 'farmacia' | 'bodega' | 'punto_venta';
}