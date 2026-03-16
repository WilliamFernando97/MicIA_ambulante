import React, { useState, useRef, useEffect } from 'react';
import { View, Text, TouchableOpacity, StyleSheet, Alert } from 'react-native';
import { Camera, CameraType } from 'expo-camera';
import { Audio } from 'expo-av';
import AsyncStorage from '@react-native-async-storage/async-storage';
import {
  RecordingMode,
  BODYCAM_CONFIG,
  STORAGE_KEYS,
  getActiveConfig,
} from '../config/recording-modes';
import {
  frameCapture,
  CapturedFrame,
  FrameCaptureStats,
  FRAME_CAPTURE_CONFIGS,
} from '../services/FrameCapture';
import { storageMonitor, StorageStatus } from '../services/StorageMonitor';

// ============================================================================
// INTERFACES
// ============================================================================

export interface RecordingResult {
  // NUEVO: frames en lugar de video
  frames: Array<{ path: string; timestamp: number }>;
  framesDirectory: string;
  audioUri?: string;        // Audio separado
  syncTimestamp: number;    // Timestamp de inicio de grabacion
  duration: number;         // Duracion en segundos
  totalFrames: number;
  totalSizeBytes: number;
  sessionId: string;
}

interface VideoRecorderProps {
  onRecordingStart: () => void;
  onRecordingStop: (result: RecordingResult) => void;
  onStorageWarning?: (status: StorageStatus) => void;
  mode?: RecordingMode;
}

// ============================================================================
// COMPONENT
// ============================================================================

const VideoRecorder: React.FC<VideoRecorderProps> = ({
  onRecordingStart,
  onRecordingStop,
  onStorageWarning,
  mode: propMode,
}) => {
  // Refs
  const cameraRef = useRef<Camera>(null);
  const audioRecordingRef = useRef<Audio.Recording | null>(null);
  const recordingIntervalRef = useRef<NodeJS.Timeout | null>(null);
  
  // State
  const [isRecording, setIsRecording] = useState(false);
  const [cameraType, setCameraType] = useState(CameraType.back);
  const [recordingDuration, setRecordingDuration] = useState(0);
  const [recordingMode, setRecordingMode] = useState<RecordingMode>(propMode || BODYCAM_CONFIG);
  const [syncTimestamp, setSyncTimestamp] = useState<number>(0);
  const [audioStatus, setAudioStatus] = useState<'idle' | 'recording' | 'error'>('idle');
  const [frameStats, setFrameStats] = useState<FrameCaptureStats | null>(null);
  const [storageStatus, setStorageStatus] = useState<StorageStatus | null>(null);
  const [sessionId, setSessionId] = useState<string>('');

  // ============================================================================
  // EFFECTS
  // ============================================================================

  useEffect(() => {
    if (!propMode) {
      loadRecordingMode();
    }
    setupAudioMode();
    initializeStorageMonitor();
    
    return () => {
      // Cleanup al desmontar
      storageMonitor.stopMonitoring();
    };
  }, []);

  useEffect(() => {
    // Pasar referencia de camara al servicio de frames cuando cambia
    if (cameraRef.current) {
      frameCapture.setCameraRef(cameraRef.current);
    }
  }, [cameraRef.current]);

  const loadRecordingMode = async () => {
    try {
      const savedMode = await AsyncStorage.getItem(STORAGE_KEYS.RECORDING_MODE);
      if (savedMode) {
        setRecordingMode(JSON.parse(savedMode));
      }
    } catch (error) {
      console.error('Error loading recording mode:', error);
    }
  };

  const setupAudioMode = async () => {
    try {
      await Audio.setAudioModeAsync({
        allowsRecordingIOS: true,
        playsInSilentModeIOS: true,
      });
    } catch (error) {
      console.error('Error setting up audio mode:', error);
    }
  };

  const initializeStorageMonitor = async () => {
    // Monitorear almacenamiento durante grabacion
    storageMonitor.startMonitoring(
      (status) => {
        setStorageStatus(status);
        
        // Si el almacenamiento esta critico (>=90%), detener grabacion
        if (status.isCritical && isRecording) {
          handleStorageCritical(status);
        }
        
        // Notificar al padre si hay warning
        if (status.isWarning && onStorageWarning) {
          onStorageWarning(status);
        }
      },
      5000 // Verificar cada 5 segundos
    );
  };

  const handleStorageCritical = async (status: StorageStatus) => {
    console.warn('Storage critical! Stopping recording...');
    
    Alert.alert(
      'Almacenamiento Lleno',
      `El dispositivo tiene ${status.usedPercentage.toFixed(0)}% de almacenamiento usado. La grabacion se detuvo automaticamente.`,
      [{ text: 'OK' }]
    );
    
    await stopRecording();
  };

  // ============================================================================
  // HELPER FUNCTIONS
  // ============================================================================

  const getMaxDuration = (): number => {
    const config = getActiveConfig(recordingMode);
    return config.maxDuration;
  };

  const isCounterMode = (): boolean => {
    return recordingMode.type === 'counter_station';
  };

  const formatDuration = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  const generateSessionId = (): string => {
    const timestamp = Date.now();
    const random = Math.random().toString(36).substring(2, 8);
    return `session_${timestamp}_${random}`;
  };

  // ============================================================================
  // AUDIO RECORDING (para modo counter_station)
  // ============================================================================

  const startAudioRecording = async (): Promise<boolean> => {
    try {
      const { status } = await Audio.requestPermissionsAsync();
      if (status !== 'granted') {
        Alert.alert('Permiso requerido', 'Se necesita permiso de microfono');
        return false;
      }

      const recording = new Audio.Recording();
      await recording.prepareToRecordAsync({
        android: {
          extension: '.wav',
          outputFormat: Audio.AndroidOutputFormat.DEFAULT,
          audioEncoder: Audio.AndroidAudioEncoder.DEFAULT,
          sampleRate: 44100,
          numberOfChannels: 1,
          bitRate: 128000,
        },
        ios: {
          extension: '.wav',
          audioQuality: Audio.IOSAudioQuality.MAX,
          sampleRate: 44100,
          numberOfChannels: 1,
          bitRate: 128000,
          linearPCMBitDepth: 16,
          linearPCMIsBigEndian: false,
          linearPCMIsFloat: false,
        },
        web: {
          mimeType: 'audio/wav',
          bitsPerSecond: 128000,
        },
      });

      await recording.startAsync();
      audioRecordingRef.current = recording;
      setAudioStatus('recording');
      
      console.log('Audio recording started');
      return true;
    } catch (error) {
      console.error('Error starting audio recording:', error);
      setAudioStatus('error');
      return false;
    }
  };

  const stopAudioRecording = async (): Promise<string | null> => {
    if (!audioRecordingRef.current) {
      return null;
    }

    try {
      await audioRecordingRef.current.stopAndUnloadAsync();
      const uri = audioRecordingRef.current.getURI();
      audioRecordingRef.current = null;
      setAudioStatus('idle');
      
      console.log('Audio recording stopped, URI:', uri);
      return uri;
    } catch (error) {
      console.error('Error stopping audio recording:', error);
      setAudioStatus('error');
      return null;
    }
  };

  // ============================================================================
  // FRAME CAPTURE (NUEVO - Reemplaza video recording)
  // ============================================================================

  const startRecording = async () => {
    if (!cameraRef.current) return;

    // Verificar almacenamiento antes de iniciar
    const storage = await storageMonitor.checkStorage();
    if (storage.isCritical) {
      Alert.alert(
        'Almacenamiento Insuficiente',
        `El dispositivo tiene ${storage.usedPercentage.toFixed(0)}% de almacenamiento usado. Libera espacio antes de grabar.`,
        [{ text: 'OK' }]
      );
      return;
    }

    try {
      // Generar ID de sesion
      const newSessionId = generateSessionId();
      setSessionId(newSessionId);

      // Capturar timestamp de sincronizacion ANTES de iniciar
      const timestamp = Date.now();
      setSyncTimestamp(timestamp);

      // Inicializar captura de frames
      const frameConfig = isCounterMode()
        ? FRAME_CAPTURE_CONFIGS.COUNTER_STATION
        : FRAME_CAPTURE_CONFIGS.STANDARD;
      
      await frameCapture.initializeSession(newSessionId, frameConfig);
      frameCapture.setCameraRef(cameraRef.current);

      // Si es modo counter, iniciar audio primero
      if (isCounterMode()) {
        const audioStarted = await startAudioRecording();
        if (!audioStarted) {
          Alert.alert(
            'Error de Audio',
            'No se pudo iniciar la grabacion de audio. Deseas continuar solo con video?',
            [
              { text: 'Cancelar', style: 'cancel' },
              { text: 'Continuar', onPress: () => startFrameCaptureOnly(timestamp, newSessionId) },
            ]
          );
          return;
        }
      }

      await startFrameCaptureOnly(timestamp, newSessionId);
    } catch (error) {
      console.error('Recording error:', error);
      setIsRecording(false);
      await stopAudioRecording();
      await frameCapture.cleanup();
    }
  };

  const startFrameCaptureOnly = async (timestamp: number, sid: string) => {
    if (!cameraRef.current) return;

    setIsRecording(true);
    onRecordingStart();

    // Iniciar captura de frames
    const started = await frameCapture.startCapture((stats) => {
      setFrameStats(stats);
    });

    if (!started) {
      console.error('Failed to start frame capture');
      setIsRecording(false);
      await stopAudioRecording();
      return;
    }

    // Iniciar contador de duracion
    setRecordingDuration(0);
    recordingIntervalRef.current = setInterval(() => {
      setRecordingDuration((prev) => {
        const newDuration = prev + 1;
        // Auto-stop si se alcanza el maximo
        if (newDuration >= getMaxDuration()) {
          stopRecording();
        }
        return newDuration;
      });
    }, 1000);
  };

  const stopRecording = async () => {
    if (!isRecording) return;

    setIsRecording(false);
    
    // Detener timer
    if (recordingIntervalRef.current) {
      clearInterval(recordingIntervalRef.current);
      recordingIntervalRef.current = null;
    }

    // Detener captura de frames
    const frames = await frameCapture.stopCapture();
    const uploadData = await frameCapture.prepareForUpload();

    // Detener audio si es modo counter
    let audioUri: string | undefined;
    if (isCounterMode()) {
      const uri = await stopAudioRecording();
      if (uri) {
        audioUri = uri;
      }
    }

    // Guardar metadata para recovery offline
    await frameCapture.saveMetadataForOffline();

    // Crear resultado
    if (uploadData) {
      const result: RecordingResult = {
        frames: uploadData.framesMetadata,
        framesDirectory: uploadData.framesDirectory,
        audioUri,
        syncTimestamp,
        duration: recordingDuration,
        totalFrames: uploadData.totalFrames,
        totalSizeBytes: uploadData.totalSizeBytes,
        sessionId,
      };

      onRecordingStop(result);
    }
  };

  // ============================================================================
  // CAMERA CONTROLS
  // ============================================================================

  const toggleCameraType = () => {
    if (!isCounterMode()) {
      setCameraType((current) =>
        current === CameraType.back ? CameraType.front : CameraType.back
      );
    }
  };

  // ============================================================================
  // RENDER
  // ============================================================================

  return (
    <View style={styles.container}>
      <Camera
        ref={cameraRef}
        style={styles.camera}
        type={cameraType}
        ratio="16:9"
      >
        <View style={styles.overlay}>
          {/* Mode indicator */}
          <View style={styles.modeIndicator}>
            <Text style={styles.modeText}>
              {isCounterMode() ? 'Counter' : 'Bodycam'}
            </Text>
            {isCounterMode() && (
              <Text style={styles.modeSubtext}>Frames + Audio sync</Text>
            )}
          </View>

          {/* Storage warning */}
          {storageStatus?.isWarning && (
            <View style={styles.storageWarning}>
              <Text style={styles.storageWarningText}>
                Almacenamiento: {storageStatus.usedPercentage.toFixed(0)}%
              </Text>
            </View>
          )}

          {/* Recording indicator */}
          {isRecording && (
            <View style={styles.recordingContainer}>
              <View style={styles.recordingIndicator}>
                <View style={styles.recordingDot} />
                <Text style={styles.recordingText}>
                  REC {formatDuration(recordingDuration)}
                </Text>
                {isCounterMode() && audioStatus === 'recording' && (
                  <View style={styles.audioIndicator}>
                    <Text style={styles.audioIndicatorText}>MIC</Text>
                  </View>
                )}
              </View>

              {/* Frame stats */}
              {frameStats && (
                <View style={styles.frameStats}>
                  <Text style={styles.frameStatsText}>
                    {frameStats.framesCaptures} frames | {(frameStats.totalSizeBytes / 1024 / 1024).toFixed(1)} MB
                  </Text>
                </View>
              )}
            </View>
          )}

          {/* Max duration warning */}
          {isRecording && recordingDuration >= getMaxDuration() - 30 && (
            <View style={styles.warningBadge}>
              <Text style={styles.warningText}>
                {getMaxDuration() - recordingDuration}s restantes
              </Text>
            </View>
          )}

          {/* Controls */}
          <View style={styles.controls}>
            {!isRecording && !isCounterMode() && (
              <TouchableOpacity
                style={styles.flipButton}
                onPress={toggleCameraType}
              >
                <Text style={styles.flipButtonText}>FLIP</Text>
              </TouchableOpacity>
            )}

            {!isRecording && isCounterMode() && (
              <View style={styles.placeholder} />
            )}

            <TouchableOpacity
              style={[
                styles.recordButton,
                isRecording && styles.recordButtonActive,
              ]}
              onPress={isRecording ? stopRecording : startRecording}
            >
              <View
                style={[
                  styles.recordButtonInner,
                  isRecording && styles.recordButtonInnerActive,
                ]}
              />
            </TouchableOpacity>

            <View style={styles.placeholder} />
          </View>
        </View>
      </Camera>
    </View>
  );
};

// ============================================================================
// STYLES
// ============================================================================

const styles = StyleSheet.create({
  container: {
    flex: 1,
    width: '100%',
  },
  camera: {
    flex: 1,
  },
  overlay: {
    flex: 1,
    backgroundColor: 'transparent',
    justifyContent: 'space-between',
  },
  modeIndicator: {
    alignSelf: 'flex-start',
    backgroundColor: 'rgba(0, 0, 0, 0.6)',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 16,
    marginTop: 16,
    marginLeft: 16,
  },
  modeText: {
    color: '#fff',
    fontSize: 14,
    fontWeight: '600',
  },
  modeSubtext: {
    color: '#94a3b8',
    fontSize: 10,
    marginTop: 2,
  },
  storageWarning: {
    alignSelf: 'flex-end',
    backgroundColor: 'rgba(245, 158, 11, 0.9)',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 16,
    marginTop: 16,
    marginRight: 16,
  },
  storageWarningText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: '600',
  },
  recordingContainer: {
    alignItems: 'center',
  },
  recordingIndicator: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'center',
    backgroundColor: 'rgba(239, 68, 68, 0.9)',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
  },
  recordingDot: {
    width: 12,
    height: 12,
    borderRadius: 6,
    backgroundColor: '#fff',
    marginRight: 8,
  },
  recordingText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: 'bold',
  },
  audioIndicator: {
    marginLeft: 8,
    backgroundColor: 'rgba(255, 255, 255, 0.3)',
    borderRadius: 12,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  audioIndicatorText: {
    fontSize: 10,
    color: '#fff',
    fontWeight: 'bold',
  },
  frameStats: {
    marginTop: 8,
    backgroundColor: 'rgba(0, 0, 0, 0.6)',
    paddingHorizontal: 12,
    paddingVertical: 4,
    borderRadius: 12,
  },
  frameStatsText: {
    color: '#94a3b8',
    fontSize: 11,
  },
  warningBadge: {
    alignSelf: 'center',
    backgroundColor: 'rgba(245, 158, 11, 0.9)',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 16,
    marginTop: 8,
  },
  warningText: {
    color: '#fff',
    fontSize: 14,
    fontWeight: '600',
  },
  controls: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 32,
    paddingBottom: 32,
  },
  flipButton: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: 'rgba(255, 255, 255, 0.3)',
    justifyContent: 'center',
    alignItems: 'center',
  },
  flipButtonText: {
    fontSize: 12,
    fontWeight: 'bold',
    color: '#fff',
  },
  recordButton: {
    width: 80,
    height: 80,
    borderRadius: 40,
    backgroundColor: 'rgba(255, 255, 255, 0.3)',
    justifyContent: 'center',
    alignItems: 'center',
    borderWidth: 4,
    borderColor: '#fff',
  },
  recordButtonActive: {
    borderColor: '#ef4444',
  },
  recordButtonInner: {
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: '#ef4444',
  },
  recordButtonInnerActive: {
    borderRadius: 8,
    width: 40,
    height: 40,
  },
  placeholder: {
    width: 56,
  },
});

export default VideoRecorder;
