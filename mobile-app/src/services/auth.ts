import apiClient from './api';
import { storage } from '../utils/storage';
import { LoginRequest, LoginResponse, User } from '../types';

// Modo demo para pruebas locales sin backend
// NOTA: Deshabilitado para pruebas con backend real
const DEMO_MODE = true;  // Activado para pruebas en sitio
const DEMO_USER: User = {
  id: 1,
  username: 'demo',
  email: 'demo@micia.local',
  role: 'operator',
  is_active: true,
  created_at: new Date().toISOString(),
};

export const authService = {
  async login(credentials: LoginRequest): Promise<LoginResponse> {
    // Modo demo: cualquier credencial funciona
    if (DEMO_MODE) {
      console.log('[AuthService] Demo mode - bypassing server authentication');
      
      const demoResponse: LoginResponse = {
        access_token: 'demo-token-' + Date.now(),
        refresh_token: 'demo-refresh-' + Date.now(),
        token_type: 'bearer',
        user: {
          ...DEMO_USER,
          username: credentials.username || 'demo',
        },
      };

      await storage.setAccessToken(demoResponse.access_token);
      await storage.setRefreshToken(demoResponse.refresh_token);
      await storage.setUser(demoResponse.user);

      return demoResponse;
    }

    // Modo producción: autenticación real
    const response = await apiClient.post<LoginResponse>(
      '/auth/login',
      {
        client_id: 'mobile_app',  // Requerido por el modelo Credentials
        username: credentials.username,
        password: credentials.password,
      }
    );

    await storage.setAccessToken(response.access_token);
    await storage.setRefreshToken(response.refresh_token);
    await storage.setUser(response.user);

    return response;
  },

  async logout(): Promise<void> {
    // Nota: El backend no tiene endpoint de logout, solo limpiamos localmente
    try {
      await storage.clearTokens();
      await storage.clearUser();
    } catch (error) {
      console.error('Logout error:', error);
    }
  },

  async getCurrentUser(): Promise<User> {
    // Nota: El backend no tiene endpoint /auth/me, usamos el usuario almacenado
    const storedUser = await storage.getUser();
    if (storedUser) {
      return storedUser;
    }
    throw new Error('No user stored');
  },

  async refreshToken(): Promise<string> {
    if (DEMO_MODE) {
      const newToken = 'demo-token-' + Date.now();
      await storage.setAccessToken(newToken);
      return newToken;
    }

    const refreshToken = await storage.getRefreshToken();
    if (!refreshToken) {
      throw new Error('No refresh token available');
    }

    const response = await apiClient.post<{ access_token: string }>(
      '/auth/refresh-token',
      { 
        client_id: 'mobile_app',
        refresh_token: refreshToken 
      }
    );

    await storage.setAccessToken(response.access_token);
    return response.access_token;
  },

  async checkAuth(): Promise<boolean> {
    const token = await storage.getAccessToken();
    if (!token) {
      return false;
    }

    if (DEMO_MODE) {
      return true;
    }

    try {
      await this.getCurrentUser();
      return true;
    } catch (error) {
      return false;
    }
  },

  // Acceso directo sin credenciales (solo para demo)
  async loginDemo(): Promise<LoginResponse> {
    const demoResponse: LoginResponse = {
      access_token: 'demo-token-' + Date.now(),
      refresh_token: 'demo-refresh-' + Date.now(),
      token_type: 'bearer',
      user: DEMO_USER,
    };

    await storage.setAccessToken(demoResponse.access_token);
    await storage.setRefreshToken(demoResponse.refresh_token);
    await storage.setUser(demoResponse.user);

    return demoResponse;
  },

  isDemoMode(): boolean {
    return DEMO_MODE;
  },
};

export default authService;