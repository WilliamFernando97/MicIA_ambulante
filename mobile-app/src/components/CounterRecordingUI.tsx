/**
 * CounterRecordingUI Component
 * 
 * UI especializada para el modo counter_station.
 * Muestra indicadores de grabación de audio y video sincronizados,
 * nivel de audio en tiempo real, y controles simplificados.
 */

import React, { useState, useEffect, useRef } from 'react';
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  Animated,
  Dimensions,
} from 'react-native';

const { width: SCREEN_WIDTH } = Dimensions.get('window');

// ============================================================================
// INTERFACES
// ============================================================================

interface CounterRecordingUIProps {
  isRecording: boolean;
  duration: number;                    // en segundos
  maxDuration: number;                 // duración máxima en segundos
  locationName: string;                // nombre del counter
  audioLevel: number;                  // nivel de audio 0-100
  isAudioActive: boolean;              // si el audio está grabando
  isVideoActive: boolean;              // si el video está grabando
  onStartRecording: () => void;
  onStopRecording: () => void;
}

// ============================================================================
// COMPONENT
// ============================================================================

const CounterRecordingUI: React.FC<CounterRecordingUIProps> = ({
  isRecording,
  duration,
  maxDuration,
  locationName,
  audioLevel,
  isAudioActive,
  isVideoActive,
  onStartRecording,
  onStopRecording,
}) => {
  // Animaciones
  const pulseAnim = useRef(new Animated.Value(1)).current;
  const audioLevelAnim = useRef(new Animated.Value(0)).current;
  const progressAnim = useRef(new Animated.Value(0)).current;

  // ============================================================================
  // EFFECTS
  // ============================================================================

  // Animación de pulso cuando está grabando
  useEffect(() => {
    if (isRecording) {
      const pulse = Animated.loop(
        Animated.sequence([
          Animated.timing(pulseAnim, {
            toValue: 1.2,
            duration: 500,
            useNativeDriver: true,
          }),
          Animated.timing(pulseAnim, {
            toValue: 1,
            duration: 500,
            useNativeDriver: true,
          }),
        ])
      );
      pulse.start();
      return () => pulse.stop();
    } else {
      pulseAnim.setValue(1);
    }
  }, [isRecording]);

  // Animar nivel de audio
  useEffect(() => {
    Animated.timing(audioLevelAnim, {
      toValue: audioLevel,
      duration: 100,
      useNativeDriver: false,
    }).start();
  }, [audioLevel]);

  // Animar progreso
  useEffect(() => {
    const progress = duration / maxDuration;
    Animated.timing(progressAnim, {
      toValue: progress,
      duration: 200,
      useNativeDriver: false,
    }).start();
  }, [duration, maxDuration]);

  // ============================================================================
  // HELPERS
  // ============================================================================

  const formatDuration = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  const getProgressColor = (): string => {
    const ratio = duration / maxDuration;
    if (ratio < 0.7) return '#22c55e';      // Verde
    if (ratio < 0.9) return '#f59e0b';      // Amarillo
    return '#ef4444';                        // Rojo
  };

  const getAudioLevelColor = (level: number): string => {
    if (level < 30) return '#94a3b8';        // Gris (bajo)
    if (level < 70) return '#22c55e';        // Verde (normal)
    if (level < 90) return '#f59e0b';        // Amarillo (alto)
    return '#ef4444';                         // Rojo (saturando)
  };

  // ============================================================================
  // RENDER
  // ============================================================================

  return (
    <View style={styles.container}>
      {/* Header con ubicación */}
      <View style={styles.header}>
        <View style={styles.locationBadge}>
          <Text style={styles.locationIcon}>🏪</Text>
          <Text style={styles.locationText} numberOfLines={1}>
            {locationName || 'Counter Station'}
          </Text>
        </View>
        
        {/* Status indicators */}
        <View style={styles.statusRow}>
          <View style={[
            styles.statusIndicator,
            isVideoActive ? styles.statusActive : styles.statusInactive,
          ]}>
            <Text style={styles.statusIcon}>📹</Text>
            <Text style={styles.statusText}>Video</Text>
          </View>
          
          <View style={[
            styles.statusIndicator,
            isAudioActive ? styles.statusActive : styles.statusInactive,
          ]}>
            <Text style={styles.statusIcon}>🎤</Text>
            <Text style={styles.statusText}>Audio</Text>
          </View>
        </View>
      </View>

      {/* Recording indicator */}
      {isRecording && (
        <Animated.View
          style={[
            styles.recordingBadge,
            { transform: [{ scale: pulseAnim }] },
          ]}
        >
          <View style={styles.recordingDot} />
          <Text style={styles.recordingText}>
            GRABANDO
          </Text>
        </Animated.View>
      )}

      {/* Timer */}
      <View style={styles.timerContainer}>
        <Text style={[
          styles.timerText,
          isRecording && styles.timerTextRecording,
        ]}>
          {formatDuration(duration)}
        </Text>
        <Text style={styles.timerMax}>
          / {formatDuration(maxDuration)}
        </Text>
      </View>

      {/* Progress bar */}
      <View style={styles.progressContainer}>
        <View style={styles.progressBackground}>
          <Animated.View
            style={[
              styles.progressFill,
              {
                width: progressAnim.interpolate({
                  inputRange: [0, 1],
                  outputRange: ['0%', '100%'],
                }),
                backgroundColor: getProgressColor(),
              },
            ]}
          />
        </View>
      </View>

      {/* Audio level meter */}
      {isRecording && (
        <View style={styles.audioMeterContainer}>
          <Text style={styles.audioMeterLabel}>Nivel de Audio</Text>
          <View style={styles.audioMeterBackground}>
            {/* Barras de nivel */}
            {Array.from({ length: 20 }).map((_, i) => {
              const threshold = (i + 1) * 5;
              return (
                <View
                  key={i}
                  style={[
                    styles.audioMeterBar,
                    {
                      backgroundColor: audioLevel >= threshold
                        ? getAudioLevelColor(threshold)
                        : '#334155',
                    },
                  ]}
                />
              );
            })}
          </View>
          <Text style={styles.audioMeterValue}>{Math.round(audioLevel)}%</Text>
        </View>
      )}

      {/* Record button */}
      <View style={styles.buttonContainer}>
        <TouchableOpacity
          style={[
            styles.recordButton,
            isRecording && styles.recordButtonActive,
          ]}
          onPress={isRecording ? onStopRecording : onStartRecording}
          activeOpacity={0.8}
        >
          <View
            style={[
              styles.recordButtonInner,
              isRecording && styles.recordButtonInnerActive,
            ]}
          />
        </TouchableOpacity>
        
        <Text style={styles.buttonHint}>
          {isRecording ? 'Toca para detener' : 'Toca para iniciar grabación'}
        </Text>
      </View>

      {/* Sync indicator */}
      {isRecording && isAudioActive && isVideoActive && (
        <View style={styles.syncIndicator}>
          <Text style={styles.syncIcon}>🔗</Text>
          <Text style={styles.syncText}>Audio y video sincronizados</Text>
        </View>
      )}

      {/* Warning when approaching max duration */}
      {isRecording && duration >= maxDuration - 60 && (
        <View style={styles.warningBanner}>
          <Text style={styles.warningText}>
            ⚠️ Quedan {maxDuration - duration} segundos
          </Text>
        </View>
      )}
    </View>
  );
};

// ============================================================================
// STYLES
// ============================================================================

const styles = StyleSheet.create({
  container: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: 'rgba(0, 0, 0, 0.4)',
    justifyContent: 'space-between',
    padding: 20,
  },
  
  // Header
  header: {
    marginTop: 20,
  },
  locationBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: 'rgba(30, 41, 59, 0.9)',
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: 24,
    alignSelf: 'flex-start',
  },
  locationIcon: {
    fontSize: 20,
    marginRight: 8,
  },
  locationText: {
    color: '#fff',
    fontSize: 14,
    fontWeight: '600',
    maxWidth: 200,
  },
  statusRow: {
    flexDirection: 'row',
    marginTop: 12,
    gap: 8,
  },
  statusIndicator: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 16,
  },
  statusActive: {
    backgroundColor: 'rgba(34, 197, 94, 0.8)',
  },
  statusInactive: {
    backgroundColor: 'rgba(100, 116, 139, 0.6)',
  },
  statusIcon: {
    fontSize: 14,
    marginRight: 4,
  },
  statusText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: '500',
  },

  // Recording badge
  recordingBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'center',
    backgroundColor: 'rgba(239, 68, 68, 0.95)',
    paddingHorizontal: 20,
    paddingVertical: 10,
    borderRadius: 24,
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
    letterSpacing: 1,
  },

  // Timer
  timerContainer: {
    flexDirection: 'row',
    alignItems: 'baseline',
    justifyContent: 'center',
  },
  timerText: {
    color: '#fff',
    fontSize: 64,
    fontWeight: '200',
    fontVariant: ['tabular-nums'],
  },
  timerTextRecording: {
    color: '#ef4444',
  },
  timerMax: {
    color: '#64748b',
    fontSize: 24,
    fontWeight: '200',
    marginLeft: 8,
  },

  // Progress
  progressContainer: {
    paddingHorizontal: 20,
  },
  progressBackground: {
    height: 6,
    backgroundColor: 'rgba(51, 65, 85, 0.8)',
    borderRadius: 3,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    borderRadius: 3,
  },

  // Audio meter
  audioMeterContainer: {
    alignItems: 'center',
    paddingVertical: 12,
  },
  audioMeterLabel: {
    color: '#94a3b8',
    fontSize: 12,
    marginBottom: 8,
  },
  audioMeterBackground: {
    flexDirection: 'row',
    height: 24,
    gap: 3,
    alignItems: 'flex-end',
  },
  audioMeterBar: {
    width: 12,
    height: 24,
    borderRadius: 2,
  },
  audioMeterValue: {
    color: '#fff',
    fontSize: 12,
    marginTop: 4,
    fontVariant: ['tabular-nums'],
  },

  // Button
  buttonContainer: {
    alignItems: 'center',
    marginBottom: 20,
  },
  recordButton: {
    width: 100,
    height: 100,
    borderRadius: 50,
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    justifyContent: 'center',
    alignItems: 'center',
    borderWidth: 4,
    borderColor: '#fff',
  },
  recordButtonActive: {
    borderColor: '#ef4444',
  },
  recordButtonInner: {
    width: 70,
    height: 70,
    borderRadius: 35,
    backgroundColor: '#ef4444',
  },
  recordButtonInnerActive: {
    borderRadius: 12,
    width: 40,
    height: 40,
  },
  buttonHint: {
    color: '#94a3b8',
    fontSize: 14,
    marginTop: 12,
  },

  // Sync indicator
  syncIndicator: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(34, 197, 94, 0.8)',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
    alignSelf: 'center',
  },
  syncIcon: {
    fontSize: 14,
    marginRight: 6,
  },
  syncText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: '500',
  },

  // Warning
  warningBanner: {
    position: 'absolute',
    bottom: 120,
    left: 20,
    right: 20,
    backgroundColor: 'rgba(245, 158, 11, 0.95)',
    paddingVertical: 12,
    paddingHorizontal: 20,
    borderRadius: 12,
    alignItems: 'center',
  },
  warningText: {
    color: '#fff',
    fontSize: 14,
    fontWeight: '600',
  },
});

export default CounterRecordingUI;

