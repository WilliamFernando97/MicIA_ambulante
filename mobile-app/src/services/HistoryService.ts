/**
 * HistoryService - Historial de Capturas
 * 
 * Adaptado de FrameCaptureApp_codigo para MicIA Multimodal.
 * Mantiene un historial de frames y audios capturados con sus estados.
 * 
 * Características:
 * - Historial persistente en AsyncStorage
 * - Filtros por fecha, tipo, estado
 * - Estadísticas agregadas
 * - Límite de 1000 items para no saturar memoria
 */

import AsyncStorage from '@react-native-async-storage/async-storage';

// ============================================================================
// TYPES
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
  id: string;                 // ID único (frameId, audioId, sessionId)
  type: CaptureType;          // Tipo de captura
  sessionId: string;          // ID de la sesión
  timestamp: string;          // ISO 8601 UTC
  fecha: string;              // YYYY-MM-DD (para filtros)
  status: CaptureStatus;      // Estado actual
  fileSizeKB?: number;        // Tamaño en KB
  compressedSizeKB?: number;  // Tamaño comprimido en KB
  duration?: number;          // Duración en ms (para audio)
  error?: string;             // Mensaje de error si falló
  uploadedAt?: string;        // Timestamp de subida exitosa
  s3Path?: string;            // Ruta en S3/MinIO
  metadata?: Record<string, any>; // Metadata adicional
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
  fecha?: string;             // YYYY-MM-DD
  fechaStart?: string;        // YYYY-MM-DD
  fechaEnd?: string;          // YYYY-MM-DD
  type?: CaptureType;
  status?: CaptureStatus;
  sessionId?: string;
  limit?: number;
}

// ============================================================================
// CONSTANTS
// ============================================================================

const STORAGE_KEYS = {
  HISTORY_ITEMS: '@micia/history_items_v1',
};

const MAX_HISTORY_ITEMS = 1000;

// ============================================================================
// HISTORY SERVICE CLASS
// ============================================================================

class HistoryService {
  private items: HistoryItem[] = [];
  private isLoaded: boolean = false;

  constructor() {
    this.loadHistory();
  }

  /**
   * Carga el historial desde AsyncStorage
   */
  private async loadHistory(): Promise<void> {
    try {
      const data = await AsyncStorage.getItem(STORAGE_KEYS.HISTORY_ITEMS);
      if (data) {
        this.items = JSON.parse(data);
        console.log(`[HistoryService] Loaded ${this.items.length} history items`);
      }
      this.isLoaded = true;
    } catch (error) {
      console.error('[HistoryService] Error loading history:', error);
      this.items = [];
      this.isLoaded = true;
    }
  }

  /**
   * Guarda el historial en AsyncStorage
   */
  private async saveHistory(): Promise<void> {
    try {
      await AsyncStorage.setItem(
        STORAGE_KEYS.HISTORY_ITEMS,
        JSON.stringify(this.items)
      );
    } catch (error) {
      console.error('[HistoryService] Error saving history:', error);
    }
  }

  /**
   * Espera a que el historial esté cargado
   */
  private async ensureLoaded(): Promise<void> {
    if (!this.isLoaded) {
      await this.loadHistory();
    }
  }

  // ==========================================================================
  // PUBLIC API - Agregar Items
  // ==========================================================================

  /**
   * Agrega un item al historial
   */
  async addItem(item: Omit<HistoryItem, 'fecha'>): Promise<HistoryItem> {
    await this.ensureLoaded();

    // Extraer fecha del timestamp
    const fecha = item.timestamp.split('T')[0];

    const historyItem: HistoryItem = {
      ...item,
      fecha,
    };

    // Agregar al inicio (más recientes primero)
    this.items.unshift(historyItem);

    // Mantener límite
    if (this.items.length > MAX_HISTORY_ITEMS) {
      this.items = this.items.slice(0, MAX_HISTORY_ITEMS);
    }

    await this.saveHistory();
    console.log(`[HistoryService] Added item: ${item.id}`);

    return historyItem;
  }

  /**
   * Agrega un frame al historial
   */
  async addFrame(
    frameId: string,
    sessionId: string,
    status: CaptureStatus = 'capturing',
    metadata?: Partial<HistoryItem>
  ): Promise<HistoryItem> {
    return this.addItem({
      id: frameId,
      type: 'frame',
      sessionId,
      timestamp: new Date().toISOString(),
      status,
      ...metadata,
    });
  }

  /**
   * Agrega un audio al historial
   */
  async addAudio(
    audioId: string,
    sessionId: string,
    status: CaptureStatus = 'capturing',
    duration?: number,
    metadata?: Partial<HistoryItem>
  ): Promise<HistoryItem> {
    return this.addItem({
      id: audioId,
      type: 'audio',
      sessionId,
      timestamp: new Date().toISOString(),
      status,
      duration,
      ...metadata,
    });
  }

  /**
   * Agrega una sesión al historial
   */
  async addSession(
    sessionId: string,
    status: CaptureStatus = 'capturing',
    metadata?: Partial<HistoryItem>
  ): Promise<HistoryItem> {
    return this.addItem({
      id: sessionId,
      type: 'session',
      sessionId,
      timestamp: new Date().toISOString(),
      status,
      ...metadata,
    });
  }

  // ==========================================================================
  // PUBLIC API - Actualizar Items
  // ==========================================================================

  /**
   * Actualiza un item del historial
   */
  async updateItem(
    id: string,
    updates: Partial<HistoryItem>
  ): Promise<HistoryItem | null> {
    await this.ensureLoaded();

    const index = this.items.findIndex((item) => item.id === id);
    if (index === -1) {
      console.log(`[HistoryService] Item not found: ${id}`);
      return null;
    }

    this.items[index] = {
      ...this.items[index],
      ...updates,
    };

    await this.saveHistory();
    console.log(`[HistoryService] Updated item: ${id}`);

    return this.items[index];
  }

  /**
   * Actualiza el estado de un item
   */
  async updateStatus(
    id: string,
    status: CaptureStatus,
    additionalData?: Partial<HistoryItem>
  ): Promise<HistoryItem | null> {
    return this.updateItem(id, { status, ...additionalData });
  }

  /**
   * Marca un item como subido
   */
  async markAsUploaded(
    id: string,
    s3Path?: string
  ): Promise<HistoryItem | null> {
    return this.updateItem(id, {
      status: 'uploaded',
      uploadedAt: new Date().toISOString(),
      s3Path,
      error: undefined,
    });
  }

  /**
   * Marca un item como fallido
   */
  async markAsFailed(
    id: string,
    error: string
  ): Promise<HistoryItem | null> {
    return this.updateItem(id, {
      status: 'failed',
      error,
    });
  }

  /**
   * Marca un item como pendiente
   */
  async markAsPending(id: string): Promise<HistoryItem | null> {
    return this.updateItem(id, { status: 'pending' });
  }

  // ==========================================================================
  // PUBLIC API - Consultas
  // ==========================================================================

  /**
   * Obtiene todos los items del historial
   */
  async getAll(): Promise<HistoryItem[]> {
    await this.ensureLoaded();
    return [...this.items];
  }

  /**
   * Obtiene items con filtros
   */
  async getFiltered(filter: HistoryFilter): Promise<HistoryItem[]> {
    await this.ensureLoaded();

    let filtered = [...this.items];

    // Filtrar por fecha exacta
    if (filter.fecha) {
      filtered = filtered.filter((item) => item.fecha === filter.fecha);
    }

    // Filtrar por rango de fechas
    if (filter.fechaStart) {
      filtered = filtered.filter((item) => item.fecha >= filter.fechaStart!);
    }
    if (filter.fechaEnd) {
      filtered = filtered.filter((item) => item.fecha <= filter.fechaEnd!);
    }

    // Filtrar por tipo
    if (filter.type) {
      filtered = filtered.filter((item) => item.type === filter.type);
    }

    // Filtrar por estado
    if (filter.status) {
      filtered = filtered.filter((item) => item.status === filter.status);
    }

    // Filtrar por sesión
    if (filter.sessionId) {
      filtered = filtered.filter((item) => item.sessionId === filter.sessionId);
    }

    // Aplicar límite
    if (filter.limit && filter.limit > 0) {
      filtered = filtered.slice(0, filter.limit);
    }

    return filtered;
  }

  /**
   * Obtiene items de hoy
   */
  async getToday(): Promise<HistoryItem[]> {
    const today = new Date().toISOString().split('T')[0];
    return this.getFiltered({ fecha: today });
  }

  /**
   * Obtiene items de esta semana
   */
  async getThisWeek(): Promise<HistoryItem[]> {
    const now = new Date();
    const weekStart = new Date(now);
    weekStart.setDate(now.getDate() - now.getDay());
    
    return this.getFiltered({
      fechaStart: weekStart.toISOString().split('T')[0],
    });
  }

  /**
   * Obtiene un item por ID
   */
  async getById(id: string): Promise<HistoryItem | null> {
    await this.ensureLoaded();
    return this.items.find((item) => item.id === id) || null;
  }

  /**
   * Obtiene items por sesión
   */
  async getBySession(sessionId: string): Promise<HistoryItem[]> {
    return this.getFiltered({ sessionId });
  }

  // ==========================================================================
  // PUBLIC API - Estadísticas
  // ==========================================================================

  /**
   * Obtiene estadísticas del historial
   */
  async getStats(filter?: HistoryFilter): Promise<HistoryStats> {
    const items = filter ? await this.getFiltered(filter) : await this.getAll();

    const stats: HistoryStats = {
      total: items.length,
      byStatus: {
        capturing: 0,
        compressing: 0,
        uploading: 0,
        uploaded: 0,
        pending: 0,
        failed: 0,
      },
      byType: {
        frame: 0,
        audio: 0,
        session: 0,
      },
      totalSizeKB: 0,
      compressedSizeKB: 0,
      savingsPercent: 0,
    };

    for (const item of items) {
      // Por estado
      stats.byStatus[item.status]++;

      // Por tipo
      stats.byType[item.type]++;

      // Tamaños
      if (item.fileSizeKB) {
        stats.totalSizeKB += item.fileSizeKB;
      }
      if (item.compressedSizeKB) {
        stats.compressedSizeKB += item.compressedSizeKB;
      }
    }

    // Calcular ahorro
    if (stats.totalSizeKB > 0 && stats.compressedSizeKB > 0) {
      stats.savingsPercent = Math.round(
        (1 - stats.compressedSizeKB / stats.totalSizeKB) * 100
      );
    }

    return stats;
  }

  /**
   * Obtiene estadísticas de hoy
   */
  async getTodayStats(): Promise<HistoryStats> {
    const today = new Date().toISOString().split('T')[0];
    return this.getStats({ fecha: today });
  }

  /**
   * Obtiene contadores rápidos
   */
  async getCounts(): Promise<{
    total: number;
    uploaded: number;
    pending: number;
    failed: number;
  }> {
    await this.ensureLoaded();

    return {
      total: this.items.length,
      uploaded: this.items.filter((i) => i.status === 'uploaded').length,
      pending: this.items.filter((i) => i.status === 'pending').length,
      failed: this.items.filter((i) => i.status === 'failed').length,
    };
  }

  // ==========================================================================
  // PUBLIC API - Limpieza
  // ==========================================================================

  /**
   * Elimina un item del historial
   */
  async removeItem(id: string): Promise<boolean> {
    await this.ensureLoaded();

    const index = this.items.findIndex((item) => item.id === id);
    if (index === -1) {
      return false;
    }

    this.items.splice(index, 1);
    await this.saveHistory();
    console.log(`[HistoryService] Removed item: ${id}`);

    return true;
  }

  /**
   * Limpia items subidos exitosamente
   */
  async clearUploaded(): Promise<number> {
    await this.ensureLoaded();

    const count = this.items.filter((i) => i.status === 'uploaded').length;
    this.items = this.items.filter((i) => i.status !== 'uploaded');
    await this.saveHistory();

    console.log(`[HistoryService] Cleared ${count} uploaded items`);
    return count;
  }

  /**
   * Limpia items fallidos
   */
  async clearFailed(): Promise<number> {
    await this.ensureLoaded();

    const count = this.items.filter((i) => i.status === 'failed').length;
    this.items = this.items.filter((i) => i.status !== 'failed');
    await this.saveHistory();

    console.log(`[HistoryService] Cleared ${count} failed items`);
    return count;
  }

  /**
   * Limpia items antiguos
   */
  async clearOldItems(maxAgeDays: number = 30): Promise<number> {
    await this.ensureLoaded();

    const cutoffDate = new Date();
    cutoffDate.setDate(cutoffDate.getDate() - maxAgeDays);
    const cutoffStr = cutoffDate.toISOString().split('T')[0];

    const count = this.items.filter((i) => i.fecha < cutoffStr).length;
    this.items = this.items.filter((i) => i.fecha >= cutoffStr);
    await this.saveHistory();

    console.log(`[HistoryService] Cleared ${count} items older than ${maxAgeDays} days`);
    return count;
  }

  /**
   * Limpia todo el historial
   */
  async clearAll(): Promise<number> {
    await this.ensureLoaded();

    const count = this.items.length;
    this.items = [];
    await this.saveHistory();

    console.log(`[HistoryService] Cleared all ${count} items`);
    return count;
  }

  /**
   * Fuerza recarga del historial
   */
  async reload(): Promise<void> {
    this.isLoaded = false;
    await this.loadHistory();
  }
}

// ============================================================================
// SINGLETON EXPORT
// ============================================================================

export const historyService = new HistoryService();
export default historyService;
