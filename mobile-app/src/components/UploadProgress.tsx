import React from 'react';
import { View, Text, StyleSheet, ActivityIndicator } from 'react-native';
import { UploadProgress as UploadProgressType } from '../types';

interface UploadProgressProps {
  progress: UploadProgressType | null;
}

const UploadProgress: React.FC<UploadProgressProps> = ({ progress }) => {
  const formatBytes = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <View style={styles.container}>
      <View style={styles.content}>
        <ActivityIndicator size="large" color="#3b82f6" />
        
        <Text style={styles.title}>Subiendo Video</Text>

        {progress && (
          <>
            <View style={styles.progressBar}>
              <View
                style={[
                  styles.progressFill,
                  { width: `${progress.percentage}%` },
                ]}
              />
            </View>

            <Text style={styles.percentage}>{progress.percentage}%</Text>

            <Text style={styles.details}>
              {formatBytes(progress.loaded)} / {formatBytes(progress.total)}
            </Text>
          </>
        )}

        <Text style={styles.message}>
          Por favor espera mientras se sube el video...
        </Text>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#000',
    padding: 32,
  },
  content: {
    alignItems: 'center',
    width: '100%',
  },
  title: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#fff',
    marginTop: 24,
    marginBottom: 32,
  },
  progressBar: {
    width: '100%',
    height: 8,
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    borderRadius: 4,
    overflow: 'hidden',
    marginBottom: 16,
  },
  progressFill: {
    height: '100%',
    backgroundColor: '#3b82f6',
    borderRadius: 4,
  },
  percentage: {
    fontSize: 32,
    fontWeight: 'bold',
    color: '#fff',
    marginBottom: 8,
  },
  details: {
    fontSize: 14,
    color: '#9ca3af',
    marginBottom: 24,
  },
  message: {
    fontSize: 16,
    color: '#d1d5db',
    textAlign: 'center',
  },
});

export default UploadProgress;

