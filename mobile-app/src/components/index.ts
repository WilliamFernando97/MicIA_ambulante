/**
 * Components Index - MicIA Mobile App
 * 
 * Exporta todos los componentes disponibles.
 * 
 * FASE B: StatusBadge, CaptureStats
 * FASE D: Exportaciones finales
 */

// ============================================================================
// COMPONENTES EXISTENTES
// ============================================================================

export { default as CounterRecordingUI } from './CounterRecordingUI';
export { default as UploadProgress } from './UploadProgress';
export { default as VideoRecorder } from './VideoRecorder';

// ============================================================================
// STATUS BADGE (FASE B)
// ============================================================================

export {
  // Componente principal
  StatusBadge,
  default as StatusBadgeDefault,
  
  // Componentes auxiliares
  StatusDot,
  StatusIcon,
  StatusText,
  
  // Funciones helper
  getStatusColor,
  getStatusIcon,
  getStatusText,
  getStatusConfig,
  
  // Tipos
  type StatusBadgeProps,
  type BadgeStatus,
  type BadgeSize,
} from './StatusBadge';

// ============================================================================
// CAPTURE STATS (FASE B)
// ============================================================================

export {
  // Componentes
  CaptureStats,
  CaptureStatsCompact,
  default as CaptureStatsDefault,
  
  // Tipos
  type CaptureStatsProps,
} from './CaptureStats';

// ============================================================================
// RE-EXPORT TYPES FROM SERVICES
// ============================================================================

export type {
  HistoryStats,
  QueueStats,
} from '../services';
