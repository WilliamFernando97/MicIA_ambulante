/**
 * DeviceService - Gestión de Dispositivo
 * 
 * Adaptado de FrameCaptureApp_codigo para MicIA Multimodal.
 * Maneja la información del dispositivo con UUID persistente.
 * 
 * Características:
 * - UUID único por dispositivo (persiste entre sesiones)
 * - Nombre de dispositivo editable
 * - Configuración de intervalo de captura
 * - Registro del dispositivo con timestamp
 */

import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Device from 'expo-device';
import * as Application from 'expo-application';
import * as Crypto from 'expo-crypto';

// ============================================================================
// TYPES
// ============================================================================

export interface DeviceInfo {
  deviceId: string;           // UUID único del dispositivo
  deviceName: string;         // Nombre ingresado por el usuario
  modelName: string;          // Modelo del dispositivo (ej: "iPhone 14")
  osName: string;             // Sistema operativo (ej: "iOS")
  osVersion: string;          // Versión del SO (ej: "16.5")
  appVersion: string;         // Versión de la app
  registeredAt: string;       // ISO 8601 - fecha de registro
  updatedAt: string;          // ISO 8601 - última actualización
}

export interface DeviceSettings {
  captureIntervalMs: number;  // Intervalo de captura en ms (default: 30000)
  audioEnabled: boolean;      // Audio habilitado
  compressionEnabled: boolean; // Compresión habilitada
  maxStorageMB: number;       // Máximo almacenamiento en MB
  autoUpload: boolean;        // Subida automática
  locationEnabled: boolean;   // Ubicación habilitada
}

// ============================================================================
// CONSTANTS
// ============================================================================

const STORAGE_KEYS = {
  DEVICE_INFO: '@micia/device_info_v1',
  DEVICE_SETTINGS: '@micia/device_settings_v1',
};

const DEFAULT_SETTINGS: DeviceSettings = {
  captureIntervalMs: 30000,   // 30 segundos
  audioEnabled: true,
  compressionEnabled: true,
  maxStorageMB: 1024,         // 1 GB
  autoUpload: true,
  locationEnabled: true,
};

const MIN_CAPTURE_INTERVAL_MS = 4000;  // 4 segundos mínimo
const MAX_CAPTURE_INTERVAL_MS = 300000; // 5 minutos máximo

// ============================================================================
// DEVICE SERVICE CLASS
// ============================================================================

class DeviceService {
  private deviceInfo: DeviceInfo | null = null;
  private settings: DeviceSettings = { ...DEFAULT_SETTINGS };
  private isLoaded: boolean = false;

  constructor() {
    this.initialize();
  }

  /**
   * Inicializa el servicio cargando datos guardados
   */
  private async initialize(): Promise<void> {
    await this.loadDeviceInfo();
    await this.loadSettings();
    this.isLoaded = true;
  }

  /**
   * Carga la información del dispositivo desde AsyncStorage
   */
  private async loadDeviceInfo(): Promise<void> {
    try {
      const data = await AsyncStorage.getItem(STORAGE_KEYS.DEVICE_INFO);
      if (data) {
        this.deviceInfo = JSON.parse(data);
        console.log(`[DeviceService] Loaded device: ${this.deviceInfo?.deviceName}`);
      }
    } catch (error) {
      console.error('[DeviceService] Error loading device info:', error);
    }
  }

  /**
   * Carga la configuración desde AsyncStorage
   */
  private async loadSettings(): Promise<void> {
    try {
      const data = await AsyncStorage.getItem(STORAGE_KEYS.DEVICE_SETTINGS);
      if (data) {
        this.settings = { ...DEFAULT_SETTINGS, ...JSON.parse(data) };
        console.log('[DeviceService] Loaded settings');
      }
    } catch (error) {
      console.error('[DeviceService] Error loading settings:', error);
    }
  }

  /**
   * Guarda la información del dispositivo
   */
  private async saveDeviceInfo(): Promise<void> {
    try {
      if (this.deviceInfo) {
        await AsyncStorage.setItem(
          STORAGE_KEYS.DEVICE_INFO,
          JSON.stringify(this.deviceInfo)
        );
      }
    } catch (error) {
      console.error('[DeviceService] Error saving device info:', error);
    }
  }

  /**
   * Guarda la configuración
   */
  private async saveSettings(): Promise<void> {
    try {
      await AsyncStorage.setItem(
        STORAGE_KEYS.DEVICE_SETTINGS,
        JSON.stringify(this.settings)
      );
    } catch (error) {
      console.error('[DeviceService] Error saving settings:', error);
    }
  }

  /**
   * Espera a que el servicio esté inicializado
   */
  private async ensureLoaded(): Promise<void> {
    if (!this.isLoaded) {
      await this.initialize();
    }
  }

  // ==========================================================================
  // PUBLIC API - Registro de Dispositivo
  // ==========================================================================

  /**
   * Registra el dispositivo con un nombre
   */
  async registerDevice(deviceName: string): Promise<DeviceInfo> {
    await this.ensureLoaded();

    // Validar nombre
    const trimmedName = deviceName.trim();
    if (trimmedName.length < 3) {
      throw new Error('El nombre debe tener al menos 3 caracteres');
    }
    if (trimmedName.length > 30) {
      throw new Error('El nombre no puede tener más de 30 caracteres');
    }

    // Obtener info del sistema
    const modelName = Device.modelName || 'Unknown';
    const osName = Device.osName || 'Unknown';
    const osVersion = Device.osVersion || 'Unknown';
    const appVersion = Application.nativeApplicationVersion || '1.0.0';

    const now = new Date().toISOString();

    // Crear o actualizar dispositivo
    this.deviceInfo = {
      deviceId: this.deviceInfo?.deviceId || Crypto.randomUUID(), // Mantener ID existente
      deviceName: trimmedName,
      modelName,
      osName,
      osVersion,
      appVersion,
      registeredAt: this.deviceInfo?.registeredAt || now,
      updatedAt: now,
    };

    await this.saveDeviceInfo();
    console.log(`[DeviceService] Device registered: ${trimmedName}`);

    return this.deviceInfo;
  }

  /**
   * Verifica si el dispositivo está registrado
   */
  async isRegistered(): Promise<boolean> {
    await this.ensureLoaded();
    return this.deviceInfo !== null;
  }

  /**
   * Obtiene la información del dispositivo
   */
  async getDeviceInfo(): Promise<DeviceInfo | null> {
    await this.ensureLoaded();
    return this.deviceInfo ? { ...this.deviceInfo } : null;
  }

  /**
   * Obtiene el ID único del dispositivo
   */
  async getDeviceId(): Promise<string | null> {
    await this.ensureLoaded();
    return this.deviceInfo?.deviceId || null;
  }

  /**
   * Obtiene el nombre del dispositivo
   */
  async getDeviceName(): Promise<string | null> {
    await this.ensureLoaded();
    return this.deviceInfo?.deviceName || null;
  }

  /**
   * Actualiza el nombre del dispositivo
   */
  async updateDeviceName(newName: string): Promise<DeviceInfo | null> {
    await this.ensureLoaded();

    if (!this.deviceInfo) {
      throw new Error('Dispositivo no registrado');
    }

    const trimmedName = newName.trim();
    if (trimmedName.length < 3) {
      throw new Error('El nombre debe tener al menos 3 caracteres');
    }
    if (trimmedName.length > 30) {
      throw new Error('El nombre no puede tener más de 30 caracteres');
    }

    this.deviceInfo.deviceName = trimmedName;
    this.deviceInfo.updatedAt = new Date().toISOString();

    await this.saveDeviceInfo();
    console.log(`[DeviceService] Device name updated: ${trimmedName}`);

    return this.deviceInfo;
  }

  /**
   * Borra el registro del dispositivo
   */
  async clearDevice(): Promise<void> {
    this.deviceInfo = null;
    await AsyncStorage.removeItem(STORAGE_KEYS.DEVICE_INFO);
    console.log('[DeviceService] Device cleared');
  }

  // ==========================================================================
  // PUBLIC API - Configuración
  // ==========================================================================

  /**
   * Obtiene la configuración actual
   */
  async getSettings(): Promise<DeviceSettings> {
    await this.ensureLoaded();
    return { ...this.settings };
  }

  /**
   * Actualiza la configuración
   */
  async updateSettings(updates: Partial<DeviceSettings>): Promise<DeviceSettings> {
    await this.ensureLoaded();

    this.settings = { ...this.settings, ...updates };

    // Validar intervalo de captura
    if (this.settings.captureIntervalMs < MIN_CAPTURE_INTERVAL_MS) {
      this.settings.captureIntervalMs = MIN_CAPTURE_INTERVAL_MS;
    }
    if (this.settings.captureIntervalMs > MAX_CAPTURE_INTERVAL_MS) {
      this.settings.captureIntervalMs = MAX_CAPTURE_INTERVAL_MS;
    }

    await this.saveSettings();
    console.log('[DeviceService] Settings updated');

    return { ...this.settings };
  }

  /**
   * Obtiene el intervalo de captura en ms
   */
  async getCaptureInterval(): Promise<number> {
    await this.ensureLoaded();
    return this.settings.captureIntervalMs;
  }

  /**
   * Establece el intervalo de captura
   */
  async setCaptureInterval(intervalMs: number): Promise<number> {
    // Validar
    let validInterval = intervalMs;
    if (validInterval < MIN_CAPTURE_INTERVAL_MS) {
      validInterval = MIN_CAPTURE_INTERVAL_MS;
    }
    if (validInterval > MAX_CAPTURE_INTERVAL_MS) {
      validInterval = MAX_CAPTURE_INTERVAL_MS;
    }

    await this.updateSettings({ captureIntervalMs: validInterval });
    console.log(`[DeviceService] Capture interval set: ${validInterval}ms`);

    return validInterval;
  }

  /**
   * Obtiene el intervalo de captura en segundos
   */
  async getCaptureIntervalSeconds(): Promise<number> {
    const ms = await this.getCaptureInterval();
    return Math.round(ms / 1000);
  }

  /**
   * Establece el intervalo de captura en segundos
   */
  async setCaptureIntervalSeconds(seconds: number): Promise<number> {
    const ms = seconds * 1000;
    const validMs = await this.setCaptureInterval(ms);
    return Math.round(validMs / 1000);
  }

  /**
   * Restaura la configuración por defecto
   */
  async resetSettings(): Promise<DeviceSettings> {
    this.settings = { ...DEFAULT_SETTINGS };
    await this.saveSettings();
    console.log('[DeviceService] Settings reset to defaults');
    return { ...this.settings };
  }

  // ==========================================================================
  // PUBLIC API - Información del Sistema
  // ==========================================================================

  /**
   * Obtiene información del sistema actual
   */
  getSystemInfo(): {
    modelName: string;
    osName: string;
    osVersion: string;
    brand: string;
    isDevice: boolean;
  } {
    return {
      modelName: Device.modelName || 'Unknown',
      osName: Device.osName || 'Unknown',
      osVersion: Device.osVersion || 'Unknown',
      brand: Device.brand || 'Unknown',
      isDevice: Device.isDevice || false,
    };
  }

  /**
   * Obtiene información de la aplicación
   */
  getAppInfo(): {
    version: string;
    buildVersion: string;
    bundleId: string;
  } {
    return {
      version: Application.nativeApplicationVersion || '1.0.0',
      buildVersion: Application.nativeBuildVersion || '1',
      bundleId: Application.applicationId || 'com.micia.mobile',
    };
  }

  /**
   * Genera un resumen del dispositivo para metadata
   */
  async getDeviceMetadata(): Promise<Record<string, string>> {
    await this.ensureLoaded();

    return {
      deviceId: this.deviceInfo?.deviceId || 'unregistered',
      deviceName: this.deviceInfo?.deviceName || 'Unknown',
      model: Device.modelName || 'Unknown',
      os: `${Device.osName || 'Unknown'} ${Device.osVersion || ''}`.trim(),
      appVersion: Application.nativeApplicationVersion || '1.0.0',
    };
  }
}

// ============================================================================
// SINGLETON EXPORT
// ============================================================================

export const deviceService = new DeviceService();
export default deviceService;
