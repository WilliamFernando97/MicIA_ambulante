/**
 * Services Index - MicIA Mobile App
 * 
 * Exporta todos los servicios disponibles.
 * 
 * FASE A: QueueService, ImageCompressor, HistoryService, DeviceService
 * FASE B: Componentes UI (StatusBadge, CaptureStats)
 * FASE C: Integraciones (compresión, historial, modo silencioso)
 * FASE D: Exportaciones finales
 */

// ============================================================================
// API & AUTH
// ============================================================================

export { default as apiClient } from './api';
export { default as authService } from './auth';

// ============================================================================
// UPLOAD SERVICE
// ============================================================================

export { 
  default as uploadService, 
  uploadService as uploadServiceInstance,
  type SessionUploadParams,
  type SessionUploadResponse,
  type FrameData,
} from './upload';

// ============================================================================
// FRAME CAPTURE SERVICE (FASE C: con compresión e historial)
// ============================================================================

export { 
  frameCapture, 
  default as FrameCaptureService,
  FRAME_CAPTURE_CONFIGS,
  type CapturedFrame,
  type FrameCaptureConfig,
  type FrameCaptureSession,
  type FrameCaptureStats,
} from './FrameCapture';

// ============================================================================
// AUDIO CAPTURE SERVICE (FASE C: con modo silencioso e historial)
// ============================================================================

export { 
  audioCapture,
  default as AudioCaptureService,
  AUDIO_CONFIGS,
  type AudioCaptureConfig,
  type AudioCaptureResult,
  type AudioCaptureStatus,
  type AudioStatusCallback,
} from './AudioCapture';

// ============================================================================
// STORAGE MONITOR
// ============================================================================

export { default as storageMonitor } from './StorageMonitor';

// ============================================================================
// KEEP ALIVE
// ============================================================================

export { default as keepAlive } from './KeepAlive';

// ============================================================================
// QUEUE SERVICE (FASE A)
// ============================================================================

export { 
  queueService, 
  default as QueueService,
  type QueueItem,
  type QueueItemType,
  type QueueItemStatus,
  type QueueStats,
  type ProcessResult,
} from './QueueService';

// ============================================================================
// IMAGE COMPRESSOR (FASE A)
// ============================================================================

export { 
  imageCompressor,
  default as ImageCompressor,
  compressImage,
  compressImages,
  getImageSizeKB,
  needsCompression,
  type CompressionConfig,
  type CompressionResult,
  type CompressionLevel,
} from './ImageCompressor';

// ============================================================================
// HISTORY SERVICE (FASE A)
// ============================================================================

export { 
  historyService, 
  default as HistoryService,
  type HistoryItem,
  type HistoryStats,
  type HistoryFilter,
  type CaptureType,
  type CaptureStatus,
} from './HistoryService';

// ============================================================================
// DEVICE SERVICE (FASE A)
// ============================================================================

export { 
  deviceService, 
  default as DeviceService,
  type DeviceInfo,
  type DeviceSettings,
} from './DeviceService';

// ============================================================================
// RE-EXPORT ALL TYPES FROM TYPES MODULE
// ============================================================================

export type {
  // User & Auth
  User,
  LoginRequest,
  LoginResponse,
  // Location
  Location,
  // Upload
  UploadProgress,
  // Session
  RecordingResult,
  SessionStatus,
  SessionResults,
  // Timeline & Analysis
  TimelineEntry,
  DetectedProduct,
  CorrelationMetrics,
  // Legacy
  Video,
  VideoUploadResponse,
  // UI
  BadgeStatus,
  BadgeSize,
  StatusBadgeProps,
  // Recording Modes
  BodycamConfig,
  CounterStationConfig,
  RecordingMode,
  PredefinedLocation,
} from '../types';
