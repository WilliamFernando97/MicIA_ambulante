/**
 * Keep-Alive Service
 * 
 * Servicio para mantener conexion persistente con el backend.
 * - Envia ping periodico al servidor
 * - Detecta desconexiones rapidamente
 * - Notifica cambios en el estado de conexion
 */

import NetInfo, { NetInfoState } from '@react-native-community/netinfo';
import apiClient from './api';
import { storage } from '../utils/storage';

// ============================================================================
// TYPES
// ============================================================================

export interface ConnectionStatus {
  isConnected: boolean;
  isServerReachable: boolean;
  lastPing: number | null;
  latencyMs: number | null;
  networkType: string | null;
  consecutiveFailures: number;
}

export type ConnectionStatusCallback = (status: ConnectionStatus) => void;

// ============================================================================
// CONFIG
// ============================================================================

const KEEP_ALIVE_CONFIG = {
  pingIntervalMs: 30000,      // Ping cada 30 segundos
  pingTimeoutMs: 5000,        // Timeout de 5 segundos para ping
  maxConsecutiveFailures: 3,  // Despues de 3 fallos, marcar como desconectado
  reconnectDelayMs: 5000,     // Esperar 5 segundos antes de reintentar
};

// ============================================================================
// KEEP ALIVE SERVICE
// ============================================================================

class KeepAliveService {
  private pingInterval: NodeJS.Timeout | null = null;
  private networkListener: (() => void) | null = null;
  private statusCallback: ConnectionStatusCallback | null = null;
  private currentStatus: ConnectionStatus = {
    isConnected: false,
    isServerReachable: false,
    lastPing: null,
    latencyMs: null,
    networkType: null,
    consecutiveFailures: 0,
  };

  /**
   * Inicia el servicio de keep-alive
   */
  start(onStatusChange?: ConnectionStatusCallback): void {
    this.statusCallback = onStatusChange || null;

    // Listener de estado de red
    this.networkListener = NetInfo.addEventListener((state) => {
      this.handleNetworkChange(state);
    });

    // Verificar estado inicial
    NetInfo.fetch().then((state) => {
      this.handleNetworkChange(state);
    });

    // Iniciar ping periodico
    this.startPingInterval();

    console.log('Keep-alive service started');
  }

  /**
   * Detiene el servicio de keep-alive
   */
  stop(): void {
    if (this.pingInterval) {
      clearInterval(this.pingInterval);
      this.pingInterval = null;
    }

    if (this.networkListener) {
      this.networkListener();
      this.networkListener = null;
    }

    this.statusCallback = null;
    console.log('Keep-alive service stopped');
  }

  /**
   * Inicia el intervalo de ping
   */
  private startPingInterval(): void {
    // Ping inicial
    this.ping();

    // Ping periodico
    this.pingInterval = setInterval(() => {
      this.ping();
    }, KEEP_ALIVE_CONFIG.pingIntervalMs);
  }

  /**
   * Maneja cambios en el estado de red
   */
  private handleNetworkChange(state: NetInfoState): void {
    const wasConnected = this.currentStatus.isConnected;
    
    this.currentStatus.isConnected = state.isConnected ?? false;
    this.currentStatus.networkType = state.type;

    // Si la conexion cambio, hacer ping inmediato
    if (wasConnected !== this.currentStatus.isConnected) {
      if (this.currentStatus.isConnected) {
        console.log('Network connected, pinging server...');
        this.ping();
      } else {
        console.log('Network disconnected');
        this.currentStatus.isServerReachable = false;
        this.notifyStatusChange();
      }
    }
  }

  /**
   * Envia ping al servidor
   */
  async ping(): Promise<boolean> {
    if (!this.currentStatus.isConnected) {
      return false;
    }

    const startTime = Date.now();

    try {
      const token = await storage.getAccessToken();
      
      // Hacer request a endpoint de health
      const response = await apiClient.getClient().get('/health', {
        timeout: KEEP_ALIVE_CONFIG.pingTimeoutMs,
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });

      const latency = Date.now() - startTime;

      // Actualizar status
      this.currentStatus.isServerReachable = true;
      this.currentStatus.lastPing = Date.now();
      this.currentStatus.latencyMs = latency;
      this.currentStatus.consecutiveFailures = 0;

      this.notifyStatusChange();
      return true;

    } catch (error) {
      console.warn('Ping failed:', error);

      this.currentStatus.consecutiveFailures++;
      
      // Si supera el maximo de fallos, marcar como no alcanzable
      if (this.currentStatus.consecutiveFailures >= KEEP_ALIVE_CONFIG.maxConsecutiveFailures) {
        this.currentStatus.isServerReachable = false;
      }

      this.notifyStatusChange();
      return false;
    }
  }

  /**
   * Notifica cambios en el estado
   */
  private notifyStatusChange(): void {
    if (this.statusCallback) {
      this.statusCallback({ ...this.currentStatus });
    }
  }

  /**
   * Obtiene el estado actual de conexion
   */
  getStatus(): ConnectionStatus {
    return { ...this.currentStatus };
  }

  /**
   * Verifica si el servidor esta alcanzable
   */
  isServerReachable(): boolean {
    return this.currentStatus.isConnected && this.currentStatus.isServerReachable;
  }

  /**
   * Verifica si hay conexion de red
   */
  isNetworkConnected(): boolean {
    return this.currentStatus.isConnected;
  }

  /**
   * Obtiene la latencia del ultimo ping
   */
  getLatency(): number | null {
    return this.currentStatus.latencyMs;
  }

  /**
   * Fuerza un ping inmediato
   */
  async forcePing(): Promise<boolean> {
    return this.ping();
  }

  /**
   * Espera hasta que el servidor este disponible
   * @param timeoutMs Timeout en milisegundos (default: 30 segundos)
   */
  async waitForConnection(timeoutMs: number = 30000): Promise<boolean> {
    const startTime = Date.now();

    while (Date.now() - startTime < timeoutMs) {
      if (this.isServerReachable()) {
        return true;
      }

      // Intentar ping
      const pingResult = await this.ping();
      if (pingResult) {
        return true;
      }

      // Esperar antes de reintentar
      await new Promise((resolve) => 
        setTimeout(resolve, KEEP_ALIVE_CONFIG.reconnectDelayMs)
      );
    }

    return false;
  }
}

// ============================================================================
// SINGLETON EXPORT
// ============================================================================

export const keepAlive = new KeepAliveService();
export default KeepAliveService;
