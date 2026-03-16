/**
 * HistoryScreen - Historial de Capturas
 * 
 * Pantalla actualizada para mostrar el historial local de frames y audios.
 * Adaptado de FrameCaptureApp_codigo para MicIA Multimodal.
 * 
 * Características:
 * - Estadísticas en la parte superior
 * - Filtros: Hoy / Esta Semana / Todos
 * - Lista de capturas con estados coloreados
 * - Pull-to-refresh
 * - Acciones: reintentar fallidos, limpiar
 */

import React, { useEffect, useState, useCallback } from 'react';
import {
  View,
  Text,
  FlatList,
  StyleSheet,
  ActivityIndicator,
  RefreshControl,
  TouchableOpacity,
  Alert,
} from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import {
  historyService,
  HistoryItem,
  CaptureStatus,
} from '../services/HistoryService';
import { queueService } from '../services/QueueService';
import { CaptureStats } from '../components/CaptureStats';
import {
  StatusBadge,
  getStatusColor,
  getStatusIcon,
} from '../components/StatusBadge';

// ============================================================================
// TYPES
// ============================================================================

type FilterType = 'today' | 'week' | 'all';

// ============================================================================
// COMPONENT
// ============================================================================

const HistoryScreen: React.FC = () => {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [filter, setFilter] = useState<FilterType>('today');
  const [showStats, setShowStats] = useState(true);

  // Recargar cuando la pantalla recibe foco
  useFocusEffect(
    useCallback(() => {
      loadItems();
    }, [filter])
  );

  const loadItems = async () => {
    try {
      let data: HistoryItem[];

      switch (filter) {
        case 'today':
          data = await historyService.getToday();
          break;
        case 'week':
          data = await historyService.getThisWeek();
          break;
        case 'all':
        default:
          data = await historyService.getAll();
          break;
      }

      setItems(data);
    } catch (error) {
      console.error('[HistoryScreen] Error loading items:', error);
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  };

  const handleRefresh = () => {
    setIsRefreshing(true);
    loadItems();
  };

  const handleFilterChange = (newFilter: FilterType) => {
    setFilter(newFilter);
    setIsLoading(true);
  };

  const handleRetryFailed = async () => {
    Alert.alert(
      'Reintentar Fallidos',
      '¿Deseas reintentar todos los items fallidos?',
      [
        { text: 'Cancelar', style: 'cancel' },
        {
          text: 'Reintentar',
          onPress: async () => {
            const result = await queueService.forceProcess();
            Alert.alert(
              'Resultado',
              `Éxito: ${result.success}\nFallidos: ${result.failed}`
            );
            loadItems();
          },
        },
      ]
    );
  };

  const handleClearUploaded = async () => {
    Alert.alert(
      'Limpiar Subidos',
      '¿Deseas eliminar todos los items subidos exitosamente del historial?',
      [
        { text: 'Cancelar', style: 'cancel' },
        {
          text: 'Limpiar',
          style: 'destructive',
          onPress: async () => {
            const count = await historyService.clearUploaded();
            Alert.alert('Completado', `Se eliminaron ${count} items`);
            loadItems();
          },
        },
      ]
    );
  };

  const handleItemPress = (item: HistoryItem) => {
    const details = [
      `ID: ${item.id}`,
      `Tipo: ${item.type}`,
      `Estado: ${item.status}`,
      `Fecha: ${formatDateTime(item.timestamp)}`,
      item.fileSizeKB ? `Tamaño: ${item.fileSizeKB} KB` : null,
      item.compressedSizeKB ? `Comprimido: ${item.compressedSizeKB} KB` : null,
      item.duration ? `Duración: ${item.duration}ms` : null,
      item.error ? `Error: ${item.error}` : null,
      item.s3Path ? `S3: ${item.s3Path}` : null,
    ].filter(Boolean).join('\n');

    Alert.alert('Detalles', details);
  };

  const formatTime = (timestamp: string): string => {
    try {
      const date = new Date(timestamp);
      return date.toLocaleTimeString('es-ES', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      });
    } catch {
      return timestamp;
    }
  };

  const formatDateTime = (timestamp: string): string => {
    try {
      const date = new Date(timestamp);
      return date.toLocaleString('es-ES', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return timestamp;
    }
  };

  const formatDate = (fecha: string): string => {
    try {
      const [year, month, day] = fecha.split('-');
      return `${day}/${month}/${year}`;
    } catch {
      return fecha;
    }
  };

  const getTypeIcon = (type: string): string => {
    switch (type) {
      case 'frame':
        return '🖼️';
      case 'audio':
        return '🎙️';
      case 'session':
        return '📁';
      default:
        return '📄';
    }
  };

  const renderItem = ({ item }: { item: HistoryItem }) => (
    <TouchableOpacity
      style={styles.itemCard}
      onPress={() => handleItemPress(item)}
      activeOpacity={0.7}
    >
      <View style={styles.itemHeader}>
        <View style={styles.itemTypeContainer}>
          <Text style={styles.itemTypeIcon}>{getTypeIcon(item.type)}</Text>
          <View style={styles.itemIdContainer}>
            <Text style={styles.itemId} numberOfLines={1}>
              {item.id}
            </Text>
            <Text style={styles.itemTime}>
              {formatTime(item.timestamp)} • {formatDate(item.fecha)}
            </Text>
          </View>
        </View>
        <StatusBadge status={item.status} size="small" />
      </View>

      {/* Detalles adicionales */}
      <View style={styles.itemDetails}>
        {item.fileSizeKB && (
          <Text style={styles.detailText}>
            📦 {item.fileSizeKB} KB
            {item.compressedSizeKB && ` → ${item.compressedSizeKB} KB`}
          </Text>
        )}
        {item.duration && (
          <Text style={styles.detailText}>⏱️ {item.duration}ms</Text>
        )}
      </View>

      {/* Error si existe */}
      {item.error && (
        <Text style={styles.errorText} numberOfLines={2}>
          ⚠️ {item.error}
        </Text>
      )}

      {/* S3 path si existe */}
      {item.s3Path && (
        <Text style={styles.s3Text} numberOfLines={1}>
          ☁️ {item.s3Path}
        </Text>
      )}
    </TouchableOpacity>
  );

  const renderHeader = () => (
    <View>
      {/* Estadísticas colapsables */}
      <TouchableOpacity
        style={styles.statsToggle}
        onPress={() => setShowStats(!showStats)}
      >
        <Text style={styles.statsToggleText}>
          {showStats ? '▼ Ocultar Estadísticas' : '▶ Mostrar Estadísticas'}
        </Text>
      </TouchableOpacity>

      {showStats && (
        <CaptureStats
          todayOnly={filter === 'today'}
          expanded={false}
          style={styles.statsContainer}
        />
      )}

      {/* Filtros */}
      <View style={styles.filterContainer}>
        <TouchableOpacity
          style={[
            styles.filterButton,
            filter === 'today' && styles.filterButtonActive,
          ]}
          onPress={() => handleFilterChange('today')}
        >
          <Text
            style={[
              styles.filterButtonText,
              filter === 'today' && styles.filterButtonTextActive,
            ]}
          >
            Hoy
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[
            styles.filterButton,
            filter === 'week' && styles.filterButtonActive,
          ]}
          onPress={() => handleFilterChange('week')}
        >
          <Text
            style={[
              styles.filterButtonText,
              filter === 'week' && styles.filterButtonTextActive,
            ]}
          >
            Esta Semana
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[
            styles.filterButton,
            filter === 'all' && styles.filterButtonActive,
          ]}
          onPress={() => handleFilterChange('all')}
        >
          <Text
            style={[
              styles.filterButtonText,
              filter === 'all' && styles.filterButtonTextActive,
            ]}
          >
            Todos
          </Text>
        </TouchableOpacity>
      </View>

      {/* Acciones */}
      <View style={styles.actionsContainer}>
        <TouchableOpacity
          style={styles.actionButton}
          onPress={handleRetryFailed}
        >
          <Text style={styles.actionButtonText}>🔄 Reintentar Fallidos</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.actionButton, styles.actionButtonDanger]}
          onPress={handleClearUploaded}
        >
          <Text style={styles.actionButtonText}>🗑️ Limpiar Subidos</Text>
        </TouchableOpacity>
      </View>

      {/* Contador */}
      <Text style={styles.countText}>
        {items.length} {items.length === 1 ? 'item' : 'items'}
      </Text>
    </View>
  );

  const renderEmpty = () => (
    <View style={styles.emptyContainer}>
      <Text style={styles.emptyIcon}>📋</Text>
      <Text style={styles.emptyText}>
        {filter === 'today'
          ? 'No hay capturas hoy'
          : filter === 'week'
          ? 'No hay capturas esta semana'
          : 'No hay capturas registradas'}
      </Text>
      <Text style={styles.emptySubtext}>
        Las capturas aparecerán aquí cuando grabes
      </Text>
    </View>
  );

  if (isLoading && items.length === 0) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#3b82f6" />
        <Text style={styles.loadingText}>Cargando historial...</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <FlatList
        data={items}
        renderItem={renderItem}
        keyExtractor={(item) => item.id}
        ListHeaderComponent={renderHeader}
        ListEmptyComponent={renderEmpty}
        contentContainerStyle={styles.listContent}
        refreshControl={
          <RefreshControl
            refreshing={isRefreshing}
            onRefresh={handleRefresh}
            colors={['#3b82f6']}
            tintColor="#3b82f6"
          />
        }
        showsVerticalScrollIndicator={false}
      />
    </View>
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
  listContent: {
    padding: 16,
    paddingBottom: 32,
  },
  // Stats
  statsToggle: {
    padding: 8,
    marginBottom: 8,
  },
  statsToggleText: {
    color: '#64748b',
    fontSize: 12,
  },
  statsContainer: {
    marginBottom: 16,
  },
  // Filters
  filterContainer: {
    flexDirection: 'row',
    marginBottom: 12,
    gap: 8,
  },
  filterButton: {
    flex: 1,
    paddingVertical: 10,
    paddingHorizontal: 12,
    borderRadius: 8,
    backgroundColor: '#1e293b',
    alignItems: 'center',
  },
  filterButtonActive: {
    backgroundColor: '#3b82f6',
  },
  filterButtonText: {
    color: '#94a3b8',
    fontSize: 13,
    fontWeight: '500',
  },
  filterButtonTextActive: {
    color: '#fff',
  },
  // Actions
  actionsContainer: {
    flexDirection: 'row',
    gap: 8,
    marginBottom: 12,
  },
  actionButton: {
    flex: 1,
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderRadius: 6,
    backgroundColor: '#334155',
    alignItems: 'center',
  },
  actionButtonDanger: {
    backgroundColor: 'rgba(239, 68, 68, 0.2)',
  },
  actionButtonText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: '500',
  },
  // Count
  countText: {
    color: '#64748b',
    fontSize: 12,
    marginBottom: 8,
  },
  // Item Card
  itemCard: {
    backgroundColor: '#1e293b',
    borderRadius: 10,
    padding: 14,
    marginBottom: 10,
  },
  itemHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
  },
  itemTypeContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    flex: 1,
    marginRight: 8,
  },
  itemTypeIcon: {
    fontSize: 24,
    marginRight: 10,
  },
  itemIdContainer: {
    flex: 1,
  },
  itemId: {
    fontSize: 13,
    fontWeight: '600',
    color: '#fff',
  },
  itemTime: {
    fontSize: 11,
    color: '#64748b',
    marginTop: 2,
  },
  itemDetails: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    marginTop: 8,
    gap: 12,
  },
  detailText: {
    fontSize: 11,
    color: '#94a3b8',
  },
  errorText: {
    fontSize: 11,
    color: '#ef4444',
    marginTop: 8,
    fontStyle: 'italic',
  },
  s3Text: {
    fontSize: 10,
    color: '#3b82f6',
    marginTop: 6,
  },
  // Empty
  emptyContainer: {
    alignItems: 'center',
    padding: 48,
  },
  emptyIcon: {
    fontSize: 64,
    marginBottom: 16,
  },
  emptyText: {
    fontSize: 16,
    color: '#94a3b8',
    marginBottom: 8,
  },
  emptySubtext: {
    fontSize: 13,
    color: '#64748b',
    textAlign: 'center',
  },
});

export default HistoryScreen;
