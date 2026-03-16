import AsyncStorage from '@react-native-async-storage/async-storage';

const STORAGE_KEYS = {
  ACCESS_TOKEN: '@vllm_access_token',
  REFRESH_TOKEN: '@vllm_refresh_token',
  USER: '@vllm_user',
  PENDING_UPLOADS: '@vllm_pending_uploads',
  SERVER_URL: '@micia_server_url',
};

export const storage = {
  // Token management
  async setAccessToken(token: string): Promise<void> {
    await AsyncStorage.setItem(STORAGE_KEYS.ACCESS_TOKEN, token);
  },

  async getAccessToken(): Promise<string | null> {
    return await AsyncStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN);
  },

  async setRefreshToken(token: string): Promise<void> {
    await AsyncStorage.setItem(STORAGE_KEYS.REFRESH_TOKEN, token);
  },

  async getRefreshToken(): Promise<string | null> {
    return await AsyncStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN);
  },

  async clearTokens(): Promise<void> {
    await AsyncStorage.multiRemove([
      STORAGE_KEYS.ACCESS_TOKEN,
      STORAGE_KEYS.REFRESH_TOKEN,
    ]);
  },

  // User management
  async setUser(user: any): Promise<void> {
    await AsyncStorage.setItem(STORAGE_KEYS.USER, JSON.stringify(user));
  },

  async getUser(): Promise<any | null> {
    const user = await AsyncStorage.getItem(STORAGE_KEYS.USER);
    return user ? JSON.parse(user) : null;
  },

  async clearUser(): Promise<void> {
    await AsyncStorage.removeItem(STORAGE_KEYS.USER);
  },

  // Pending uploads management (for offline support)
  async addPendingUpload(upload: any): Promise<void> {
    const pending = await this.getPendingUploads();
    pending.push(upload);
    await AsyncStorage.setItem(
      STORAGE_KEYS.PENDING_UPLOADS,
      JSON.stringify(pending)
    );
  },

  async getPendingUploads(): Promise<any[]> {
    const pending = await AsyncStorage.getItem(STORAGE_KEYS.PENDING_UPLOADS);
    return pending ? JSON.parse(pending) : [];
  },

  async removePendingUpload(uploadId: string): Promise<void> {
    const pending = await this.getPendingUploads();
    const filtered = pending.filter((u) => u.id !== uploadId);
    await AsyncStorage.setItem(
      STORAGE_KEYS.PENDING_UPLOADS,
      JSON.stringify(filtered)
    );
  },

  async clearPendingUploads(): Promise<void> {
    await AsyncStorage.removeItem(STORAGE_KEYS.PENDING_UPLOADS);
  },

  // Server URL management
  async setServerUrl(url: string): Promise<void> {
    await AsyncStorage.setItem(STORAGE_KEYS.SERVER_URL, url);
  },

  async getServerUrl(): Promise<string | null> {
    return await AsyncStorage.getItem(STORAGE_KEYS.SERVER_URL);
  },

  async clearServerUrl(): Promise<void> {
    await AsyncStorage.removeItem(STORAGE_KEYS.SERVER_URL);
  },

  // Clear all data
  async clearAll(): Promise<void> {
    await AsyncStorage.clear();
  },
};

