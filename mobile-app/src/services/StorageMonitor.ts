/**
 * Storage Monitor Service
 * 
 * Servicio para monitorear el almacenamiento del dispositivo.
 * IMPORTANTE: Detiene la grabacion automaticamente cuando el disco
 * alcanza el 90% de saturacion (segun reunion).
 */

import * as FileSystem from 'expo-file-system';

// ============================================================================
// TYPES
// ============================================================================

export interface StorageStatus {
  totalBytes: number;
  freeBytes: number;
  usedBytes: number;
  usedPercentage: number;
  freePercentage: number;
  isWarning: boolean;      // >= 80% usado
  isCritical: boolean;     // >= 90% usado (DEBE DETENER GRABACION)
  formattedTotal: string;
  formattedFree: string;
  formattedUsed: string;
}

export interface StorageThresholds {
  warningPercentage: number;   // Default: 80
  criticalPercentage: number;  // Default: 90 (segun reunion)
}

export type StorageStatusCallback = (status: StorageStatus) => void;

// ============================================================================
// DEFAULT CONFIG
// ============================================================================

const DEFAULT_THRESHOLDS: StorageThresholds = {
  warningPercentage: 80,
  criticalPercentage: 90,  // IMPORTANTE: Detener grabacion aqui
};

// ============================================================================
// STORAGE MONITOR SERVICE
// ============================================================================

class StorageMonitorService {
  private monitorInterval: NodeJS.Timeout | null = null;
  private statusCallback: StorageStatusCallback | null = null;
  private thresholds: StorageThresholds = DEFAULT_THRESHOLDS;
  private lastStatus: StorageStatus | null = null;

  /**
   * Configura los umbrales de advertencia
   */
  setThresholds(thresholds: Partial<StorageThresholds>): void {
    this.thresholds = { ...this.thresholds, ...thresholds };
  }

  /**
   * Verifica el almacenamiento disponible
   */
  async checkStorage(): Promise<StorageStatus> {
    try {
      // Obtener info del sistema de archivos
      const freeBytes = await FileSystem.getFreeDiskStorageAsync();
      const totalBytes = await FileSystem.getTotalDiskCapacityAsync();
      
      const usedBytes = totalBytes - freeBytes;
      const usedPercentage = (usedBytes / totalBytes) * 100;
      const freePercentage = (freeBytes / totalBytes) * 100;

      const status: StorageStatus = {
        totalBytes,
        freeBytes,
        usedBytes,
        usedPercentage,
        freePercentage,
        isWarning: usedPercentage >= this.thresholds.warningPercentage,
        isCritical: usedPercentage >= this.thresholds.criticalPercentage,
        formattedTotal: this.formatBytes(totalBytes),
        formattedFree: this.formatBytes(freeBytes),
        formattedUsed: this.formatBytes(usedBytes),
      };

      this.lastStatus = status;
      return status;
    } catch (error) {
      console.error('Error checking storage:', error);
      
      // Retornar estado de emergencia si hay error
      return {
        totalBytes: 0,
        freeBytes: 0,
        usedBytes: 0,
        usedPercentage: 100,  // Asumir lleno por seguridad
        freePercentage: 0,
        isWarning: true,
        isCritical: true,
        formattedTotal: 'Error',
        formattedFree: 'Error',
        formattedUsed: 'Error',
      };
    }
  }

  /**
   * Inicia el monitoreo continuo del almacenamiento
   */
  startMonitoring(
    callback: StorageStatusCallback,
    intervalMs: number = 5000
  ): void {
    this.statusCallback = callback;

    // Verificar inmediatamente
    this.checkStorage().then((status) => {
      if (this.statusCallback) {
        this.statusCallback(status);
      }
    });

    // Iniciar intervalo de verificacion
    this.monitorInterval = setInterval(async () => {
      const status = await this.checkStorage();
      if (this.statusCallback) {
        this.statusCallback(status);
      }
    }, intervalMs);

    console.log(`Storage monitoring started (interval: ${intervalMs}ms)`);
  }

  /**
   * Detiene el monitoreo
   */
  stopMonitoring(): void {
    if (this.monitorInterval) {
      clearInterval(this.monitorInterval);
      this.monitorInterval = null;
    }
    this.statusCallback = null;
    console.log('Storage monitoring stopped');
  }

  /**
   * Verifica si hay espacio suficiente para grabar
   * @param estimatedSizeBytes Tamano estimado de la grabacion en bytes
   */
  async hasEnoughSpace(estimatedSizeBytes: number): Promise<boolean> {
    const status = await this.checkStorage();
    
    // Verificar si hay espacio libre suficiente
    // Dejar al menos 10% libre despues de la grabacion
    const minFreeBytes = status.totalBytes * 0.10;
    const availableBytes = status.freeBytes - minFreeBytes;
    
    return availableBytes >= estimatedSizeBytes;
  }

  /**
   * Estima cuanto tiempo mas se puede grabar
   * @param bytesPerSecond Tasa de escritura estimada (bytes/segundo)
   */
  async estimateRemainingTime(bytesPerSecond: number): Promise<number> {
    const status = await this.checkStorage();
    
    if (status.isCritical) return 0;
    
    // Calcular bytes disponibles hasta el umbral critico
    const criticalUsedBytes = status.totalBytes * (this.thresholds.criticalPercentage / 100);
    const availableBytes = criticalUsedBytes - status.usedBytes;
    
    if (availableBytes <= 0) return 0;
    
    // Calcular segundos restantes
    const secondsRemaining = availableBytes / bytesPerSecond;
    return Math.floor(secondsRemaining);
  }

  /**
   * Calcula el espacio usado por una carpeta especifica
   */
  async getFolderSize(folderPath: string): Promise<number> {
    try {
      const info = await FileSystem.getInfoAsync(folderPath);
      if (!info.exists || !info.isDirectory) {
        return 0;
      }

      let totalSize = 0;
      const files = await FileSystem.readDirectoryAsync(folderPath);
      
      for (const file of files) {
        const filePath = `${folderPath}/${file}`;
        const fileInfo = await FileSystem.getInfoAsync(filePath, { size: true });
        if (fileInfo.exists) {
          totalSize += (fileInfo as any).size || 0;
        }
      }
      
      return totalSize;
    } catch (error) {
      console.error('Error getting folder size:', error);
      return 0;
    }
  }

  /**
   * Obtiene el ultimo estado de almacenamiento
   */
  getLastStatus(): StorageStatus | null {
    return this.lastStatus;
  }

  /**
   * Verifica si el monitoreo esta activo
   */
  isMonitoring(): boolean {
    return this.monitorInterval !== null;
  }

  /**
   * Formatea bytes a string legible
   */
  formatBytes(bytes: number): string {
    if (bytes === 0) return '0 B';
    
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
  }

  /**
   * Obtiene estimacion de espacio necesario para una sesion
   * @param durationSeconds Duracion estimada de la grabacion
   * @param framesPerSecond Frames por segundo
   * @param averageFrameSizeKB Tamano promedio de cada frame en KB
   * @param audioEnabled Si se grabara audio
   */
  estimateSessionSize(
    durationSeconds: number,
    framesPerSecond: number = 1,
    averageFrameSizeKB: number = 50,
    audioEnabled: boolean = true
  ): {
    totalBytes: number;
    framesBytes: number;
    audioBytes: number;
    formatted: string;
  } {
    // Frames: fps * duracion * tamano promedio
    const framesBytes = durationSeconds * framesPerSecond * averageFrameSizeKB * 1024;
    
    // Audio: ~128kbps = 16KB/s
    const audioBytes = audioEnabled ? durationSeconds * 16 * 1024 : 0;
    
    const totalBytes = framesBytes + audioBytes;
    
    return {
      totalBytes,
      framesBytes,
      audioBytes,
      formatted: this.formatBytes(totalBytes),
    };
  }
}

// ============================================================================
// SINGLETON EXPORT
// ============================================================================

export const storageMonitor = new StorageMonitorService();
export default StorageMonitorService;
