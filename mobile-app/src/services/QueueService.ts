/**
 * QueueService - Sistema de Cola Robusto
 * 
 * Adaptado de FrameCaptureApp_codigo para MicIA Multimodal.
 * Maneja cola local de items pendientes (frames y audio) para reintentarlos después.
 * 
 * Características:
 * - Máximo 3 reintentos por item
 * - Backoff exponencial
 * - Persistencia en AsyncStorage
 * - Estadísticas de cola
 * - Soporte para frames y audio
 */

import AsyncStorage from '@react-native-async-storage/async-storage';
import * as FileSystem from 'expo-file-system';
import NetInfo from '@react-native-community/netinfo';

// ============================================================================
// TYPES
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
  timestamp: number;          // Timestamp del item
  createdAt: string;          // ISO 8601 - cuando se agregó a la cola
  status: QueueItemStatus;
  retryCount: number;
  maxRetries: number;
  nextRetryDelay: number;     // Delay en ms para próximo reintento
  lastRetryAt: string | null; // ISO 8601 - último intento
  error?: string;             // Último error
  metadata?: Record<string, any>; // Metadata adicional
}

export interface QueueStats {
  total: number;
  pending: number;
  uploading: number;
  uploaded: number;
  failed: number;
  totalSizeBytes: number;
}

export interface ProcessResult {
  success: number;
  failed: number;
  skipped: number;
}

// ============================================================================
// CONSTANTS
// ============================================================================

const STORAGE_KEYS = {
  QUEUE_ITEMS: '@micia/queue_items_v1',
  QUEUE_STATS: '@micia/queue_stats_v1',
};

const QUEUE_CONFIG = {
  maxRetries: 3,              // Máximo de reintentos
  initialDelay: 2000,         // 2 segundos inicial
  maxDelay: 300000,           // 5 minutos máximo
  backoffMultiplier: 2,       // Duplicar delay en cada reintento
  processInterval: 30000,     // Verificar cola cada 30 segundos
};

// ============================================================================
// QUEUE SERVICE CLASS
// ============================================================================

class QueueService {
  private items: QueueItem[] = [];
  private isProcessing: boolean = false;
  private processTimer: NodeJS.Timeout | null = null;
  private networkListener: (() => void) | null = null;
  private onQueueChangeCallback: ((stats: QueueStats) => void) | null = null;

  constructor() {
    this.initialize();
  }

  /**
   * Inicializa el servicio
   */
  private async initialize(): Promise<void> {
    await this.loadQueue();
    this.setupNetworkListener();
    this.startProcessTimer();
  }

  /**
   * Carga la cola desde AsyncStorage
   */
  private async loadQueue(): Promise<void> {
    try {
      const data = await AsyncStorage.getItem(STORAGE_KEYS.QUEUE_ITEMS);
      if (data) {
        this.items = JSON.parse(data);
        console.log(`[QueueService] Loaded ${this.items.length} items from storage`);
      }
    } catch (error) {
      console.error('[QueueService] Error loading queue:', error);
      this.items = [];
    }
  }

  /**
   * Guarda la cola en AsyncStorage
   */
  private async saveQueue(): Promise<void> {
    try {
      await AsyncStorage.setItem(
        STORAGE_KEYS.QUEUE_ITEMS,
        JSON.stringify(this.items)
      );
      
      // Notificar cambio
      if (this.onQueueChangeCallback) {
        this.onQueueChangeCallback(this.getStats());
      }
    } catch (error) {
      console.error('[QueueService] Error saving queue:', error);
    }
  }

  /**
   * Configura listener de red
   */
  private setupNetworkListener(): void {
    this.networkListener = NetInfo.addEventListener((state) => {
      if (state.isConnected && state.isInternetReachable) {
        console.log('[QueueService] Network connected, processing queue...');
        this.processQueue();
      }
    });
  }

  /**
   * Inicia timer para procesar cola periódicamente
   */
  private startProcessTimer(): void {
    this.processTimer = setInterval(() => {
      this.processQueue();
    }, QUEUE_CONFIG.processInterval);
  }

  // ==========================================================================
  // PUBLIC API - Agregar Items
  // ==========================================================================

  /**
   * Agrega un frame a la cola de pendientes
   */
  async addFrame(
    localUri: string,
    sessionId: string,
    timestamp: number,
    metadata?: Record<string, any>
  ): Promise<QueueItem> {
    return this.addItem('frame', localUri, sessionId, timestamp, metadata);
  }

  /**
   * Agrega un audio a la cola de pendientes
   */
  async addAudio(
    localUri: string,
    sessionId: string,
    timestamp: number,
    metadata?: Record<string, any>
  ): Promise<QueueItem> {
    return this.addItem('audio', localUri, sessionId, timestamp, metadata);
  }

  /**
   * Agrega una sesión completa a la cola
   */
  async addSession(
    sessionId: string,
    localUri: string,
    timestamp: number,
    metadata?: Record<string, any>
  ): Promise<QueueItem> {
    return this.addItem('session', localUri, sessionId, timestamp, metadata);
  }

  /**
   * Método genérico para agregar items
   */
  private async addItem(
    type: QueueItemType,
    localUri: string,
    sessionId: string,
    timestamp: number,
    metadata?: Record<string, any>
  ): Promise<QueueItem> {
    const id = `${type}_${sessionId}_${timestamp}_${Date.now()}`;

    const item: QueueItem = {
      id,
      type,
      localUri,
      sessionId,
      timestamp,
      createdAt: new Date().toISOString(),
      status: 'pending',
      retryCount: 0,
      maxRetries: QUEUE_CONFIG.maxRetries,
      nextRetryDelay: QUEUE_CONFIG.initialDelay,
      lastRetryAt: null,
      metadata,
    };

    // Evitar duplicados
    const existingIndex = this.items.findIndex(
      (i) => i.localUri === localUri && i.sessionId === sessionId
    );

    if (existingIndex >= 0) {
      // Actualizar existente
      this.items[existingIndex] = item;
      console.log(`[QueueService] Updated existing item: ${id}`);
    } else {
      // Agregar nuevo
      this.items.push(item);
      console.log(`[QueueService] Added new item: ${id}`);
    }

    await this.saveQueue();
    return item;
  }

  // ==========================================================================
  // PUBLIC API - Procesar Cola
  // ==========================================================================

  /**
   * Procesa todos los items pendientes
   */
  async processQueue(
    uploadFn?: (item: QueueItem) => Promise<boolean>
  ): Promise<ProcessResult> {
    if (this.isProcessing) {
      console.log('[QueueService] Already processing, skipping...');
      return { success: 0, failed: 0, skipped: this.getPendingCount() };
    }

    // Verificar conexión
    const netInfo = await NetInfo.fetch();
    if (!netInfo.isConnected || !netInfo.isInternetReachable) {
      console.log('[QueueService] No network, skipping process');
      return { success: 0, failed: 0, skipped: this.getPendingCount() };
    }

    this.isProcessing = true;
    const result: ProcessResult = { success: 0, failed: 0, skipped: 0 };
    const now = Date.now();

    console.log(`[QueueService] Processing ${this.items.length} items...`);

    for (const item of [...this.items]) {
      // Solo procesar pendientes
      if (item.status !== 'pending') {
        continue;
      }

      // Verificar si es momento de reintentar
      if (item.lastRetryAt) {
        const lastRetryTime = new Date(item.lastRetryAt).getTime();
        if (now - lastRetryTime < item.nextRetryDelay) {
          result.skipped++;
          continue;
        }
      }

      // Verificar que el archivo existe
      const fileExists = await this.fileExists(item.localUri);
      if (!fileExists) {
        console.log(`[QueueService] File not found: ${item.localUri}, removing from queue`);
        await this.removeItem(item.id);
        result.failed++;
        continue;
      }

      // Marcar como uploading
      item.status = 'uploading';
      await this.saveQueue();

      try {
        // Intentar upload
        if (uploadFn) {
          const success = await uploadFn(item);
          if (success) {
            await this.markAsUploaded(item.id);
            result.success++;
          } else {
            throw new Error('Upload function returned false');
          }
        } else {
          // Sin función de upload, simular éxito (para testing)
          await this.markAsUploaded(item.id);
          result.success++;
        }
      } catch (error: any) {
        console.error(`[QueueService] Upload failed for ${item.id}:`, error.message);
        
        // Incrementar retry count
        item.retryCount++;
        item.lastRetryAt = new Date().toISOString();
        item.nextRetryDelay = Math.min(
          item.nextRetryDelay * QUEUE_CONFIG.backoffMultiplier,
          QUEUE_CONFIG.maxDelay
        );
        item.error = error.message || 'Unknown error';

        // Verificar si alcanzó máximo de reintentos
        if (item.retryCount >= item.maxRetries) {
          console.log(`[QueueService] Item ${item.id} reached max retries, marking as failed`);
          item.status = 'failed';
          result.failed++;
        } else {
          item.status = 'pending';
          console.log(
            `[QueueService] Item ${item.id} will retry in ${item.nextRetryDelay / 1000}s ` +
            `(${item.retryCount}/${item.maxRetries})`
          );
        }

        await this.saveQueue();
      }
    }

    this.isProcessing = false;
    console.log(`[QueueService] Process complete: ${result.success} success, ${result.failed} failed, ${result.skipped} skipped`);
    
    return result;
  }

  // ==========================================================================
  // PUBLIC API - Gestión de Items
  // ==========================================================================

  /**
   * Marca un item como subido exitosamente
   */
  async markAsUploaded(itemId: string): Promise<void> {
    const item = this.items.find((i) => i.id === itemId);
    if (item) {
      item.status = 'uploaded';
      item.error = undefined;
      await this.saveQueue();

      // Eliminar archivo local después de subida exitosa
      try {
        await FileSystem.deleteAsync(item.localUri, { idempotent: true });
        console.log(`[QueueService] Deleted local file: ${item.localUri}`);
      } catch (error) {
        console.log(`[QueueService] Could not delete file: ${item.localUri}`);
      }
    }
  }

  /**
   * Marca un item como fallido
   */
  async markAsFailed(itemId: string, error?: string): Promise<void> {
    const item = this.items.find((i) => i.id === itemId);
    if (item) {
      item.status = 'failed';
      item.error = error;
      await this.saveQueue();
    }
  }

  /**
   * Remueve un item de la cola
   */
  async removeItem(itemId: string): Promise<void> {
    const index = this.items.findIndex((i) => i.id === itemId);
    if (index >= 0) {
      const item = this.items[index];
      
      // Eliminar archivo local
      try {
        await FileSystem.deleteAsync(item.localUri, { idempotent: true });
      } catch (error) {
        // Ignorar error si archivo no existe
      }

      this.items.splice(index, 1);
      await this.saveQueue();
      console.log(`[QueueService] Removed item: ${itemId}`);
    }
  }

  /**
   * Resetea un item fallido para reintentarlo
   */
  async retryItem(itemId: string): Promise<void> {
    const item = this.items.find((i) => i.id === itemId);
    if (item && item.status === 'failed') {
      item.status = 'pending';
      item.retryCount = 0;
      item.nextRetryDelay = QUEUE_CONFIG.initialDelay;
      item.lastRetryAt = null;
      item.error = undefined;
      await this.saveQueue();
      console.log(`[QueueService] Reset item for retry: ${itemId}`);
    }
  }

  /**
   * Cancela un item pendiente
   */
  async cancelItem(itemId: string): Promise<void> {
    const item = this.items.find((i) => i.id === itemId);
    if (item && (item.status === 'pending' || item.status === 'failed')) {
      item.status = 'cancelled';
      await this.saveQueue();
      console.log(`[QueueService] Cancelled item: ${itemId}`);
    }
  }

  // ==========================================================================
  // PUBLIC API - Consultas
  // ==========================================================================

  /**
   * Obtiene todos los items de la cola
   */
  getItems(): QueueItem[] {
    return [...this.items];
  }

  /**
   * Obtiene items por sesión
   */
  getItemsBySession(sessionId: string): QueueItem[] {
    return this.items.filter((i) => i.sessionId === sessionId);
  }

  /**
   * Obtiene items por tipo
   */
  getItemsByType(type: QueueItemType): QueueItem[] {
    return this.items.filter((i) => i.type === type);
  }

  /**
   * Obtiene items por estado
   */
  getItemsByStatus(status: QueueItemStatus): QueueItem[] {
    return this.items.filter((i) => i.status === status);
  }

  /**
   * Obtiene items pendientes
   */
  getPendingItems(): QueueItem[] {
    return this.items.filter((i) => i.status === 'pending');
  }

  /**
   * Obtiene cantidad de pendientes
   */
  getPendingCount(): number {
    return this.items.filter((i) => i.status === 'pending').length;
  }

  /**
   * Obtiene estadísticas de la cola
   */
  getStats(): QueueStats {
    const stats: QueueStats = {
      total: this.items.length,
      pending: 0,
      uploading: 0,
      uploaded: 0,
      failed: 0,
      totalSizeBytes: 0,
    };

    for (const item of this.items) {
      switch (item.status) {
        case 'pending':
          stats.pending++;
          break;
        case 'uploading':
          stats.uploading++;
          break;
        case 'uploaded':
          stats.uploaded++;
          break;
        case 'failed':
          stats.failed++;
          break;
      }

      // Sumar tamaño si está en metadata
      if (item.metadata?.fileSize) {
        stats.totalSizeBytes += item.metadata.fileSize;
      }
    }

    return stats;
  }

  // ==========================================================================
  // PUBLIC API - Limpieza
  // ==========================================================================

  /**
   * Limpia items subidos exitosamente
   */
  async clearUploaded(): Promise<number> {
    const uploadedItems = this.items.filter((i) => i.status === 'uploaded');
    const count = uploadedItems.length;

    this.items = this.items.filter((i) => i.status !== 'uploaded');
    await this.saveQueue();

    console.log(`[QueueService] Cleared ${count} uploaded items`);
    return count;
  }

  /**
   * Limpia items fallidos
   */
  async clearFailed(): Promise<number> {
    const failedItems = this.items.filter((i) => i.status === 'failed');
    
    // Eliminar archivos locales
    for (const item of failedItems) {
      try {
        await FileSystem.deleteAsync(item.localUri, { idempotent: true });
      } catch (error) {
        // Ignorar
      }
    }

    const count = failedItems.length;
    this.items = this.items.filter((i) => i.status !== 'failed');
    await this.saveQueue();

    console.log(`[QueueService] Cleared ${count} failed items`);
    return count;
  }

  /**
   * Limpia toda la cola
   */
  async clearAll(): Promise<number> {
    // Eliminar todos los archivos locales
    for (const item of this.items) {
      try {
        await FileSystem.deleteAsync(item.localUri, { idempotent: true });
      } catch (error) {
        // Ignorar
      }
    }

    const count = this.items.length;
    this.items = [];
    await this.saveQueue();

    console.log(`[QueueService] Cleared all ${count} items`);
    return count;
  }

  /**
   * Limpia items antiguos (más de X días)
   */
  async clearOldItems(maxAgeDays: number = 7): Promise<number> {
    const maxAgeMs = maxAgeDays * 24 * 60 * 60 * 1000;
    const now = Date.now();
    let count = 0;

    const itemsToRemove = this.items.filter((item) => {
      const itemAge = now - new Date(item.createdAt).getTime();
      return itemAge > maxAgeMs;
    });

    for (const item of itemsToRemove) {
      try {
        await FileSystem.deleteAsync(item.localUri, { idempotent: true });
      } catch (error) {
        // Ignorar
      }
      count++;
    }

    this.items = this.items.filter((item) => {
      const itemAge = now - new Date(item.createdAt).getTime();
      return itemAge <= maxAgeMs;
    });

    await this.saveQueue();
    console.log(`[QueueService] Cleared ${count} old items (>${maxAgeDays} days)`);
    return count;
  }

  // ==========================================================================
  // PUBLIC API - Callbacks y Lifecycle
  // ==========================================================================

  /**
   * Registra callback para cambios en la cola
   */
  onQueueChange(callback: (stats: QueueStats) => void): void {
    this.onQueueChangeCallback = callback;
  }

  /**
   * Fuerza el procesamiento de la cola
   */
  async forceProcess(
    uploadFn?: (item: QueueItem) => Promise<boolean>
  ): Promise<ProcessResult> {
    this.isProcessing = false; // Reset flag
    return this.processQueue(uploadFn);
  }

  /**
   * Destructor - limpia recursos
   */
  destroy(): void {
    if (this.networkListener) {
      this.networkListener();
      this.networkListener = null;
    }

    if (this.processTimer) {
      clearInterval(this.processTimer);
      this.processTimer = null;
    }

    this.onQueueChangeCallback = null;
    console.log('[QueueService] Destroyed');
  }

  // ==========================================================================
  // PRIVATE HELPERS
  // ==========================================================================

  /**
   * Verifica si un archivo existe
   */
  private async fileExists(uri: string): Promise<boolean> {
    try {
      const info = await FileSystem.getInfoAsync(uri);
      return info.exists;
    } catch (error) {
      return false;
    }
  }
}

// ============================================================================
// SINGLETON EXPORT
// ============================================================================

export const queueService = new QueueService();
export default queueService;
