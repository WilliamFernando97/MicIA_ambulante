/**
 * SettingsScreen - Pantalla de Configuración
 * 
 * Pantalla actualizada con configuración de dispositivo e intervalo.
 * Adaptado de FrameCaptureApp_codigo para MicIA Multimodal.
 * 
 * Características:
 * - Configuración de modo de grabación
 * - Información del dispositivo (nombre editable)
 * - Intervalo de captura configurable
 * - Zona peligrosa (reset)
 */

import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ScrollView,
  Switch,
  Alert,
  ActivityIndicator,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import {
  RecordingMode,
  BODYCAM_CONFIG,
  COUNTER_STATION_CONFIG,
  STORAGE_KEYS,
  validateCounterConfig,
} from '../config/recording-modes';
import {
  deviceService,
  DeviceInfo,
  DeviceSettings,
} from '../services/DeviceService';
import { historyService } from '../services/HistoryService';
import { queueService } from '../services/QueueService';
import apiClient from '../services/api';

// ============================================================================
// COMPONENT
// ============================================================================

const SettingsScreen: React.FC = () => {
  const navigation = useNavigation<any>();
  
  // Estado del modo de grabación
  const [recordingMode, setRecordingMode] = useState<RecordingMode>(BODYCAM_CONFIG);
  const [isCounterConfigured, setIsCounterConfigured] = useState(false);
  const [locationName, setLocationName] = useState<string>('');
  
  // Estado del dispositivo (NUEVO)
  const [deviceInfo, setDeviceInfo] = useState<DeviceInfo | null>(null);
  const [deviceSettings, setDeviceSettings] = useState<DeviceSettings | null>(null);
  const [newDeviceName, setNewDeviceName] = useState('');
  const [captureIntervalSeconds, setCaptureIntervalSeconds] = useState('30');
  
  // Estado del servidor
  const [serverUrl, setServerUrl] = useState(apiClient.getBaseURL());
  const [isSavingUrl, setIsSavingUrl] = useState(false);
  const [serverStatus, setServerStatus] = useState<'unknown' | 'ok' | 'error'>('unknown');

  // Estados de UI
  const [isLoading, setIsLoading] = useState(true);
  const [isSavingName, setIsSavingName] = useState(false);
  const [isSavingInterval, setIsSavingInterval] = useState(false);

  // Cargar configuración guardada
  useEffect(() => {
    loadAllConfig();
  }, []);

  const loadAllConfig = async () => {
    setIsLoading(true);
    try {
      await loadRecordingConfig();

      setServerUrl(apiClient.getBaseURL());
      handleTestConnection(apiClient.getBaseURL());

      const info = await deviceService.getDeviceInfo();
      setDeviceInfo(info);
      if (info) {
        setNewDeviceName(info.deviceName);
      }

      const settings = await deviceService.getSettings();
      setDeviceSettings(settings);
      setCaptureIntervalSeconds(Math.round(settings.captureIntervalMs / 1000).toString());
    } catch (error) {
      console.error('[SettingsScreen] Error loading config:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const loadRecordingConfig = async () => {
    try {
      const savedMode = await AsyncStorage.getItem(STORAGE_KEYS.RECORDING_MODE);
      
      if (savedMode) {
        const mode = JSON.parse(savedMode) as RecordingMode;
        setRecordingMode(mode);
        
        if (mode.type === 'counter_station' && mode.counter_station) {
          setIsCounterConfigured(validateCounterConfig(mode.counter_station));
          setLocationName(mode.counter_station.locationName || '');
        }
      }
    } catch (error) {
      console.error('Error loading saved config:', error);
    }
  };

  const saveConfig = async (mode: RecordingMode) => {
    try {
      await AsyncStorage.setItem(STORAGE_KEYS.RECORDING_MODE, JSON.stringify(mode));
      setRecordingMode(mode);
    } catch (error) {
      console.error('Error saving config:', error);
      Alert.alert('Error', 'No se pudo guardar la configuración');
    }
  };

  const handleModeChange = (isCounterMode: boolean) => {
    if (isCounterMode) {
      if (!isCounterConfigured) {
        Alert.alert(
          'Configuración Requerida',
          'Primero debes configurar la ubicación del counter.',
          [
            { text: 'Cancelar', style: 'cancel' },
            { 
              text: 'Configurar', 
              onPress: () => navigation.navigate('CounterSetup'),
            },
          ]
        );
        return;
      }
      saveConfig(COUNTER_STATION_CONFIG);
    } else {
      saveConfig(BODYCAM_CONFIG);
    }
  };

  const handleCounterSetup = () => {
    navigation.navigate('CounterSetup');
  };

  // =========================================================================
  // DEVICE NAME HANDLERS
  // =========================================================================

  const handleSaveDeviceName = async () => {
    const trimmedName = newDeviceName.trim();
    
    if (!trimmedName) {
      Alert.alert('Error', 'El nombre no puede estar vacío');
      return;
    }

    if (trimmedName.length < 3) {
      Alert.alert('Error', 'El nombre debe tener al menos 3 caracteres');
      return;
    }

    if (trimmedName === deviceInfo?.deviceName) {
      Alert.alert('Información', 'El nombre no ha cambiado');
      return;
    }

    setIsSavingName(true);
    try {
      if (deviceInfo) {
        await deviceService.updateDeviceName(trimmedName);
      } else {
        await deviceService.registerDevice(trimmedName);
      }
      
      const updatedInfo = await deviceService.getDeviceInfo();
      setDeviceInfo(updatedInfo);
      
      Alert.alert('Guardado', 'Nombre del dispositivo actualizado');
    } catch (error: any) {
      Alert.alert('Error', error.message || 'No se pudo guardar el nombre');
    } finally {
      setIsSavingName(false);
    }
  };

  // =========================================================================
  // CAPTURE INTERVAL HANDLERS
  // =========================================================================

  const handleSaveInterval = async () => {
    const seconds = parseFloat(captureIntervalSeconds);
    
    if (isNaN(seconds) || seconds <= 0) {
      Alert.alert('Error', 'Por favor ingresa un número válido');
      return;
    }
    
    if (seconds < 4) {
      Alert.alert('Error', 'El intervalo mínimo es de 4 segundos');
      return;
    }
    
    if (seconds > 300) {
      Alert.alert('Error', 'El intervalo máximo es de 5 minutos (300 segundos)');
      return;
    }

    setIsSavingInterval(true);
    try {
      const savedSeconds = await deviceService.setCaptureIntervalSeconds(seconds);
      setCaptureIntervalSeconds(savedSeconds.toString());
      
      const settings = await deviceService.getSettings();
      setDeviceSettings(settings);
      
      Alert.alert('Guardado', `Intervalo de captura: ${savedSeconds} segundos`);
    } catch (error: any) {
      Alert.alert('Error', error.message || 'No se pudo guardar el intervalo');
    } finally {
      setIsSavingInterval(false);
    }
  };

  // =========================================================================
  // SERVER URL HANDLERS
  // =========================================================================

  const handleTestConnection = async (url: string) => {
    setServerStatus('unknown');
    try {
      const testUrl = url.replace(/\/+$/, '');
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 5000);
      const resp = await fetch(`${testUrl}/health`, { signal: controller.signal });
      clearTimeout(timeout);
      setServerStatus(resp.ok ? 'ok' : 'error');
      return resp.ok;
    } catch {
      setServerStatus('error');
      return false;
    }
  };

  const handleSaveServerUrl = async () => {
    const trimmed = serverUrl.trim();
    if (!trimmed) {
      Alert.alert('Error', 'La URL del servidor no puede estar vacia');
      return;
    }

    if (!trimmed.startsWith('http://') && !trimmed.startsWith('https://')) {
      Alert.alert('Error', 'La URL debe comenzar con http:// o https://');
      return;
    }

    setIsSavingUrl(true);
    try {
      const reachable = await handleTestConnection(trimmed);
      if (!reachable) {
        Alert.alert(
          'Servidor no accesible',
          `No se pudo conectar a ${trimmed}/health. ¿Guardar de todas formas?`,
          [
            { text: 'Cancelar', style: 'cancel', onPress: () => setIsSavingUrl(false) },
            {
              text: 'Guardar',
              onPress: async () => {
                await apiClient.updateServerUrl(trimmed);
                setIsSavingUrl(false);
                Alert.alert('Guardado', 'URL actualizada (servidor no verificado)');
              },
            },
          ],
        );
        return;
      }

      await apiClient.updateServerUrl(trimmed);
      Alert.alert('Guardado', 'Servidor conectado correctamente');
    } catch (e: any) {
      Alert.alert('Error', e.message || 'No se pudo guardar la URL');
    } finally {
      setIsSavingUrl(false);
    }
  };

  // =========================================================================
  // DANGER ZONE HANDLERS
  // =========================================================================

  const handleClearHistory = async () => {
    Alert.alert(
      'Limpiar Historial',
      '¿Estás seguro? Se eliminará todo el historial de capturas.',
      [
        { text: 'Cancelar', style: 'cancel' },
        {
          text: 'Limpiar',
          style: 'destructive',
          onPress: async () => {
            const count = await historyService.clearAll();
            Alert.alert('Completado', `Se eliminaron ${count} registros`);
          },
        },
      ]
    );
  };

  const handleClearQueue = async () => {
    Alert.alert(
      'Limpiar Cola',
      '¿Estás seguro? Se eliminarán todos los items pendientes.',
      [
        { text: 'Cancelar', style: 'cancel' },
        {
          text: 'Limpiar',
          style: 'destructive',
          onPress: async () => {
            const count = await queueService.clearAll();
            Alert.alert('Completado', `Se eliminaron ${count} items de la cola`);
          },
        },
      ]
    );
  };

  const handleResetDevice = async () => {
    Alert.alert(
      'Resetear Dispositivo',
      '¿Estás seguro? Se borrará toda la información local del dispositivo.',
      [
        { text: 'Cancelar', style: 'cancel' },
        {
          text: 'Resetear',
          style: 'destructive',
          onPress: async () => {
            await deviceService.clearDevice();
            await deviceService.resetSettings();
            setDeviceInfo(null);
            setNewDeviceName('');
            
            const settings = await deviceService.getSettings();
            setDeviceSettings(settings);
            setCaptureIntervalSeconds('30');
            
            Alert.alert('Completado', 'Dispositivo reseteado');
          },
        },
      ]
    );
  };

  // =========================================================================
  // RENDER
  // =========================================================================

  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#3b82f6" />
        <Text style={styles.loadingText}>Cargando configuración...</Text>
      </View>
    );
  }

  return (
    <ScrollView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.headerTitle}>Configuración</Text>
        <Text style={styles.headerSubtitle}>MicIA Multimodal</Text>
      </View>

      {/* ================================================================= */}
      {/* SECCIÓN: SERVIDOR API */}
      {/* ================================================================= */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>🌐 Servidor API</Text>

        <View style={styles.inputCard}>
          <Text style={styles.inputLabel}>URL actual</Text>
          <Text style={styles.currentValue}>{apiClient.getBaseURL()}</Text>

          <View style={{flexDirection: 'row', alignItems: 'center', marginBottom: 8}}>
            <View style={{
              width: 10, height: 10, borderRadius: 5, marginRight: 8,
              backgroundColor: serverStatus === 'ok' ? '#22c55e' : serverStatus === 'error' ? '#ef4444' : '#64748b',
            }} />
            <Text style={{color: '#94a3b8', fontSize: 12}}>
              {serverStatus === 'ok' ? 'Conectado' : serverStatus === 'error' ? 'No accesible' : 'Sin verificar'}
            </Text>
          </View>

          <Text style={styles.inputLabel}>Nueva URL del servidor</Text>
          <TextInput
            style={styles.input}
            placeholder="http://192.168.x.x:8000"
            placeholderTextColor="#64748b"
            value={serverUrl}
            onChangeText={setServerUrl}
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="url"
            editable={!isSavingUrl}
          />
          <Text style={styles.inputHint}>Incluir http:// y puerto (ej: :8000)</Text>

          <View style={{flexDirection: 'row', gap: 8, marginTop: 12}}>
            <TouchableOpacity
              style={[styles.saveButton, {flex: 1, backgroundColor: '#334155'}]}
              onPress={() => handleTestConnection(serverUrl.trim())}
            >
              <Text style={styles.saveButtonText}>PROBAR</Text>
            </TouchableOpacity>

            <TouchableOpacity
              style={[
                styles.saveButton,
                {flex: 2},
                (!serverUrl.trim() || isSavingUrl) && styles.buttonDisabled,
              ]}
              onPress={handleSaveServerUrl}
              disabled={!serverUrl.trim() || isSavingUrl}
            >
              {isSavingUrl ? (
                <ActivityIndicator color="#fff" size="small" />
              ) : (
                <Text style={styles.saveButtonText}>GUARDAR URL</Text>
              )}
            </TouchableOpacity>
          </View>
        </View>
      </View>

      {/* ================================================================= */}
      {/* SECCIÓN: INFORMACIÓN DEL DISPOSITIVO */}
      {/* ================================================================= */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>📱 Información del Dispositivo</Text>
        
        <View style={styles.infoCard}>
          {deviceInfo ? (
            <>
              <View style={styles.infoRow}>
                <Text style={styles.infoLabel}>ID del Dispositivo</Text>
                <Text style={styles.infoValue} numberOfLines={1}>
                  {deviceInfo.deviceId.slice(0, 8)}...
                </Text>
              </View>
              <View style={styles.infoRow}>
                <Text style={styles.infoLabel}>Modelo</Text>
                <Text style={styles.infoValue}>{deviceInfo.modelName}</Text>
              </View>
              <View style={styles.infoRow}>
                <Text style={styles.infoLabel}>Sistema</Text>
                <Text style={styles.infoValue}>
                  {deviceInfo.osName} {deviceInfo.osVersion}
                </Text>
              </View>
              <View style={styles.infoRow}>
                <Text style={styles.infoLabel}>Registrado</Text>
                <Text style={styles.infoValue}>
                  {new Date(deviceInfo.registeredAt).toLocaleDateString('es-ES')}
                </Text>
              </View>
            </>
          ) : (
            <Text style={styles.notRegisteredText}>
              Dispositivo no registrado. Ingresa un nombre para registrarlo.
            </Text>
          )}
        </View>

        {/* Cambiar nombre */}
        <View style={styles.inputCard}>
          <Text style={styles.inputLabel}>
            {deviceInfo ? 'Cambiar Nombre' : 'Registrar Dispositivo'}
          </Text>
          
          {deviceInfo && (
            <Text style={styles.currentValue}>{deviceInfo.deviceName}</Text>
          )}
          
          <TextInput
            style={styles.input}
            placeholder="Ej: Farmacia-Caja1"
            placeholderTextColor="#64748b"
            value={newDeviceName}
            onChangeText={setNewDeviceName}
            autoCapitalize="words"
            autoCorrect={false}
            maxLength={30}
            editable={!isSavingName}
          />
          <Text style={styles.inputHint}>{newDeviceName.length}/30 caracteres</Text>

          <TouchableOpacity
            style={[
              styles.saveButton,
              (!newDeviceName.trim() || isSavingName) && styles.buttonDisabled,
            ]}
            onPress={handleSaveDeviceName}
            disabled={!newDeviceName.trim() || isSavingName}
          >
            {isSavingName ? (
              <ActivityIndicator color="#fff" size="small" />
            ) : (
              <Text style={styles.saveButtonText}>
                💾 {deviceInfo ? 'GUARDAR CAMBIOS' : 'REGISTRAR'}
              </Text>
            )}
          </TouchableOpacity>
        </View>
      </View>

      {/* ================================================================= */}
      {/* SECCIÓN: INTERVALO DE CAPTURA */}
      {/* ================================================================= */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>⏱️ Intervalo de Captura</Text>
        
        <View style={styles.inputCard}>
          <Text style={styles.inputLabel}>Intervalo actual</Text>
          <Text style={styles.currentValue}>
            {deviceSettings ? `${deviceSettings.captureIntervalMs / 1000} segundos` : '30 segundos'}
          </Text>
          
          <Text style={styles.inputLabel}>Nuevo intervalo (segundos)</Text>
          <TextInput
            style={styles.input}
            placeholder="Ej: 30"
            placeholderTextColor="#64748b"
            value={captureIntervalSeconds}
            onChangeText={(text) => {
              const cleaned = text.replace(/[^0-9.]/g, '');
              setCaptureIntervalSeconds(cleaned);
            }}
            keyboardType="numeric"
            editable={!isSavingInterval}
          />
          <Text style={styles.inputHint}>Mínimo: 4 segundos • Máximo: 300 segundos</Text>

          <TouchableOpacity
            style={[
              styles.saveButton,
              (!captureIntervalSeconds.trim() || isSavingInterval) && styles.buttonDisabled,
            ]}
            onPress={handleSaveInterval}
            disabled={!captureIntervalSeconds.trim() || isSavingInterval}
          >
            {isSavingInterval ? (
              <ActivityIndicator color="#fff" size="small" />
            ) : (
              <Text style={styles.saveButtonText}>💾 GUARDAR INTERVALO</Text>
            )}
          </TouchableOpacity>
        </View>
      </View>

      {/* ================================================================= */}
      {/* SECCIÓN: MODO DE GRABACIÓN */}
      {/* ================================================================= */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>🎥 Modo de Grabación</Text>
        
        {/* Bodycam Option */}
        <TouchableOpacity
          style={[
            styles.modeCard,
            recordingMode.type === 'bodycam' && styles.modeCardSelected,
          ]}
          onPress={() => handleModeChange(false)}
        >
          <View style={styles.modeHeader}>
            <Text style={styles.modeIcon}>📹</Text>
            <View style={styles.modeInfo}>
              <Text style={styles.modeTitle}>Bodycam (Móvil)</Text>
              <Text style={styles.modeDescription}>
                Para operadores de campo. Captura GPS automático.
              </Text>
            </View>
            <View style={[
              styles.modeRadio,
              recordingMode.type === 'bodycam' && styles.modeRadioSelected,
            ]}>
              {recordingMode.type === 'bodycam' && (
                <View style={styles.modeRadioInner} />
              )}
            </View>
          </View>
        </TouchableOpacity>

        {/* Counter Station Option */}
        <TouchableOpacity
          style={[
            styles.modeCard,
            recordingMode.type === 'counter_station' && styles.modeCardSelected,
          ]}
          onPress={() => handleModeChange(true)}
        >
          <View style={styles.modeHeader}>
            <Text style={styles.modeIcon}>🏪</Text>
            <View style={styles.modeInfo}>
              <Text style={styles.modeTitle}>Counter Station</Text>
              <Text style={styles.modeDescription}>
                Tablet fija en punto de venta. Audio + Video sincronizados.
              </Text>
            </View>
            <View style={[
              styles.modeRadio,
              recordingMode.type === 'counter_station' && styles.modeRadioSelected,
            ]}>
              {recordingMode.type === 'counter_station' && (
                <View style={styles.modeRadioInner} />
              )}
            </View>
          </View>

          {recordingMode.type === 'counter_station' && (
            <View style={styles.modeDetails}>
              <Text style={styles.detailText}>
                • Ubicación: {locationName || 'No configurada'}
              </Text>
            </View>
          )}

          <TouchableOpacity
            style={styles.configButton}
            onPress={handleCounterSetup}
          >
            <Text style={styles.configButtonText}>
              {isCounterConfigured ? '⚙️ Modificar Configuración' : '⚙️ Configurar Ubicación'}
            </Text>
          </TouchableOpacity>
        </TouchableOpacity>
      </View>

      {/* ================================================================= */}
      {/* SECCIÓN: ZONA PELIGROSA */}
      {/* ================================================================= */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>⚠️ Zona Peligrosa</Text>
        
        <TouchableOpacity
          style={styles.dangerButton}
          onPress={handleClearHistory}
        >
          <Text style={styles.dangerButtonText}>🗑️ Limpiar Historial</Text>
        </TouchableOpacity>
        
        <TouchableOpacity
          style={[styles.dangerButton, { marginTop: 8 }]}
          onPress={handleClearQueue}
        >
          <Text style={styles.dangerButtonText}>📤 Limpiar Cola de Subida</Text>
        </TouchableOpacity>
        
        <TouchableOpacity
          style={[styles.dangerButton, styles.dangerButtonCritical, { marginTop: 8 }]}
          onPress={handleResetDevice}
        >
          <Text style={styles.dangerButtonText}>🔄 Resetear Dispositivo</Text>
        </TouchableOpacity>
        
        <Text style={styles.dangerHint}>
          Estas acciones no se pueden deshacer
        </Text>
      </View>

      {/* ================================================================= */}
      {/* SECCIÓN: ACERCA DE */}
      {/* ================================================================= */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>ℹ️ Acerca de</Text>
        <View style={styles.aboutCard}>
          <Text style={styles.aboutText}>MicIA Multimodal v2.0.0</Text>
          <Text style={styles.aboutText}>
            Análisis inteligente de interacciones audio + video
          </Text>
          <Text style={styles.aboutTextSmall}>© 2025-2026 - Farmacia MIA</Text>
        </View>
      </View>

      <View style={styles.bottomSpacer} />
    </ScrollView>
  );
};

// ============================================================================
// STYLES
// ============================================================================

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0f172a',
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#0f172a',
  },
  loadingText: {
    color: '#94a3b8',
    marginTop: 16,
    fontSize: 14,
  },
  header: {
    padding: 24,
    paddingTop: 48,
    backgroundColor: '#1e293b',
  },
  headerTitle: {
    fontSize: 28,
    fontWeight: 'bold',
    color: '#fff',
  },
  headerSubtitle: {
    fontSize: 14,
    color: '#94a3b8',
    marginTop: 4,
  },
  section: {
    padding: 16,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: '600',
    color: '#fff',
    marginBottom: 12,
  },
  // Info Card
  infoCard: {
    backgroundColor: '#1e293b',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
  },
  infoRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 8,
    borderBottomWidth: 1,
    borderBottomColor: '#334155',
  },
  infoLabel: {
    fontSize: 14,
    color: '#94a3b8',
  },
  infoValue: {
    fontSize: 14,
    color: '#fff',
    fontWeight: '500',
    flex: 1,
    textAlign: 'right',
    marginLeft: 8,
  },
  notRegisteredText: {
    fontSize: 14,
    color: '#f59e0b',
    fontStyle: 'italic',
    textAlign: 'center',
    paddingVertical: 8,
  },
  // Input Card
  inputCard: {
    backgroundColor: '#1e293b',
    borderRadius: 12,
    padding: 16,
  },
  inputLabel: {
    fontSize: 14,
    fontWeight: '600',
    color: '#94a3b8',
    marginBottom: 4,
    marginTop: 8,
  },
  currentValue: {
    fontSize: 16,
    color: '#fff',
    fontWeight: 'bold',
    marginBottom: 12,
    paddingVertical: 8,
    paddingHorizontal: 12,
    backgroundColor: '#0f172a',
    borderRadius: 8,
  },
  input: {
    backgroundColor: '#0f172a',
    borderWidth: 2,
    borderColor: '#334155',
    borderRadius: 8,
    padding: 12,
    fontSize: 16,
    color: '#fff',
  },
  inputHint: {
    fontSize: 11,
    color: '#64748b',
    marginTop: 4,
    textAlign: 'right',
  },
  saveButton: {
    backgroundColor: '#3b82f6',
    borderRadius: 8,
    padding: 14,
    alignItems: 'center',
    marginTop: 12,
  },
  saveButtonText: {
    color: '#fff',
    fontSize: 14,
    fontWeight: 'bold',
  },
  buttonDisabled: {
    backgroundColor: '#475569',
    opacity: 0.6,
  },
  // Mode Cards
  modeCard: {
    backgroundColor: '#1e293b',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    borderWidth: 2,
    borderColor: 'transparent',
  },
  modeCardSelected: {
    borderColor: '#3b82f6',
    backgroundColor: '#1e3a5f',
  },
  modeHeader: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  modeIcon: {
    fontSize: 32,
    marginRight: 12,
  },
  modeInfo: {
    flex: 1,
  },
  modeTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#fff',
  },
  modeDescription: {
    fontSize: 12,
    color: '#94a3b8',
    marginTop: 2,
  },
  modeRadio: {
    width: 24,
    height: 24,
    borderRadius: 12,
    borderWidth: 2,
    borderColor: '#475569',
    justifyContent: 'center',
    alignItems: 'center',
  },
  modeRadioSelected: {
    borderColor: '#3b82f6',
  },
  modeRadioInner: {
    width: 12,
    height: 12,
    borderRadius: 6,
    backgroundColor: '#3b82f6',
  },
  modeDetails: {
    marginTop: 12,
    paddingTop: 12,
    borderTopWidth: 1,
    borderTopColor: '#334155',
  },
  detailText: {
    fontSize: 12,
    color: '#94a3b8',
    marginBottom: 4,
  },
  configButton: {
    backgroundColor: '#334155',
    padding: 12,
    borderRadius: 8,
    marginTop: 12,
    alignItems: 'center',
  },
  configButtonText: {
    color: '#3b82f6',
    fontSize: 14,
    fontWeight: '500',
  },
  // Danger Zone
  dangerButton: {
    backgroundColor: 'rgba(239, 68, 68, 0.15)',
    borderRadius: 8,
    padding: 14,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: 'rgba(239, 68, 68, 0.3)',
  },
  dangerButtonCritical: {
    backgroundColor: 'rgba(239, 68, 68, 0.25)',
    borderColor: '#ef4444',
  },
  dangerButtonText: {
    color: '#ef4444',
    fontSize: 14,
    fontWeight: '600',
  },
  dangerHint: {
    fontSize: 11,
    color: '#64748b',
    textAlign: 'center',
    marginTop: 8,
    fontStyle: 'italic',
  },
  // About
  aboutCard: {
    backgroundColor: '#1e293b',
    borderRadius: 12,
    padding: 16,
    alignItems: 'center',
  },
  aboutText: {
    fontSize: 14,
    color: '#94a3b8',
    marginBottom: 4,
  },
  aboutTextSmall: {
    fontSize: 12,
    color: '#64748b',
    marginTop: 8,
  },
  bottomSpacer: {
    height: 32,
  },
});

export default SettingsScreen;
