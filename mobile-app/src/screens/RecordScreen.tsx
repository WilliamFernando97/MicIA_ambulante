import React, { useState, useRef, useEffect } from 'react';
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  Alert,
  ActivityIndicator,
} from 'react-native';
import { Camera, CameraType } from 'expo-camera';
import * as Location from 'expo-location';
import { useNavigation } from '@react-navigation/native';
import VideoRecorder, { RecordingResult } from '../components/VideoRecorder';
import UploadProgress from '../components/UploadProgress';
import { uploadService } from '../services/upload';
import { Location as LocationType, UploadProgress as UploadProgressType } from '../types';

const RecordScreen: React.FC = () => {
  const navigation = useNavigation();
  const [hasPermission, setHasPermission] = useState<boolean | null>(null);
  const [hasLocationPermission, setHasLocationPermission] = useState<boolean | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<UploadProgressType | null>(null);
  const [location, setLocation] = useState<LocationType | null>(null);
  const [recordingResult, setRecordingResult] = useState<RecordingResult | null>(null);

  useEffect(() => {
    requestPermissions();
  }, []);

  const requestPermissions = async () => {
    // Request camera permission
    const { status: cameraStatus } = await Camera.requestCameraPermissionsAsync();
    setHasPermission(cameraStatus === 'granted');

    // Request location permission
    const { status: locationStatus } = await Location.requestForegroundPermissionsAsync();
    setHasLocationPermission(locationStatus === 'granted');

    if (cameraStatus !== 'granted') {
      Alert.alert(
        'Permiso Requerido',
        'Se necesita acceso a la cámara para grabar videos'
      );
    }

    if (locationStatus !== 'granted') {
      Alert.alert(
        'Permiso de Ubicación',
        'Se recomienda permitir el acceso a la ubicación para agregar coordenadas GPS a los videos'
      );
    }
  };

  const getCurrentLocation = async (): Promise<LocationType | null> => {
    if (!hasLocationPermission) {
      return null;
    }

    try {
      const loc = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.High,
      });

      return {
        latitude: loc.coords.latitude,
        longitude: loc.coords.longitude,
        accuracy: loc.coords.accuracy || 0,
        timestamp: loc.timestamp,
      };
    } catch (error) {
      console.error('Failed to get location:', error);
      return null;
    }
  };

  const handleRecordingStart = async () => {
    setIsRecording(true);
    const loc = await getCurrentLocation();
    setLocation(loc);
  };

  const handleRecordingStop = (result: RecordingResult) => {
    setIsRecording(false);
    setRecordingResult(result);
    
    // Show upload confirmation
    Alert.alert(
      'Grabación Completada',
      `${result.totalFrames} frames capturados (${(result.totalSizeBytes / 1024 / 1024).toFixed(1)} MB)\n¿Deseas subir ahora?`,
      [
        {
          text: 'Cancelar',
          style: 'cancel',
          onPress: () => setRecordingResult(null),
        },
        {
          text: 'Subir',
          onPress: () => handleUpload(result),
        },
      ]
    );
  };

  const handleUpload = async (result: RecordingResult) => {
    setIsUploading(true);
    setUploadProgress({ loaded: 0, total: 100, percentage: 0 });

    try {
      // Usar el nuevo servicio de upload de sesiones
      await uploadService.uploadSession(
        {
          sessionId: result.sessionId,
          frames: result.frames,
          framesDirectory: result.framesDirectory,
          audioUri: result.audioUri,
          location: location,
          syncTimestamp: result.syncTimestamp,
          sessionType: 'bodycam',
          duration: result.duration,
          totalFrames: result.totalFrames,
          totalSizeBytes: result.totalSizeBytes,
        },
        (progress) => {
          setUploadProgress(progress);
        }
      );

      Alert.alert(
        'Éxito',
        'Sesión subida correctamente',
        [
          {
            text: 'OK',
            onPress: () => {
              setRecordingResult(null);
              setUploadProgress(null);
            },
          },
        ]
      );
    } catch (error: any) {
      Alert.alert(
        'Error',
        error.message || 'No se pudo subir la sesión'
      );
    } finally {
      setIsUploading(false);
    }
  };

  if (hasPermission === null) {
    return (
      <View style={styles.container}>
        <ActivityIndicator size="large" color="#3b82f6" />
        <Text style={styles.loadingText}>Solicitando permisos...</Text>
      </View>
    );
  }

  if (hasPermission === false) {
    return (
      <View style={styles.container}>
        <Text style={styles.errorText}>
          No se tiene acceso a la cámara
        </Text>
        <TouchableOpacity
          style={styles.button}
          onPress={requestPermissions}
        >
          <Text style={styles.buttonText}>Solicitar Permisos</Text>
        </TouchableOpacity>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      {isUploading ? (
        <UploadProgress progress={uploadProgress} />
      ) : (
        <VideoRecorder
          onRecordingStart={handleRecordingStart}
          onRecordingStop={handleRecordingStop}
        />
      )}

      {location && (
        <View style={styles.locationBadge}>
          <Text style={styles.locationText}>
            📍 GPS: {location.latitude.toFixed(6)}, {location.longitude.toFixed(6)}
          </Text>
        </View>
      )}

      {/* Botón de configuración */}
      {!isRecording && !isUploading && (
        <TouchableOpacity
          style={styles.settingsButton}
          onPress={() => navigation.navigate('Settings' as never)}
        >
          <Text style={styles.settingsButtonText}>⚙️</Text>
        </TouchableOpacity>
      )}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#000',
    justifyContent: 'center',
    alignItems: 'center',
  },
  loadingText: {
    color: '#fff',
    marginTop: 16,
    fontSize: 16,
  },
  errorText: {
    color: '#fff',
    fontSize: 18,
    textAlign: 'center',
    marginBottom: 24,
    paddingHorizontal: 32,
  },
  button: {
    backgroundColor: '#3b82f6',
    paddingHorizontal: 24,
    paddingVertical: 12,
    borderRadius: 8,
  },
  buttonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: 'bold',
  },
  locationBadge: {
    position: 'absolute',
    top: 16,
    left: 16,
    right: 16,
    backgroundColor: 'rgba(0, 0, 0, 0.7)',
    padding: 8,
    borderRadius: 8,
  },
  locationText: {
    color: '#fff',
    fontSize: 12,
    textAlign: 'center',
  },
  settingsButton: {
    position: 'absolute',
    top: 16,
    right: 16,
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: 'rgba(0, 0, 0, 0.7)',
    justifyContent: 'center',
    alignItems: 'center',
    zIndex: 10,
  },
  settingsButtonText: {
    fontSize: 24,
  },
});

export default RecordScreen;

