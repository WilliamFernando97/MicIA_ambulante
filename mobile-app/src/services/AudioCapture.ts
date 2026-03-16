/**
 * AudioCapture Service
 * 
 * Servicio especializado para captura de audio de alta calidad,
 * optimizado para micrófono externo USB en modo counter_station.
 * 
 * FASE C: Modo silencioso para evitar sonidos de interfaz,
 *         integración con HistoryService
 */

import { Audio, AVPlaybackStatus } from 'expo-av';
import * as FileSystem from 'expo-file-system';
import { historyService } from './HistoryService';

// ============================================================================
// TYPES
// ============================================================================

export interface AudioCaptureConfig {
  sampleRate: number;
  numberOfChannels: 1 | 2;
  bitRate: number;
  extension: '.wav' | '.m4a' | '.aac';
}

export interface AudioCaptureResult {
  uri: string;
  duration: number;         // en milisegundos
  fileSize: number;         // en bytes
  format: string;
  timestamp: number;        // timestamp de inicio
}

export interface AudioCaptureStatus {
  isRecording: boolean;
  durationMillis: number;
  metering?: number;        // nivel de audio (-160 a 0 dB)
}

export type AudioStatusCallback = (status: AudioCaptureStatus) => void;

// ============================================================================
// DEFAULT CONFIGS
// ============================================================================

export const AUDIO_CONFIGS: Record<string, AudioCaptureConfig> = {
  // Configuración de alta calidad para transcripción (WhisperX)
  HIGH_QUALITY: {
    sampleRate: 44100,
    numberOfChannels: 1 as const,
    bitRate: 128000,
    extension: '.wav',
  },
  
  // Configuración estándar
  STANDARD: {
    sampleRate: 22050,
    numberOfChannels: 1 as const,
    bitRate: 64000,
    extension: '.m4a',
  },
  
  // Configuración para micrófono externo USB
  EXTERNAL_MIC: {
    sampleRate: 48000,
    numberOfChannels: 1 as const,
    bitRate: 192000,
    extension: '.wav',
  },
};

// ============================================================================
// AUDIO CAPTURE SERVICE
// ============================================================================

class AudioCaptureService {
  private recording: Audio.Recording | null = null;
  private statusCallback: AudioStatusCallback | null = null;
  private startTimestamp: number = 0;
  private isInitialized: boolean = false;
  // FASE C: Variables para tracking
  private currentSessionId: string | null = null;
  private currentAudioId: string | null = null;
  private silentMode: boolean = false;

  /**
   * Inicializa el servicio de audio
   * FASE C: Opción para modo silencioso
   */
  async initialize(options?: { silentMode?: boolean }): Promise<boolean> {
    try {
      this.silentMode = options?.silentMode ?? false;

      // Configurar modo de audio
      // FASE C: Configuración adaptada para modo silencioso
      await Audio.setAudioModeAsync({
        allowsRecordingIOS: true,
        playsInSilentModeIOS: this.silentMode ? false : true,
        staysActiveInBackground: true,
        shouldDuckAndroid: true,
        playThroughEarpieceAndroid: false,
      });

      // Solicitar permisos
      const { status } = await Audio.requestPermissionsAsync();
      if (status !== 'granted') {
        console.error('Audio permission not granted');
        return false;
      }

      this.isInitialized = true;
      console.log(`[AudioCapture] Initialized (silent mode: ${this.silentMode})`);
      return true;
    } catch (error) {
      console.error('Error initializing audio:', error);
      return false;
    }
  }

  /**
   * FASE C: Activa/desactiva el modo silencioso
   * Útil para evitar sonidos de interfaz durante la captura
   */
  async setSilentMode(enabled: boolean): Promise<boolean> {
    try {
      this.silentMode = enabled;
      
      await Audio.setAudioModeAsync({
        allowsRecordingIOS: true,
        playsInSilentModeIOS: !enabled,
        staysActiveInBackground: true,
        shouldDuckAndroid: enabled,
        playThroughEarpieceAndroid: false,
      });

      console.log(`[AudioCapture] Silent mode ${enabled ? 'enabled' : 'disabled'}`);
      return true;
    } catch (error) {
      console.error('[AudioCapture] Error setting silent mode:', error);
      return false;
    }
  }

  /**
   * FASE C: Verifica si el modo silencioso está activo
   */
  isSilentModeEnabled(): boolean {
    return this.silentMode;
  }

  /**
   * Verifica si hay micrófono externo disponible
   * Nota: Expo no tiene API directa para esto, se usa heurística
   */
  async checkExternalMicrophone(): Promise<boolean> {
    // En producción, esto podría verificar dispositivos de entrada
    // Por ahora, asumimos que si hay permiso de audio, está disponible
    try {
      const { status } = await Audio.getPermissionsAsync();
      return status === 'granted';
    } catch (error) {
      return false;
    }
  }

  /**
   * Inicia grabación de audio
   * FASE C: Opción de sessionId para tracking en historial
   */
  async startRecording(
    config: AudioCaptureConfig = AUDIO_CONFIGS.HIGH_QUALITY,
    onStatusUpdate?: AudioStatusCallback,
    sessionId?: string
  ): Promise<boolean> {
    if (!this.isInitialized) {
      const initialized = await this.initialize({ silentMode: this.silentMode });
      if (!initialized) return false;
    }

    if (this.recording) {
      console.warn('Recording already in progress');
      return false;
    }

    try {
      this.statusCallback = onStatusUpdate || null;
      this.startTimestamp = Date.now();
      
      // FASE C: Guardar IDs para tracking
      this.currentSessionId = sessionId || `session_${this.startTimestamp}`;
      this.currentAudioId = `audio_${this.currentSessionId}_${this.startTimestamp}`;

      // Crear nueva grabación
      const recording = new Audio.Recording();
      
      // Configurar opciones de grabación
      await recording.prepareToRecordAsync({
        android: {
          extension: config.extension,
          outputFormat: config.extension === '.wav' 
            ? Audio.AndroidOutputFormat.DEFAULT 
            : Audio.AndroidOutputFormat.MPEG_4,
          audioEncoder: config.extension === '.wav'
            ? Audio.AndroidAudioEncoder.DEFAULT
            : Audio.AndroidAudioEncoder.AAC,
          sampleRate: config.sampleRate,
          numberOfChannels: config.numberOfChannels,
          bitRate: config.bitRate,
        },
        ios: {
          extension: config.extension,
          audioQuality: Audio.IOSAudioQuality.MAX,
          sampleRate: config.sampleRate,
          numberOfChannels: config.numberOfChannels,
          bitRate: config.bitRate,
          linearPCMBitDepth: 16,
          linearPCMIsBigEndian: false,
          linearPCMIsFloat: false,
        },
        web: {
          mimeType: config.extension === '.wav' ? 'audio/wav' : 'audio/mp4',
          bitsPerSecond: config.bitRate,
        },
      });

      // Configurar callback de estado
      recording.setOnRecordingStatusUpdate((status) => {
        if (this.statusCallback && status.isRecording) {
          this.statusCallback({
            isRecording: status.isRecording,
            durationMillis: status.durationMillis,
            metering: status.metering,
          });
        }
      });

      // Iniciar grabación con metering activado
      await recording.startAsync();
      this.recording = recording;

      // FASE C: Registrar en historial
      if (this.currentAudioId && this.currentSessionId) {
        await historyService.addAudio(
          this.currentAudioId,
          this.currentSessionId,
          'capturing'
        );
      }

      console.log(`[AudioCapture] Recording started: ${this.currentAudioId}`);
      console.log(`[AudioCapture] Config: ${config.sampleRate}Hz, ${config.numberOfChannels}ch, ${config.extension}`);
      return true;
    } catch (error) {
      console.error('Error starting audio recording:', error);
      this.recording = null;
      this.currentSessionId = null;
      this.currentAudioId = null;
      return false;
    }
  }

  /**
   * Detiene la grabación y devuelve resultado
   * FASE C: Actualiza historial con resultado
   */
  async stopRecording(): Promise<AudioCaptureResult | null> {
    if (!this.recording) {
      console.warn('No recording in progress');
      return null;
    }

    const audioId = this.currentAudioId;
    const sessionId = this.currentSessionId;

    try {
      // Detener grabación
      const status = await this.recording.stopAndUnloadAsync();
      const uri = this.recording.getURI();

      if (!uri) {
        throw new Error('No URI returned from recording');
      }

      // Obtener info del archivo
      const fileInfo = await FileSystem.getInfoAsync(uri, { size: true });
      const fileSize = (fileInfo as any).size || 0;
      
      const result: AudioCaptureResult = {
        uri,
        duration: status.durationMillis,
        fileSize,
        format: uri.split('.').pop() || 'wav',
        timestamp: this.startTimestamp,
      };

      console.log(`[AudioCapture] Recording stopped: ${audioId}`);
      console.log(`[AudioCapture] Duration: ${status.durationMillis}ms, Size: ${Math.round(fileSize/1024)}KB`);
      
      // FASE C: Actualizar historial con tamaño y duración
      if (audioId && sessionId) {
        await historyService.updateItem(audioId, {
          status: 'pending',
          fileSizeKB: Math.round(fileSize / 1024),
          duration: status.durationMillis,
        });
      }
      
      // Limpiar
      this.recording = null;
      this.statusCallback = null;
      this.currentAudioId = null;
      this.currentSessionId = null;

      return result;
    } catch (error) {
      console.error('Error stopping audio recording:', error);
      
      // FASE C: Marcar como fallido en historial
      if (audioId) {
        await historyService.markAsFailed(audioId, error instanceof Error ? error.message : 'Stop error');
      }
      
      this.recording = null;
      this.currentAudioId = null;
      this.currentSessionId = null;
      return null;
    }
  }

  /**
   * Pausa la grabación (solo algunos dispositivos lo soportan)
   */
  async pauseRecording(): Promise<boolean> {
    if (!this.recording) return false;

    try {
      await this.recording.pauseAsync();
      return true;
    } catch (error) {
      console.error('Error pausing recording:', error);
      return false;
    }
  }

  /**
   * Reanuda la grabación
   */
  async resumeRecording(): Promise<boolean> {
    if (!this.recording) return false;

    try {
      await this.recording.startAsync();
      return true;
    } catch (error) {
      console.error('Error resuming recording:', error);
      return false;
    }
  }

  /**
   * Cancela la grabación sin guardar
   */
  async cancelRecording(): Promise<void> {
    if (!this.recording) return;

    try {
      await this.recording.stopAndUnloadAsync();
      const uri = this.recording.getURI();
      
      // Eliminar archivo temporal
      if (uri) {
        await FileSystem.deleteAsync(uri, { idempotent: true });
      }
    } catch (error) {
      console.error('Error canceling recording:', error);
    } finally {
      this.recording = null;
      this.statusCallback = null;
    }
  }

  /**
   * Obtiene el estado actual de la grabación
   */
  async getStatus(): Promise<AudioCaptureStatus | null> {
    if (!this.recording) return null;

    try {
      const status = await this.recording.getStatusAsync();
      return {
        isRecording: status.isRecording,
        durationMillis: status.durationMillis,
        metering: status.metering,
      };
    } catch (error) {
      return null;
    }
  }

  /**
   * Verifica si hay una grabación en progreso
   */
  isRecordingActive(): boolean {
    return this.recording !== null;
  }

  /**
   * Calcula el nivel de audio normalizado (0-100)
   */
  static normalizeMetering(metering: number | undefined): number {
    if (metering === undefined) return 0;
    // metering está en dB (-160 a 0)
    // Normalizar a 0-100
    const normalized = Math.max(0, Math.min(100, (metering + 160) / 1.6));
    return Math.round(normalized);
  }
}

// ============================================================================
// SINGLETON EXPORT
// ============================================================================

export const audioCapture = new AudioCaptureService();
export default AudioCaptureService;

