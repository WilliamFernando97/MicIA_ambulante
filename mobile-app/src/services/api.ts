/**
 * API Client - usando fetch nativo (compatible con React Native)
 */
import { storage } from '../utils/storage';

const DEFAULT_API_URL = 'http://192.168.100.34:8000';

interface RequestConfig {
  headers?: Record<string, string>;
  timeout?: number;
}

interface ApiResponse<T> {
  data: T;
  status: number;
  ok: boolean;
}

class ApiClient {
  private baseURL: string;
  private timeout: number;
  private _initialized: boolean = false;

  constructor() {
    this.baseURL = DEFAULT_API_URL;
    this.timeout = 30000;
    this._loadSavedUrl();
  }

  private async _loadSavedUrl(): Promise<void> {
    try {
      const saved = await storage.getServerUrl();
      if (saved) {
        this.baseURL = saved;
        console.log('[ApiClient] Loaded saved server URL:', saved);
      }
    } catch (e) {
      console.warn('[ApiClient] Could not load saved URL, using default');
    } finally {
      this._initialized = true;
    }
  }

  public async updateServerUrl(url: string): Promise<void> {
    const normalized = url.replace(/\/+$/, '');
    this.baseURL = normalized;
    await storage.setServerUrl(normalized);
    console.log('[ApiClient] Server URL updated to:', normalized);
  }

  private async getAuthHeaders(): Promise<Record<string, string>> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };

    try {
      const token = await storage.getAccessToken();
      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }
    } catch (error) {
      console.warn('[ApiClient] Error getting auth token:', error);
    }

    return headers;
  }

  private async request<T>(
    method: string,
    url: string,
    data?: any,
    config?: RequestConfig
  ): Promise<T> {
    const fullURL = `${this.baseURL}${url}`;
    const headers = {
      ...(await this.getAuthHeaders()),
      ...config?.headers,
    };

    const controller = new AbortController();
    const timeoutId = setTimeout(
      () => controller.abort(),
      config?.timeout || this.timeout
    );

    try {
      const response = await fetch(fullURL, {
        method,
        headers,
        body: data ? JSON.stringify(data) : undefined,
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      // Handle 401 - try refresh token
      if (response.status === 401) {
        const refreshed = await this.tryRefreshToken();
        if (refreshed) {
          // Retry with new token
          const newHeaders = await this.getAuthHeaders();
          const retryResponse = await fetch(fullURL, {
            method,
            headers: { ...newHeaders, ...config?.headers },
            body: data ? JSON.stringify(data) : undefined,
          });
          
          if (!retryResponse.ok) {
            throw new Error(`HTTP ${retryResponse.status}: ${retryResponse.statusText}`);
          }
          
          return retryResponse.json();
        }
      }

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      // Handle empty responses
      const text = await response.text();
      if (!text) {
        return {} as T;
      }

      return JSON.parse(text);
    } catch (error: any) {
      clearTimeout(timeoutId);
      
      if (error.name === 'AbortError') {
        throw new Error('Request timeout');
      }
      
      throw error;
    }
  }

  private async tryRefreshToken(): Promise<boolean> {
    try {
      const refreshToken = await storage.getRefreshToken();
      if (!refreshToken) {
        return false;
      }

      const response = await fetch(`${this.baseURL}/auth/refresh-token`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });

      if (!response.ok) {
        await storage.clearTokens();
        await storage.clearUser();
        return false;
      }

      const { access_token } = await response.json();
      await storage.setAccessToken(access_token);
      return true;
    } catch (error) {
      console.error('[ApiClient] Refresh token failed:', error);
      await storage.clearTokens();
      await storage.clearUser();
      return false;
    }
  }

  public async get<T>(url: string, config?: RequestConfig): Promise<T> {
    return this.request<T>('GET', url, undefined, config);
  }

  public async post<T>(url: string, data?: any, config?: RequestConfig): Promise<T> {
    return this.request<T>('POST', url, data, config);
  }

  public async put<T>(url: string, data?: any, config?: RequestConfig): Promise<T> {
    return this.request<T>('PUT', url, data, config);
  }

  public async delete<T>(url: string, config?: RequestConfig): Promise<T> {
    return this.request<T>('DELETE', url, undefined, config);
  }

  // Upload multipart form data
  public async uploadFormData<T>(
    url: string,
    formData: FormData,
    config?: RequestConfig
  ): Promise<T> {
    const fullURL = `${this.baseURL}${url}`;
    const headers: Record<string, string> = {};

    try {
      const token = await storage.getAccessToken();
      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }
    } catch (error) {
      console.warn('[ApiClient] Error getting auth token:', error);
    }

    // Don't set Content-Type for FormData - fetch will set it automatically with boundary
    const response = await fetch(fullURL, {
      method: 'POST',
      headers: { ...headers, ...config?.headers },
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    return response.json();
  }

  // Set custom base URL (useful for testing)
  public setBaseURL(url: string): void {
    this.baseURL = url;
  }

  public getBaseURL(): string {
    return this.baseURL;
  }

  /**
   * Retorna un cliente compatible con axios para compatibilidad con upload.ts
   * Esto es un adaptador para mantener compatibilidad con código existente
   */
  public getClient() {
    const self = this;
    return {
      async get<T>(url: string, config?: any): Promise<{ data: T }> {
        const data = await self.get<T>(url, {
          headers: config?.headers,
          timeout: config?.timeout,
        });
        return { data };
      },
      async post<T>(url: string, body?: any, config?: any): Promise<{ data: T }> {
        // Si es FormData, usar uploadFormData
        if (body instanceof FormData) {
          const data = await self.uploadFormData<T>(url, body, {
            headers: config?.headers,
            timeout: config?.timeout,
          });
          return { data };
        }
        const data = await self.post<T>(url, body, {
          headers: config?.headers,
          timeout: config?.timeout,
        });
        return { data };
      },
      async put<T>(url: string, body?: any, config?: any): Promise<{ data: T }> {
        const data = await self.put<T>(url, body, {
          headers: config?.headers,
          timeout: config?.timeout,
        });
        return { data };
      },
      async delete<T>(url: string, config?: any): Promise<{ data: T }> {
        const data = await self.delete<T>(url, {
          headers: config?.headers,
          timeout: config?.timeout,
        });
        return { data };
      },
    };
  }
}

export const apiClient = new ApiClient();
export default apiClient;
