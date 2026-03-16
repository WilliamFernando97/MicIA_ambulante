/**
 * ImageCompressor - Compresión Inteligente Adaptativa
 * 
 * Adaptado de FrameCaptureApp_codigo para MicIA Multimodal.
 * Comprime imágenes de forma inteligente según su tamaño original.
 * 
 * Características:
 * - Compresión adaptativa según tamaño original
 * - Objetivo: 200-500 KB con calidad decente
 * - Reintentos progresivos hasta alcanzar objetivo
 * - Limpieza automática de archivos temporales
 */

import * as ImageManipulator from 'expo-image-manipulator';
import * as FileSystem from 'expo-file-system';

// ============================================================================
// TYPES
// ============================================================================

export interface CompressionConfig {
  targetSizeKB: number;       // Tamaño objetivo en KB (default: 500)
  minSizeKB: number;          // Tamaño mínimo en KB (default: 200)
  maxSizeKB: number;          // Tamaño máximo permitido en KB (default: 2000)
  maxAttempts: number;        // Máximo de intentos de compresión (default: 3)
}

export interface CompressionResult {
  uri: string;                // URI de la imagen comprimida
  originalSizeKB: number;     // Tamaño original en KB
  compressedSizeKB: number;   // Tamaño comprimido en KB
  reductionPercent: number;   // Porcentaje de reducción
  quality: number;            // Calidad final usada
  width: number;              // Ancho final
  attempts: number;           // Número de intentos realizados
}

export interface CompressionLevel {
  name: string;
  quality: number;
  width: number;
  minOriginalKB: number;
  maxOriginalKB: number;
}

// ============================================================================
// CONSTANTS
// ============================================================================

const DEFAULT_CONFIG: CompressionConfig = {
  targetSizeKB: 500,
  minSizeKB: 200,
  maxSizeKB: 2000,
  maxAttempts: 3,
};

/**
 * Niveles de compresión según tamaño original
 */
const COMPRESSION_LEVELS: CompressionLevel[] = [
  {
    name: 'minimal',
    quality: 0.85,
    width: 1920,
    minOriginalKB: 0,
    maxOriginalKB: 200,
  },
  {
    name: 'light',
    quality: 0.80,
    width: 1920,
    minOriginalKB: 200,
    maxOriginalKB: 500,
  },
  {
    name: 'medium',
    quality: 0.65,
    width: 1280,
    minOriginalKB: 500,
    maxOriginalKB: 1000,
  },
  {
    name: 'high',
    quality: 0.55,
    width: 1280,
    minOriginalKB: 1000,
    maxOriginalKB: 2000,
  },
  {
    name: 'aggressive',
    quality: 0.45,
    width: 960,
    minOriginalKB: 2000,
    maxOriginalKB: Infinity,
  },
];

// ============================================================================
// IMAGE COMPRESSOR CLASS
// ============================================================================

class ImageCompressor {
  private config: CompressionConfig;

  constructor(config: Partial<CompressionConfig> = {}) {
    this.config = { ...DEFAULT_CONFIG, ...config };
  }

  /**
   * Comprime una imagen de forma inteligente adaptativa
   * 
   * @param uri - URI de la imagen original
   * @param config - Configuración opcional
   * @returns Resultado de la compresión
   */
  async compress(
    uri: string,
    config?: Partial<CompressionConfig>
  ): Promise<CompressionResult> {
    const finalConfig = { ...this.config, ...config };

    // 1. Obtener tamaño original
    const originalInfo = await this.getFileInfo(uri);
    if (!originalInfo.exists) {
      throw new Error('Image file not found');
    }

    const originalSizeKB = Math.round((originalInfo.size || 0) / 1024);
    console.log(`[ImageCompressor] Original size: ${originalSizeKB} KB`);

    // 2. Si ya es pequeña, aplicar compresión mínima
    if (originalSizeKB <= finalConfig.minSizeKB) {
      console.log('[ImageCompressor] Image already small, applying minimal compression');
      return this.applyMinimalCompression(uri, originalSizeKB);
    }

    // 3. Determinar nivel de compresión inicial
    const level = this.getCompressionLevel(originalSizeKB);
    console.log(`[ImageCompressor] Using ${level.name} compression (${level.quality * 100}%)`);

    // 4. Comprimir con reintentos progresivos
    return this.compressWithRetries(
      uri,
      originalSizeKB,
      level,
      finalConfig
    );
  }

  /**
   * Comprime múltiples imágenes en paralelo
   */
  async compressMultiple(
    uris: string[],
    config?: Partial<CompressionConfig>,
    onProgress?: (completed: number, total: number) => void
  ): Promise<CompressionResult[]> {
    const results: CompressionResult[] = [];
    let completed = 0;

    // Procesar en lotes de 3 para no saturar memoria
    const batchSize = 3;
    for (let i = 0; i < uris.length; i += batchSize) {
      const batch = uris.slice(i, i + batchSize);
      const batchResults = await Promise.all(
        batch.map((uri) => this.compress(uri, config).catch((error) => {
          console.error(`[ImageCompressor] Failed to compress ${uri}:`, error);
          return null;
        }))
      );

      for (const result of batchResults) {
        if (result) {
          results.push(result);
        }
        completed++;
        if (onProgress) {
          onProgress(completed, uris.length);
        }
      }
    }

    return results;
  }

  /**
   * Compresión mínima para imágenes ya pequeñas
   */
  private async applyMinimalCompression(
    uri: string,
    originalSizeKB: number
  ): Promise<CompressionResult> {
    const result = await ImageManipulator.manipulateAsync(
      uri,
      [{ resize: { width: 1920 } }],
      {
        compress: 0.85,
        format: ImageManipulator.SaveFormat.JPEG,
      }
    );

    const newInfo = await this.getFileInfo(result.uri);
    const compressedSizeKB = Math.round((newInfo.size || 0) / 1024);

    return {
      uri: result.uri,
      originalSizeKB,
      compressedSizeKB,
      reductionPercent: Math.round((1 - compressedSizeKB / originalSizeKB) * 100),
      quality: 0.85,
      width: result.width,
      attempts: 1,
    };
  }

  /**
   * Comprime con reintentos progresivos hasta alcanzar objetivo
   */
  private async compressWithRetries(
    uri: string,
    originalSizeKB: number,
    level: CompressionLevel,
    config: CompressionConfig
  ): Promise<CompressionResult> {
    let currentUri = uri;
    let quality = level.quality;
    let width = level.width;
    let attempts = 0;
    let compressedSizeKB = originalSizeKB;

    while (attempts < config.maxAttempts) {
      attempts++;

      // Aplicar compresión
      const result = await ImageManipulator.manipulateAsync(
        currentUri,
        [{ resize: { width } }],
        {
          compress: quality,
          format: ImageManipulator.SaveFormat.JPEG,
        }
      );

      // Obtener nuevo tamaño
      const newInfo = await this.getFileInfo(result.uri);
      compressedSizeKB = Math.round((newInfo.size || 0) / 1024);

      console.log(
        `[ImageCompressor] Attempt ${attempts}: ${compressedSizeKB} KB ` +
        `(quality: ${Math.round(quality * 100)}%, width: ${width})`
      );

      // Verificar si alcanzó el objetivo
      if (compressedSizeKB <= config.targetSizeKB) {
        const reduction = Math.round((1 - compressedSizeKB / originalSizeKB) * 100);
        console.log(
          `[ImageCompressor] Success: ${compressedSizeKB} KB (${reduction}% reduction)`
        );

        return {
          uri: result.uri,
          originalSizeKB,
          compressedSizeKB,
          reductionPercent: reduction,
          quality,
          width: result.width,
          attempts,
        };
      }

      // Limpiar archivo temporal anterior (si no es el original)
      if (currentUri !== uri) {
        try {
          await FileSystem.deleteAsync(currentUri, { idempotent: true });
        } catch (error) {
          // Ignorar errores de limpieza
        }
      }

      currentUri = result.uri;

      // Ajustar parámetros para siguiente intento
      quality = Math.max(0.30, quality - 0.15);
      width = Math.max(640, Math.floor(width * 0.80));
    }

    // Retornar mejor resultado logrado
    const reduction = Math.round((1 - compressedSizeKB / originalSizeKB) * 100);
    console.log(
      `[ImageCompressor] Max attempts reached. Final: ${compressedSizeKB} KB (${reduction}% reduction)`
    );

    return {
      uri: currentUri,
      originalSizeKB,
      compressedSizeKB,
      reductionPercent: reduction,
      quality,
      width,
      attempts,
    };
  }

  /**
   * Determina el nivel de compresión según tamaño original
   */
  private getCompressionLevel(sizeKB: number): CompressionLevel {
    for (const level of COMPRESSION_LEVELS) {
      if (sizeKB >= level.minOriginalKB && sizeKB < level.maxOriginalKB) {
        return level;
      }
    }
    // Default: aggressive
    return COMPRESSION_LEVELS[COMPRESSION_LEVELS.length - 1];
  }

  /**
   * Obtiene información del archivo
   */
  private async getFileInfo(
    uri: string
  ): Promise<FileSystem.FileInfo & { size?: number }> {
    try {
      const info = await FileSystem.getInfoAsync(uri, { size: true });
      return info as FileSystem.FileInfo & { size?: number };
    } catch (error) {
      return { exists: false, uri, isDirectory: false };
    }
  }

  // ==========================================================================
  // UTILITY METHODS
  // ==========================================================================

  /**
   * Obtiene el tamaño de una imagen en KB
   */
  async getImageSizeKB(uri: string): Promise<number> {
    const info = await this.getFileInfo(uri);
    return Math.round((info.size || 0) / 1024);
  }

  /**
   * Verifica si una imagen necesita compresión
   */
  async needsCompression(uri: string, maxSizeKB?: number): Promise<boolean> {
    const sizeKB = await this.getImageSizeKB(uri);
    return sizeKB > (maxSizeKB || this.config.targetSizeKB);
  }

  /**
   * Estima el tamaño final después de compresión
   */
  estimateCompressedSize(originalSizeKB: number): number {
    const level = this.getCompressionLevel(originalSizeKB);
    // Estimación basada en el nivel de compresión
    const estimatedReduction = 1 - level.quality;
    return Math.round(originalSizeKB * (1 - estimatedReduction * 0.7));
  }

  /**
   * Actualiza la configuración
   */
  setConfig(config: Partial<CompressionConfig>): void {
    this.config = { ...this.config, ...config };
  }

  /**
   * Obtiene la configuración actual
   */
  getConfig(): CompressionConfig {
    return { ...this.config };
  }
}

// ============================================================================
// FACTORY FUNCTIONS
// ============================================================================

/**
 * Comprime una imagen con configuración por defecto
 */
export async function compressImage(
  uri: string,
  config?: Partial<CompressionConfig>
): Promise<CompressionResult> {
  return imageCompressor.compress(uri, config);
}

/**
 * Comprime múltiples imágenes
 */
export async function compressImages(
  uris: string[],
  config?: Partial<CompressionConfig>,
  onProgress?: (completed: number, total: number) => void
): Promise<CompressionResult[]> {
  return imageCompressor.compressMultiple(uris, config, onProgress);
}

/**
 * Obtiene el tamaño de una imagen en KB
 */
export async function getImageSizeKB(uri: string): Promise<number> {
  return imageCompressor.getImageSizeKB(uri);
}

/**
 * Verifica si una imagen necesita compresión
 */
export async function needsCompression(
  uri: string,
  maxSizeKB?: number
): Promise<boolean> {
  return imageCompressor.needsCompression(uri, maxSizeKB);
}

// ============================================================================
// SINGLETON EXPORT
// ============================================================================

export const imageCompressor = new ImageCompressor();
export default imageCompressor;
