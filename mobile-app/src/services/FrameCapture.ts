/**
 * Frame Capture Service
 * 
 * Servicio para captura de frames de video con timestamps.
 * En lugar de grabar video MP4 y extraer frames después,
 * capturamos frames directamente durante la grabación.
 * 
 * NUEVO: Según reunión - APK hace chunking local, envía frames + audio separados.
 * 
 * FASE C: Integración con ImageCompressor para compresión inteligente,
 *         HistoryService para tracking de capturas.
 */

import { Camera, CameraCapturedPicture } from 'expo-camera';
import * as FileSystem from 'expo-file-system';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { imageCompressor, CompressionResult } from './ImageCompressor';
import { historyService } from './HistoryService';
import { deviceService } from './DeviceService';

// ============================================================================
// TYPES
// ============================================================================

export interface CapturedFrame {
  uri: string;
  timestamp: number;       // Timestamp en ms desde inicio de sesión
  absoluteTimestamp: number; // Timestamp absoluto (Date.now())
  width: number;
  height: number;
  fileSize: number;
  // FASE C: Datos de compresión
  originalSize?: number;    // Tamaño original antes de compresión
  compressedSize?: number;  // Tamaño después de compresión
  wasCompressed?: boolean;  // Si fue comprimido
}

export interface FrameCaptureConfig {
  framesPerSecond: number;    // Frames por segundo a capturar (default: 1)
  quality: number;            // Calidad JPEG 0-1 (default: 0.7)
  maxFrames: number;          // Máximo de frames a guardar (default: 1800 = 30 min * 1 fps)
  imageWidth: number;         // Ancho de imagen (default: 640)
  // FASE C: Opciones de compresión
  compressionEnabled: boolean; // Habilitar compresión inteligente (default: true)
  targetSizeKB: number;       // Tamaño objetivo en KB (default: 500)
  trackHistory: boolean;      // Registrar en historial (default: true)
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
// DEFAULT CONFIGS
// ============================================================================

export const FRAME_CAPTURE_CONFIGS = {
  // Configuración estándar: 1 frame por segundo
  STANDARD: {
    framesPerSecond: 1,
    quality: 0.7,
    maxFrames: 1800,    // 30 minutos a 1 fps
    imageWidth: 640,
    compressionEnabled: true,
    targetSizeKB: 500,
    trackHistory: true,
  } as FrameCaptureConfig,
  
  // Configuración de alta frecuencia: 2 fps
  HIGH_FREQUENCY: {
    framesPerSecond: 2,
    quality: 0.6,
    maxFrames: 3600,    // 30 minutos a 2 fps
    imageWidth: 640,
    compressionEnabled: true,
    targetSizeKB: 300,   // Más agresivo para más frames
    trackHistory: true,
  } as FrameCaptureConfig,
  
  // Configuración de baja frecuencia: 0.5 fps (1 frame cada 2 segundos)
  LOW_FREQUENCY: {
    framesPerSecond: 0.5,
    quality: 0.8,
    maxFrames: 900,     // 30 minutos a 0.5 fps
    imageWidth: 800,
    compressionEnabled: true,
    targetSizeKB: 700,   // Más calidad para menos frames
    trackHistory: true,
  } as FrameCaptureConfig,
  
  // Configuración para counter_station (optimizada para farmacia)
  COUNTER_STATION: {
    framesPerSecond: 1,
    quality: 0.75,
    maxFrames: 1800,
    imageWidth: 720,
    compressionEnabled: true,
    targetSizeKB: 500,
    trackHistory: true,
  } as FrameCaptureConfig,
};

// ============================================================================
// FRAME CAPTURE SERVICE
// ============================================================================

class FrameCaptureService {
  private currentSession: FrameCaptureSession | null = null;
  private captureInterval: NodeJS.Timeout | null = null;
  private cameraRef: Camera | null = null;
  private statusCallback: ((stats: FrameCaptureStats) => void) | null = null;

  /**
   * Inicializa una sesión de captura de frames
   * FASE C: Lee intervalo de DeviceService si no se especifica
   */
  async initializeSession(
    sessionId: string,
    config?: Partial<FrameCaptureConfig>
  ): Promise<boolean> {
    try {
      // Obtener configuración base
      let baseConfig = FRAME_CAPTURE_CONFIGS.STANDARD;
      
      // FASE C: Leer intervalo de DeviceService si está disponible
      try {
        const deviceSettings = await deviceService.getSettings();
        if (deviceSettings && deviceSettings.captureIntervalMs > 0) {
          // Convertir intervalo a fps
          const fpsFromSettings = 1000 / deviceSettings.captureIntervalMs;
          baseConfig = {
            ...baseConfig,
            framesPerSecond: fpsFromSettings,
            compressionEnabled: deviceSettings.compressionEnabled,
          };
          console.log(`[FrameCapture] Using device interval: ${deviceSettings.captureIntervalMs}ms (${fpsFromSettings.toFixed(2)} fps)`);
        }
      } catch (settingsError) {
        console.log('[FrameCapture] Using default config (DeviceService not available)');
      }

      // Merge con config proporcionado
      const finalConfig: FrameCaptureConfig = {
        ...baseConfig,
        ...config,
      };

      // Crear directorio para frames
      const framesDir = `${FileSystem.documentDirectory}frames/${sessionId}/`;
      await FileSystem.makeDirectoryAsync(framesDir, { intermediates: true });

      this.currentSession = {
        sessionId,
        startTime: Date.now(),
        frames: [],
        config: finalConfig,
        status: 'idle',
        framesDirectory: framesDir,
      };

      console.log(`Frame capture session initialized: ${sessionId}`);
      console.log(`Frames directory: ${framesDir}`);
      console.log(`Config: ${finalConfig.framesPerSecond} fps, quality ${finalConfig.quality}, compression: ${finalConfig.compressionEnabled}`);

      return true;
    } catch (error) {
      console.error('Error initializing frame capture session:', error);
      return false;
    }
  }

  /**
   * Establece la referencia a la cámara
   */
  setCameraRef(ref: Camera | null): void {
    this.cameraRef = ref;
  }

  /**
   * Inicia la captura de frames
   */
  async startCapture(
    onStatusUpdate?: (stats: FrameCaptureStats) => void
  ): Promise<boolean> {
    if (!this.currentSession) {
      console.error('No session initialized');
      return false;
    }

    if (!this.cameraRef) {
      console.error('Camera reference not set');
      return false;
    }

    if (this.currentSession.status === 'capturing') {
      console.warn('Already capturing');
      return false;
    }

    try {
      this.statusCallback = onStatusUpdate || null;
      this.currentSession.status = 'capturing';
      this.currentSession.startTime = Date.now();

      // Calcular intervalo entre frames
      const intervalMs = 1000 / this.currentSession.config.framesPerSecond;

      // Iniciar intervalo de captura
      this.captureInterval = setInterval(async () => {
        await this.captureFrame();
      }, intervalMs);

      // Capturar primer frame inmediatamente
      await this.captureFrame();

      console.log(`Frame capture started: ${this.currentSession.config.framesPerSecond} fps`);
      return true;
    } catch (error) {
      console.error('Error starting frame capture:', error);
      this.currentSession.status = 'idle';
      return false;
    }
  }

  /**
   * Captura un frame individual
   * FASE C: Integrado con ImageCompressor para compresión inteligente
   */
  private async captureFrame(): Promise<void> {
    if (!this.currentSession || !this.cameraRef) return;
    if (this.currentSession.status !== 'capturing') return;

    // Verificar límite de frames
    if (this.currentSession.frames.length >= this.currentSession.config.maxFrames) {
      console.warn('Max frames reached, stopping capture');
      await this.stopCapture();
      return;
    }

    try {
      const absoluteTimestamp = Date.now();
      const relativeTimestamp = absoluteTimestamp - this.currentSession.startTime;

      // Capturar foto
      const photo = await this.cameraRef.takePictureAsync({
        quality: this.currentSession.config.quality,
        base64: false,
        skipProcessing: true, // Más rápido
      });

      if (!photo || !photo.uri) {
        console.warn('Failed to capture frame');
        return;
      }

      // Generar nombre de archivo con timestamp
      const frameIndex = this.currentSession.frames.length;
      const filename = `frame_${frameIndex.toString().padStart(5, '0')}_${relativeTimestamp}.jpg`;
      const framePath = `${this.currentSession.framesDirectory}${filename}`;

      // Variables para tracking de tamaños
      let finalUri = photo.uri;
      let originalSize = 0;
      let compressedSize = 0;
      let wasCompressed = false;

      // Obtener tamaño original
      const originalInfo = await FileSystem.getInfoAsync(photo.uri, { size: true });
      originalSize = (originalInfo as any).size || 0;

      // FASE C: Aplicar compresión inteligente si está habilitada
      if (this.currentSession.config.compressionEnabled && originalSize > 0) {
        try {
          const compressionResult = await imageCompressor.compress(photo.uri, {
            targetSizeKB: this.currentSession.config.targetSizeKB,
          });
          
          finalUri = compressionResult.uri;
          compressedSize = compressionResult.compressedSizeKB * 1024;
          wasCompressed = true;
          
          // Eliminar archivo original si es diferente
          if (compressionResult.uri !== photo.uri) {
            await FileSystem.deleteAsync(photo.uri, { idempotent: true });
          }
          
          console.log(
            `[FrameCapture] Frame ${frameIndex}: ${Math.round(originalSize/1024)}KB → ` +
            `${compressionResult.compressedSizeKB}KB (${compressionResult.reductionPercent}% saved)`
          );
        } catch (compressError) {
          console.warn('[FrameCapture] Compression failed, using original:', compressError);
          wasCompressed = false;
        }
      }

      // Mover archivo al directorio de sesión
      await FileSystem.moveAsync({
        from: finalUri,
        to: framePath,
      });

      // Obtener tamaño final del archivo
      const fileInfo = await FileSystem.getInfoAsync(framePath, { size: true });
      const fileSize = (fileInfo as any).size || 0;

      // Crear objeto de frame
      const frame: CapturedFrame = {
        uri: framePath,
        timestamp: relativeTimestamp,
        absoluteTimestamp,
        width: photo.width,
        height: photo.height,
        fileSize,
        // FASE C: Datos de compresión
        originalSize,
        compressedSize: wasCompressed ? fileSize : undefined,
        wasCompressed,
      };

      this.currentSession.frames.push(frame);

      // FASE C: Registrar en historial si está habilitado
      if (this.currentSession.config.trackHistory) {
        const frameId = `frame_${this.currentSession.sessionId}_${frameIndex}`;
        await historyService.addFrame(
          frameId,
          this.currentSession.sessionId,
          'capturing',
          {
            fileSizeKB: Math.round(originalSize / 1024),
            compressedSizeKB: wasCompressed ? Math.round(fileSize / 1024) : undefined,
          }
        );
      }

      // Notificar progreso
      if (this.statusCallback) {
        this.statusCallback(this.getStats());
      }

    } catch (error) {
      console.error('Error capturing frame:', error);
    }
  }

  /**
   * Pausa la captura
   */
  pauseCapture(): void {
    if (!this.currentSession) return;
    
    if (this.captureInterval) {
      clearInterval(this.captureInterval);
      this.captureInterval = null;
    }
    
    this.currentSession.status = 'paused';
    console.log('Frame capture paused');
  }

  /**
   * Reanuda la captura
   */
  async resumeCapture(): Promise<boolean> {
    if (!this.currentSession) return false;
    if (this.currentSession.status !== 'paused') return false;

    return this.startCapture(this.statusCallback || undefined);
  }

  /**
   * Detiene la captura y retorna los frames
   */
  async stopCapture(): Promise<CapturedFrame[]> {
    if (!this.currentSession) return [];

    // Detener intervalo
    if (this.captureInterval) {
      clearInterval(this.captureInterval);
      this.captureInterval = null;
    }

    this.currentSession.status = 'stopped';
    
    const frames = [...this.currentSession.frames];
    console.log(`Frame capture stopped. Total frames: ${frames.length}`);

    return frames;
  }

  /**
   * Obtiene estadísticas de la sesión actual
   * FASE C: Incluye estadísticas de compresión
   */
  getStats(): FrameCaptureStats {
    if (!this.currentSession) {
      return {
        framesCaptures: 0,
        totalSizeBytes: 0,
        averageFrameSizeBytes: 0,
        duration: 0,
        fps: 0,
        // FASE C
        originalSizeBytes: 0,
        compressedSizeBytes: 0,
        savingsPercent: 0,
        framesCompressed: 0,
      };
    }

    const totalSize = this.currentSession.frames.reduce(
      (sum, frame) => sum + frame.fileSize,
      0
    );
    
    const duration = this.currentSession.frames.length > 0
      ? (Date.now() - this.currentSession.startTime) / 1000
      : 0;

    // FASE C: Calcular estadísticas de compresión
    let originalSizeBytes = 0;
    let compressedSizeBytes = 0;
    let framesCompressed = 0;

    for (const frame of this.currentSession.frames) {
      if (frame.originalSize) {
        originalSizeBytes += frame.originalSize;
      }
      if (frame.wasCompressed && frame.compressedSize) {
        compressedSizeBytes += frame.compressedSize;
        framesCompressed++;
      }
    }

    const savingsPercent = originalSizeBytes > 0
      ? Math.round((1 - compressedSizeBytes / originalSizeBytes) * 100)
      : 0;

    return {
      framesCaptures: this.currentSession.frames.length,
      totalSizeBytes: totalSize,
      averageFrameSizeBytes: this.currentSession.frames.length > 0
        ? Math.round(totalSize / this.currentSession.frames.length)
        : 0,
      duration,
      fps: duration > 0
        ? this.currentSession.frames.length / duration
        : 0,
      // FASE C
      originalSizeBytes,
      compressedSizeBytes: compressedSizeBytes || totalSize,
      savingsPercent,
      framesCompressed,
    };
  }

  /**
   * Obtiene los frames de la sesión actual
   */
  getFrames(): CapturedFrame[] {
    return this.currentSession?.frames || [];
  }

  /**
   * Obtiene el ID de sesión actual
   */
  getSessionId(): string | null {
    return this.currentSession?.sessionId || null;
  }

  /**
   * Obtiene el directorio de frames
   */
  getFramesDirectory(): string | null {
    return this.currentSession?.framesDirectory || null;
  }

  /**
   * Limpia la sesión y elimina archivos temporales
   */
  async cleanup(): Promise<void> {
    if (this.captureInterval) {
      clearInterval(this.captureInterval);
      this.captureInterval = null;
    }

    if (this.currentSession) {
      try {
        // Eliminar directorio de frames
        await FileSystem.deleteAsync(
          this.currentSession.framesDirectory,
          { idempotent: true }
        );
        console.log('Frame session cleaned up');
      } catch (error) {
        console.error('Error cleaning up frame session:', error);
      }
    }

    this.currentSession = null;
    this.cameraRef = null;
    this.statusCallback = null;
  }

  /**
   * Prepara los frames para upload (genera metadata JSON)
   */
  async prepareForUpload(): Promise<{
    framesMetadata: Array<{ path: string; timestamp: number }>;
    framesDirectory: string;
    totalFrames: number;
    totalSizeBytes: number;
  } | null> {
    if (!this.currentSession) return null;

    const framesMetadata = this.currentSession.frames.map((frame) => ({
      path: frame.uri,
      timestamp: frame.timestamp,
    }));

    const stats = this.getStats();

    return {
      framesMetadata,
      framesDirectory: this.currentSession.framesDirectory,
      totalFrames: framesMetadata.length,
      totalSizeBytes: stats.totalSizeBytes,
    };
  }

  /**
   * Guarda metadata de frames para recovery offline
   */
  async saveMetadataForOffline(): Promise<void> {
    if (!this.currentSession) return;

    const metadata = {
      sessionId: this.currentSession.sessionId,
      framesDirectory: this.currentSession.framesDirectory,
      frames: this.currentSession.frames.map((f) => ({
        uri: f.uri,
        timestamp: f.timestamp,
        absoluteTimestamp: f.absoluteTimestamp,
      })),
      savedAt: Date.now(),
    };

    await AsyncStorage.setItem(
      `@micia/frame_session_${this.currentSession.sessionId}`,
      JSON.stringify(metadata)
    );
  }

  /**
   * Recupera sesión guardada offline
   */
  async recoverOfflineSession(sessionId: string): Promise<{
    frames: Array<{ uri: string; timestamp: number }>;
    framesDirectory: string;
  } | null> {
    try {
      const data = await AsyncStorage.getItem(`@micia/frame_session_${sessionId}`);
      if (!data) return null;

      const metadata = JSON.parse(data);
      return {
        frames: metadata.frames,
        framesDirectory: metadata.framesDirectory,
      };
    } catch (error) {
      console.error('Error recovering offline session:', error);
      return null;
    }
  }

  /**
   * Verifica si hay una sesión activa
   */
  isActive(): boolean {
    return this.currentSession?.status === 'capturing';
  }

  /**
   * Obtiene el estado actual de la sesión
   */
  getStatus(): 'idle' | 'capturing' | 'paused' | 'stopped' | null {
    return this.currentSession?.status || null;
  }
}

// ============================================================================
// SINGLETON EXPORT
// ============================================================================

export const frameCapture = new FrameCaptureService();
export default FrameCaptureService;
