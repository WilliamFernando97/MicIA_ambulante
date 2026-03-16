/**
 * Upload Service (ACTUALIZADO segun reunion)
 * 
 * Servicio para subir sesiones al servidor.
 * CAMBIOS IMPORTANTES:
 * - Ahora sube FRAMES + AUDIO separados (no video MP4)
 * - Implementa retry con backoff exponencial
 * - Cola offline mejorada con persistencia
 * - Keep-alive connection
 * 
 * FASE C: Integración con QueueService y HistoryService
 */

import * as FileSystem from 'expo-file-system';
import NetInfo from '@react-native-community/netinfo';
import AsyncStorage from '@react-native-async-storage/async-storage';
import apiClient from './api';
import { storage } from '../utils/storage';
import { UploadProgress, Location } from '../types';
import { queueService, QueueItem } from './QueueService';
import { historyService } from './HistoryService';

// ============================================================================
// TYPES
// ============================================================================

export interface FrameData {
  path: string;
  timestamp: number;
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

interface PendingUpload {
  id: string;
  params: SessionUploadParams;
  timestamp: string;
  retryCount: number;
  lastRetry: string | null;
  nextRetryDelay: number;  // Delay en ms para proximo reintento
}

interface UploadQueueStatus {
  pending: number;
  uploading: boolean;
  lastError: string | null;
}

// ============================================================================
// CONSTANTS
// ============================================================================

const STORAGE_KEYS = {
  PENDING_UPLOADS: '@micia/pending_uploads_v2',
  UPLOAD_QUEUE_STATUS: '@micia/upload_queue_status',
};

const RETRY_CONFIG = {
  maxRetries: 5,
  initialDelay: 1000,       // 1 segundo
  maxDelay: 300000,         // 5 minutos maximo
  backoffMultiplier: 2,     // Duplicar delay en cada reintento
};

const UPLOAD_CONFIG = {
  chunkSize: 5,             // Subir 5 frames a la vez
  timeout: 300000,          // 5 minutos timeout
  frameUploadTimeout: 30000, // 30 segundos por frame
};

// ============================================================================
// UPLOAD SERVICE
// ============================================================================

class UploadService {
  private isUploading: boolean = false;
  private uploadQueue: PendingUpload[] = [];
  private networkListener: (() => void) | null = null;

  constructor() {
    this.initializeNetworkListener();
    this.loadPendingUploads();
  }

  /**
   * Inicializa el listener de conexion de red
   */
  private initializeNetworkListener(): void {
    this.networkListener = NetInfo.addEventListener((state) => {
      if (state.isConnected && state.isInternetReachable) {
        console.log('Network connected, retrying pending uploads...');
        this.retryPendingUploads();
      }
    });
  }

  /**
   * Carga uploads pendientes de storage
   */
  private async loadPendingUploads(): Promise<void> {
    try {
      const data = await AsyncStorage.getItem(STORAGE_KEYS.PENDING_UPLOADS);
      if (data) {
        this.uploadQueue = JSON.parse(data);
        console.log(`Loaded ${this.uploadQueue.length} pending uploads`);
      }
    } catch (error) {
      console.error('Error loading pending uploads:', error);
    }
  }

  /**
   * Guarda uploads pendientes en storage
   */
  private async savePendingUploads(): Promise<void> {
    try {
      await AsyncStorage.setItem(
        STORAGE_KEYS.PENDING_UPLOADS,
        JSON.stringify(this.uploadQueue)
      );
    } catch (error) {
      console.error('Error saving pending uploads:', error);
    }
  }

  /**
   * Sube una sesion completa (frames + audio)
   * FASE C: Integrado con HistoryService para tracking
   */
  async uploadSession(
    params: SessionUploadParams,
    onProgress?: (progress: UploadProgress) => void
  ): Promise<SessionUploadResponse> {
    // FASE C: Registrar sesión en historial como "uploading"
    await historyService.addSession(params.sessionId, 'uploading');

    // Verificar conexion
    const netInfo = await NetInfo.fetch();
    if (!netInfo.isConnected || !netInfo.isInternetReachable) {
      console.log('No network, queueing upload for later');
      await this.queueUpload(params);
      
      // FASE C: Marcar como pendiente en historial
      await historyService.updateStatus(params.sessionId, 'pending');
      
      throw new Error('Sin conexion. La sesion se subira cuando haya conexion.');
    }

    try {
      // Validar archivos
      await this.validateFiles(params);

      // Obtener token
      const token = await storage.getAccessToken();
      if (!token) {
        throw new Error('Not authenticated');
      }

      // Subir frames en chunks
      const framesUploaded = await this.uploadFramesInChunks(
        params,
        token,
        onProgress
      );

      // Subir audio si existe
      let audioUploaded = false;
      if (params.audioUri) {
        audioUploaded = await this.uploadAudio(params, token);
      }

      // Finalizar sesion
      const response = await this.finalizeSession(params, token);

      // FASE C: Marcar como subida exitosa en historial
      await historyService.markAsUploaded(
        params.sessionId,
        `sessions/${params.sessionId}`
      );

      return {
        ...response,
        frames_received: framesUploaded,
        audio_received: audioUploaded,
      };

    } catch (error: any) {
      console.error('Upload error:', error);
      
      // Si es error de red, guardar para reintentar despues
      if (this.isNetworkError(error)) {
        await this.queueUpload(params);
        
        // FASE C: Marcar como pendiente
        await historyService.updateStatus(params.sessionId, 'pending');
        
        throw new Error('Sin conexion. La sesion se subira cuando haya conexion.');
      }

      // FASE C: Marcar como fallido en historial
      await historyService.markAsFailed(params.sessionId, error.message || 'Upload error');

      throw error;
    }
  }

  /**
   * Valida que los archivos existan
   */
  private async validateFiles(params: SessionUploadParams): Promise<void> {
    // Verificar que el directorio de frames exista
    const dirInfo = await FileSystem.getInfoAsync(params.framesDirectory);
    if (!dirInfo.exists) {
      throw new Error('Frames directory not found');
    }

    // Verificar audio si existe
    if (params.audioUri) {
      const audioInfo = await FileSystem.getInfoAsync(params.audioUri);
      if (!audioInfo.exists) {
        throw new Error('Audio file not found');
      }
    }
  }

  /**
   * Sube frames en chunks
   */
  private async uploadFramesInChunks(
    params: SessionUploadParams,
    token: string,
    onProgress?: (progress: UploadProgress) => void
  ): Promise<number> {
    const { frames, sessionId } = params;
    let uploadedCount = 0;

    // Dividir frames en chunks
    for (let i = 0; i < frames.length; i += UPLOAD_CONFIG.chunkSize) {
      const chunk = frames.slice(i, i + UPLOAD_CONFIG.chunkSize);
      
      // Crear FormData para este chunk
      const formData = new FormData();
      formData.append('session_id', sessionId);
      formData.append('chunk_index', Math.floor(i / UPLOAD_CONFIG.chunkSize).toString());
      formData.append('total_frames', frames.length.toString());

      // Agregar frames del chunk
      for (let j = 0; j < chunk.length; j++) {
        const frame = chunk[j];
        const filename = frame.path.split('/').pop() || `frame_${i + j}.jpg`;
        
        formData.append(`frames`, {
          uri: frame.path,
          name: filename,
          type: 'image/jpeg',
        } as any);
        
        formData.append(`timestamps`, frame.timestamp.toString());
      }

      // Subir chunk
      await apiClient.getClient().post(
        '/api/sessions/upload/frames',
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
            Authorization: `Bearer ${token}`,
          },
          timeout: UPLOAD_CONFIG.frameUploadTimeout * chunk.length,
        }
      );

      uploadedCount += chunk.length;

      // Reportar progreso
      if (onProgress) {
        onProgress({
          loaded: uploadedCount,
          total: frames.length,
          percentage: Math.round((uploadedCount / frames.length) * 100),
        });
      }
    }

    return uploadedCount;
  }

  /**
   * Sube el archivo de audio
   */
  private async uploadAudio(
    params: SessionUploadParams,
    token: string
  ): Promise<boolean> {
    if (!params.audioUri) return false;

    const formData = new FormData();
    formData.append('session_id', params.sessionId);
    
    const audioFilename = params.audioUri.split('/').pop() || 'audio.wav';
    formData.append('audio_file', {
      uri: params.audioUri,
      name: audioFilename,
      type: 'audio/wav',
    } as any);
    
    formData.append('sync_timestamp', params.syncTimestamp.toString());
    formData.append('duration', params.duration.toString());

    await apiClient.getClient().post(
      '/api/sessions/upload/audio',
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
          Authorization: `Bearer ${token}`,
        },
        timeout: UPLOAD_CONFIG.timeout,
      }
    );

    return true;
  }

  /**
   * Finaliza la sesion (notifica que todo fue subido)
   */
  private async finalizeSession(
    params: SessionUploadParams,
    token: string
  ): Promise<SessionUploadResponse> {
    const response = await apiClient.getClient().post<SessionUploadResponse>(
      '/api/sessions/finalize',
      {
        session_id: params.sessionId,
        session_type: params.sessionType,
        location_id: params.locationId,
        location_name: params.locationName,
        sync_timestamp: params.syncTimestamp,
        duration: params.duration,
        total_frames: params.totalFrames,
        total_size_bytes: params.totalSizeBytes,
        gps: params.location ? {
          latitude: params.location.latitude,
          longitude: params.location.longitude,
        } : null,
      },
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      }
    );

    return response.data;
  }

  /**
   * Agrega upload a la cola para reintentar despues
   */
  private async queueUpload(params: SessionUploadParams): Promise<void> {
    const pending: PendingUpload = {
      id: params.sessionId,
      params,
      timestamp: new Date().toISOString(),
      retryCount: 0,
      lastRetry: null,
      nextRetryDelay: RETRY_CONFIG.initialDelay,
    };

    // Evitar duplicados
    const existingIndex = this.uploadQueue.findIndex(u => u.id === params.sessionId);
    if (existingIndex >= 0) {
      this.uploadQueue[existingIndex] = pending;
    } else {
      this.uploadQueue.push(pending);
    }

    await this.savePendingUploads();
    console.log(`Upload queued: ${params.sessionId}`);
  }

  /**
   * Reintenta uploads pendientes con backoff exponencial
   * FASE C: Integrado con HistoryService para tracking
   */
  async retryPendingUploads(): Promise<{ success: number; failed: number }> {
    if (this.isUploading || this.uploadQueue.length === 0) {
      return { success: 0, failed: 0 };
    }

    this.isUploading = true;
    let success = 0;
    let failed = 0;

    const now = Date.now();

    for (const upload of [...this.uploadQueue]) {
      // Verificar si es momento de reintentar
      if (upload.lastRetry) {
        const lastRetryTime = new Date(upload.lastRetry).getTime();
        if (now - lastRetryTime < upload.nextRetryDelay) {
          continue; // Aun no es momento
        }
      }

      try {
        console.log(`Retrying upload: ${upload.id} (attempt ${upload.retryCount + 1})`);
        
        // FASE C: Actualizar historial a "uploading"
        await historyService.updateStatus(upload.id, 'uploading');
        
        await this.uploadSession(upload.params);
        
        // Exito: remover de la cola
        this.uploadQueue = this.uploadQueue.filter(u => u.id !== upload.id);
        await this.savePendingUploads();
        
        // Limpiar archivos temporales
        await this.cleanupSessionFiles(upload.params);
        
        // FASE C: Marcar como subido en historial
        await historyService.markAsUploaded(upload.id, `sessions/${upload.id}`);
        
        success++;
      } catch (error: any) {
        console.error(`Retry failed for ${upload.id}:`, error.message);
        
        // Actualizar contadores de reintento
        upload.retryCount++;
        upload.lastRetry = new Date().toISOString();
        upload.nextRetryDelay = Math.min(
          upload.nextRetryDelay * RETRY_CONFIG.backoffMultiplier,
          RETRY_CONFIG.maxDelay
        );

        // Si alcanzo el maximo de reintentos, abandonar
        if (upload.retryCount >= RETRY_CONFIG.maxRetries) {
          console.error(`Upload ${upload.id} abandoned after ${RETRY_CONFIG.maxRetries} retries`);
          this.uploadQueue = this.uploadQueue.filter(u => u.id !== upload.id);
          
          // FASE C: Marcar como fallido en historial
          await historyService.markAsFailed(
            upload.id,
            `Max retries (${RETRY_CONFIG.maxRetries}) reached: ${error.message}`
          );
          
          failed++;
        } else {
          // FASE C: Marcar como pendiente (para siguiente reintento)
          await historyService.updateStatus(upload.id, 'pending');
        }

        await this.savePendingUploads();
      }
    }

    this.isUploading = false;
    return { success, failed };
  }

  /**
   * Limpia archivos temporales de una sesion
   */
  private async cleanupSessionFiles(params: SessionUploadParams): Promise<void> {
    try {
      // Eliminar directorio de frames
      await FileSystem.deleteAsync(params.framesDirectory, { idempotent: true });
      
      // Eliminar audio si existe
      if (params.audioUri) {
        await FileSystem.deleteAsync(params.audioUri, { idempotent: true });
      }
      
      console.log(`Cleaned up files for session: ${params.sessionId}`);
    } catch (error) {
      console.error('Error cleaning up session files:', error);
    }
  }

  /**
   * Verifica si es un error de red
   */
  private isNetworkError(error: any): boolean {
    return (
      error.message === 'Network Error' ||
      error.code === 'ECONNREFUSED' ||
      error.code === 'ETIMEDOUT' ||
      !error.response
    );
  }

  /**
   * Obtiene estado de la cola de uploads
   */
  getQueueStatus(): UploadQueueStatus {
    return {
      pending: this.uploadQueue.length,
      uploading: this.isUploading,
      lastError: null,
    };
  }

  /**
   * Obtiene lista de uploads pendientes
   */
  getPendingUploads(): PendingUpload[] {
    return [...this.uploadQueue];
  }

  /**
   * Cancela un upload pendiente
   */
  async cancelPendingUpload(sessionId: string): Promise<void> {
    const upload = this.uploadQueue.find(u => u.id === sessionId);
    if (upload) {
      await this.cleanupSessionFiles(upload.params);
      this.uploadQueue = this.uploadQueue.filter(u => u.id !== sessionId);
      await this.savePendingUploads();
    }
  }

  /**
   * Limpia todos los uploads pendientes
   */
  async clearPendingUploads(): Promise<void> {
    for (const upload of this.uploadQueue) {
      await this.cleanupSessionFiles(upload.params);
    }
    this.uploadQueue = [];
    await this.savePendingUploads();
  }

  /**
   * Obtiene cantidad de uploads pendientes
   */
  getPendingCount(): number {
    return this.uploadQueue.length;
  }

  /**
   * Consulta estado de una sesion
   */
  async getSessionStatus(sessionId: string): Promise<{
    status: string;
    progress: number;
    current_stage: string;
    error?: string;
  }> {
    const token = await storage.getAccessToken();
    if (!token) {
      throw new Error('Not authenticated');
    }

    const response = await apiClient.getClient().get<{
      status: string;
      progress: number;
      current_stage: string;
      error?: string;
    }>(
      `/api/sessions/${sessionId}/status`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      }
    );

    return response.data;
  }

  /**
   * Destructor - limpia listeners
   */
  destroy(): void {
    if (this.networkListener) {
      this.networkListener();
      this.networkListener = null;
    }
  }

  /**
   * LEGACY: Método de compatibilidad para upload de video
   * 
   * NOTA: La nueva arquitectura usa frames + audio separados.
   * Este método simula el comportamiento anterior para no romper la UI existente.
   * 
   * @deprecated Usar uploadSession() en su lugar
   */
  async uploadVideo(
    videoUri: string,
    location: Location | null,
    onProgress?: (progress: UploadProgress) => void
  ): Promise<{ success: boolean; message: string }> {
    console.warn('[UploadService] uploadVideo is deprecated. Use uploadSession() instead.');
    
    // Simular progreso
    if (onProgress) {
      onProgress({ loaded: 10, total: 100, percentage: 10 });
    }

    try {
      // Verificar conexión
      const netInfo = await NetInfo.fetch();
      if (!netInfo.isConnected || !netInfo.isInternetReachable) {
        throw new Error('Sin conexión a internet');
      }

      // Obtener token
      const token = await storage.getAccessToken();
      if (!token) {
        throw new Error('No autenticado');
      }

      if (onProgress) {
        onProgress({ loaded: 30, total: 100, percentage: 30 });
      }

      // Crear un sessionId único
      const sessionId = `video-${Date.now()}`;

      // Obtener información del archivo
      const fileInfo = await FileSystem.getInfoAsync(videoUri);
      if (!fileInfo.exists) {
        throw new Error('Archivo de video no encontrado');
      }

      if (onProgress) {
        onProgress({ loaded: 50, total: 100, percentage: 50 });
      }

      // Crear FormData para subir el video directamente
      const formData = new FormData();
      formData.append('session_type', 'bodycam');
      
      if (location) {
        formData.append('gps_latitude', location.latitude.toString());
        formData.append('gps_longitude', location.longitude.toString());
        if (location.accuracy) {
          formData.append('gps_accuracy', location.accuracy.toString());
        }
      }

      // Agregar el archivo de video (el backend espera 'video_file')
      const filename = videoUri.split('/').pop() || 'video.mp4';
      formData.append('video_file', {
        uri: videoUri,
        name: filename,
        type: 'video/mp4',
      } as any);

      if (onProgress) {
        onProgress({ loaded: 70, total: 100, percentage: 70 });
      }

      // Subir al endpoint legacy (si existe) o al nuevo endpoint
      const response = await apiClient.uploadFormData<any>(
        '/api/sessions/upload',
        formData
      );

      if (onProgress) {
        onProgress({ loaded: 100, total: 100, percentage: 100 });
      }

      return {
        success: true,
        message: response.message || 'Video subido correctamente'
      };

    } catch (error: any) {
      console.error('[UploadService] uploadVideo error:', error);
      throw error;
    }
  }
}

// ============================================================================
// SINGLETON EXPORT
// ============================================================================

export const uploadService = new UploadService();
export default uploadService;
