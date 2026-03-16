/**
 * CaptureStats - Dashboard de Estadísticas
 * 
 * Componente que muestra estadísticas de capturas en formato de cards.
 * Adaptado de FrameCaptureApp_codigo para MicIA Multimodal.
 * 
 * Características:
 * - Cards con total, subidos, pendientes, fallidos
 * - Colores por estado
 * - Tamaño total y comprimido
 * - Porcentaje de ahorro
 */

import React, { useEffect, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ActivityIndicator,
  TouchableOpacity,
  ViewStyle,
} from 'react-native';
import { historyService, HistoryStats } from '../services/HistoryService';
import { queueService, QueueStats } from '../services/QueueService';
import { getStatusColor } from './StatusBadge';

// ============================================================================
// TYPES
// ============================================================================

export interface CaptureStatsProps {
  /** Filtro de fecha (YYYY-MM-DD) */
  fecha?: string;
  /** Solo mostrar estadísticas de hoy */
  todayOnly?: boolean;
  /** Mostrar estadísticas de la cola */
  showQueueStats?: boolean;
  /** Mostrar detalles expandidos */
  expanded?: boolean;
  /** Callback al presionar una card */
  onStatPress?: (statType: string) => void;
  /** Estilo contenedor */
  style?: ViewStyle;
}

interface StatCard {
  id: string;
  label: string;
  value: number;
  icon: string;
  color: string;
}

// ============================================================================
// COMPONENT
// ============================================================================

export const CaptureStats: React.FC<CaptureStatsProps> = ({
  fecha,
  todayOnly = true,
  showQueueStats = true,
  expanded = false,
  onStatPress,
  style,
}) => {
  const [historyStats, setHistoryStats] = useState<HistoryStats | null>(null);
  const [queueStats, setQueueStats] = useState<QueueStats | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    loadStats();
  }, [fecha, todayOnly]);

  const loadStats = async () => {
    setIsLoading(true);
    try {
      // Cargar estadísticas del historial
      let hStats: HistoryStats;
      if (fecha) {
        hStats = await historyService.getStats({ fecha });
      } else if (todayOnly) {
        hStats = await historyService.getTodayStats();
      } else {
        hStats = await historyService.getStats();
      }
      setHistoryStats(hStats);

      // Cargar estadísticas de la cola
      if (showQueueStats) {
        const qStats = queueService.getStats();
        setQueueStats(qStats);
      }
    } catch (error) {
      console.error('[CaptureStats] Error loading stats:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleRefresh = () => {
    loadStats();
  };

  if (isLoading) {
    return (
      <View style={[styles.container, styles.loadingContainer, style]}>
        <ActivityIndicator size="small" color="#3b82f6" />
        <Text style={styles.loadingText}>Cargando estadísticas...</Text>
      </View>
    );
  }

  if (!historyStats) {
    return (
      <View style={[styles.container, styles.errorContainer, style]}>
        <Text style={styles.errorText}>No se pudieron cargar las estadísticas</Text>
        <TouchableOpacity onPress={handleRefresh} style={styles.retryButton}>
          <Text style={styles.retryButtonText}>Reintentar</Text>
        </TouchableOpacity>
      </View>
    );
  }

  // Preparar cards principales
  const mainCards: StatCard[] = [
    {
      id: 'total',
      label: 'Total',
      value: historyStats.total,
      icon: '📊',
      color: '#6b7280',
    },
    {
      id: 'uploaded',
      label: 'Subidos',
      value: historyStats.byStatus.uploaded,
      icon: '✅',
      color: getStatusColor('uploaded'),
    },
    {
      id: 'pending',
      label: 'Pendientes',
      value: historyStats.byStatus.pending + (queueStats?.pending || 0),
      icon: '⏳',
      color: getStatusColor('pending'),
    },
    {
      id: 'failed',
      label: 'Fallidos',
      value: historyStats.byStatus.failed + (queueStats?.failed || 0),
      icon: '❌',
      color: getStatusColor('failed'),
    },
  ];

  // Cards por tipo (si expanded)
  const typeCards: StatCard[] = expanded ? [
    {
      id: 'frames',
      label: 'Frames',
      value: historyStats.byType.frame,
      icon: '🖼️',
      color: '#8b5cf6',
    },
    {
      id: 'audio',
      label: 'Audios',
      value: historyStats.byType.audio,
      icon: '🎙️',
      color: '#ec4899',
    },
    {
      id: 'sessions',
      label: 'Sesiones',
      value: historyStats.byType.session,
      icon: '📁',
      color: '#14b8a6',
    },
  ] : [];

  const handleCardPress = (cardId: string) => {
    if (onStatPress) {
      onStatPress(cardId);
    }
  };

  return (
    <View style={[styles.container, style]}>
      {/* Header con refresh */}
      <View style={styles.header}>
        <Text style={styles.headerTitle}>
          {todayOnly ? '📅 Estadísticas de Hoy' : '📊 Estadísticas'}
        </Text>
        <TouchableOpacity onPress={handleRefresh} style={styles.refreshButton}>
          <Text style={styles.refreshIcon}>🔄</Text>
        </TouchableOpacity>
      </View>

      {/* Cards principales */}
      <View style={styles.cardsContainer}>
        {mainCards.map((card) => (
          <TouchableOpacity
            key={card.id}
            style={styles.card}
            onPress={() => handleCardPress(card.id)}
            activeOpacity={0.7}
          >
            <Text style={styles.cardIcon}>{card.icon}</Text>
            <Text style={[styles.cardValue, { color: card.color }]}>
              {card.value}
            </Text>
            <Text style={styles.cardLabel}>{card.label}</Text>
          </TouchableOpacity>
        ))}
      </View>

      {/* Cards por tipo (expandido) */}
      {expanded && typeCards.length > 0 && (
        <>
          <Text style={styles.sectionTitle}>Por Tipo</Text>
          <View style={styles.cardsContainer}>
            {typeCards.map((card) => (
              <TouchableOpacity
                key={card.id}
                style={[styles.card, styles.cardSmall]}
                onPress={() => handleCardPress(card.id)}
                activeOpacity={0.7}
              >
                <Text style={styles.cardIconSmall}>{card.icon}</Text>
                <Text style={[styles.cardValueSmall, { color: card.color }]}>
                  {card.value}
                </Text>
                <Text style={styles.cardLabelSmall}>{card.label}</Text>
              </TouchableOpacity>
            ))}
          </View>
        </>
      )}

      {/* Estadísticas de almacenamiento */}
      {expanded && historyStats.totalSizeKB > 0 && (
        <View style={styles.storageContainer}>
          <Text style={styles.sectionTitle}>Almacenamiento</Text>
          <View style={styles.storageRow}>
            <View style={styles.storageItem}>
              <Text style={styles.storageLabel}>Original</Text>
              <Text style={styles.storageValue}>
                {formatSize(historyStats.totalSizeKB)}
              </Text>
            </View>
            <View style={styles.storageDivider} />
            <View style={styles.storageItem}>
              <Text style={styles.storageLabel}>Comprimido</Text>
              <Text style={styles.storageValue}>
                {formatSize(historyStats.compressedSizeKB)}
              </Text>
            </View>
            <View style={styles.storageDivider} />
            <View style={styles.storageItem}>
              <Text style={styles.storageLabel}>Ahorro</Text>
              <Text style={[styles.storageValue, styles.savingsText]}>
                {historyStats.savingsPercent}%
              </Text>
            </View>
          </View>
        </View>
      )}

      {/* Cola de pendientes */}
      {showQueueStats && queueStats && queueStats.total > 0 && (
        <View style={styles.queueContainer}>
          <View style={styles.queueHeader}>
            <Text style={styles.queueIcon}>📤</Text>
            <Text style={styles.queueTitle}>Cola de Subida</Text>
          </View>
          <Text style={styles.queueText}>
            {queueStats.pending} pendiente{queueStats.pending !== 1 ? 's' : ''} • 
            {queueStats.uploading > 0 ? ` ${queueStats.uploading} subiendo • ` : ' '}
            {queueStats.failed > 0 ? `${queueStats.failed} fallido${queueStats.failed !== 1 ? 's' : ''}` : ''}
          </Text>
        </View>
      )}
    </View>
  );
};

// ============================================================================
// COMPACT VERSION
// ============================================================================

/**
 * CaptureStatsCompact - Versión compacta para mostrar en headers
 */
export const CaptureStatsCompact: React.FC<{
  style?: ViewStyle;
  onPress?: () => void;
}> = ({ style, onPress }) => {
  const [counts, setCounts] = useState({ total: 0, pending: 0, failed: 0 });

  useEffect(() => {
    loadCounts();
  }, []);

  const loadCounts = async () => {
    try {
      const counts = await historyService.getCounts();
      setCounts(counts);
    } catch (error) {
      console.error('[CaptureStatsCompact] Error:', error);
    }
  };

  return (
    <TouchableOpacity
      style={[styles.compactContainer, style]}
      onPress={onPress}
      activeOpacity={0.7}
    >
      <Text style={styles.compactItem}>
        📊 {counts.total}
      </Text>
      {counts.pending > 0 && (
        <Text style={[styles.compactItem, styles.compactPending]}>
          ⏳ {counts.pending}
        </Text>
      )}
      {counts.failed > 0 && (
        <Text style={[styles.compactItem, styles.compactFailed]}>
          ❌ {counts.failed}
        </Text>
      )}
    </TouchableOpacity>
  );
};

// ============================================================================
// HELPERS
// ============================================================================

const formatSize = (kb: number): string => {
  if (kb < 1024) return `${kb} KB`;
  const mb = kb / 1024;
  if (mb < 1024) return `${mb.toFixed(1)} MB`;
  const gb = mb / 1024;
  return `${gb.toFixed(2)} GB`;
};

// ============================================================================
// STYLES
// ============================================================================

const styles = StyleSheet.create({
  container: {
    backgroundColor: '#1e293b',
    borderRadius: 12,
    padding: 16,
  },
  loadingContainer: {
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 100,
  },
  loadingText: {
    color: '#94a3b8',
    marginTop: 8,
    fontSize: 12,
  },
  errorContainer: {
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 100,
  },
  errorText: {
    color: '#ef4444',
    fontSize: 14,
    marginBottom: 12,
  },
  retryButton: {
    backgroundColor: '#334155',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 6,
  },
  retryButtonText: {
    color: '#3b82f6',
    fontSize: 14,
    fontWeight: '600',
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 16,
  },
  headerTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#fff',
  },
  refreshButton: {
    padding: 4,
  },
  refreshIcon: {
    fontSize: 18,
  },
  cardsContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    marginHorizontal: -4,
  },
  card: {
    flex: 1,
    minWidth: '22%',
    backgroundColor: '#0f172a',
    borderRadius: 8,
    padding: 12,
    margin: 4,
    alignItems: 'center',
  },
  cardSmall: {
    padding: 8,
  },
  cardIcon: {
    fontSize: 24,
    marginBottom: 4,
  },
  cardIconSmall: {
    fontSize: 18,
    marginBottom: 2,
  },
  cardValue: {
    fontSize: 24,
    fontWeight: 'bold',
  },
  cardValueSmall: {
    fontSize: 18,
    fontWeight: 'bold',
  },
  cardLabel: {
    fontSize: 11,
    color: '#94a3b8',
    marginTop: 2,
  },
  cardLabelSmall: {
    fontSize: 10,
    color: '#94a3b8',
    marginTop: 1,
  },
  sectionTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: '#94a3b8',
    marginTop: 16,
    marginBottom: 8,
  },
  storageContainer: {
    marginTop: 8,
  },
  storageRow: {
    flexDirection: 'row',
    backgroundColor: '#0f172a',
    borderRadius: 8,
    padding: 12,
  },
  storageItem: {
    flex: 1,
    alignItems: 'center',
  },
  storageDivider: {
    width: 1,
    backgroundColor: '#334155',
    marginHorizontal: 8,
  },
  storageLabel: {
    fontSize: 11,
    color: '#64748b',
    marginBottom: 4,
  },
  storageValue: {
    fontSize: 14,
    fontWeight: '600',
    color: '#fff',
  },
  savingsText: {
    color: '#10b981',
  },
  queueContainer: {
    backgroundColor: '#0f172a',
    borderRadius: 8,
    padding: 12,
    marginTop: 12,
    borderLeftWidth: 3,
    borderLeftColor: '#f59e0b',
  },
  queueHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 4,
  },
  queueIcon: {
    fontSize: 16,
    marginRight: 6,
  },
  queueTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: '#fff',
  },
  queueText: {
    fontSize: 12,
    color: '#94a3b8',
  },
  // Compact styles
  compactContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: 'rgba(30, 41, 59, 0.8)',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 16,
  },
  compactItem: {
    fontSize: 12,
    color: '#fff',
    marginHorizontal: 4,
  },
  compactPending: {
    color: '#f59e0b',
  },
  compactFailed: {
    color: '#ef4444',
  },
});

export default CaptureStats;
