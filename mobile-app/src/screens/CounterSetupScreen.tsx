import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  ScrollView,
  TextInput,
  Alert,
  FlatList,
  ActivityIndicator,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import {
  COUNTER_STATION_CONFIG,
  STORAGE_KEYS,
  PredefinedLocation,
  PREDEFINED_LOCATIONS,
  CounterStationConfig,
} from '../config/recording-modes';
import apiClient from '../services/api';

const CounterSetupScreen: React.FC = () => {
  const navigation = useNavigation<any>();
  
  // Estados
  const [locations, setLocations] = useState<PredefinedLocation[]>(PREDEFINED_LOCATIONS);
  const [selectedLocation, setSelectedLocation] = useState<PredefinedLocation | null>(null);
  const [customLocationId, setCustomLocationId] = useState('');
  const [customLocationName, setCustomLocationName] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isCustomMode, setIsCustomMode] = useState(false);
  const [savedConfig, setSavedConfig] = useState<CounterStationConfig | null>(null);

  // Cargar ubicaciones desde API y configuración guardada
  useEffect(() => {
    loadLocations();
    loadSavedConfig();
  }, []);

  const loadLocations = async () => {
    setIsLoading(true);
    try {
      // Intentar cargar ubicaciones desde la API (si el endpoint existe)
      // NOTA: El endpoint /locations no existe actualmente en el backend
      // Por ahora usamos ubicaciones predefinidas
      // TODO: Implementar endpoint /api/locations en el backend cuando sea necesario
      console.log('[CounterSetup] Usando ubicaciones predefinidas (endpoint no disponible)');
    } catch (error) {
      // Si falla, usar ubicaciones predefinidas
      console.log('Usando ubicaciones predefinidas');
    } finally {
      setIsLoading(false);
    }
  };

  const loadSavedConfig = async () => {
    try {
      const savedMode = await AsyncStorage.getItem(STORAGE_KEYS.RECORDING_MODE);
      if (savedMode) {
        const mode = JSON.parse(savedMode);
        if (mode.type === 'counter_station' && mode.counter_station) {
          setSavedConfig(mode.counter_station);
          
          // Buscar si la ubicación guardada está en la lista
          const found = locations.find(l => l.id === mode.counter_station.locationId);
          if (found) {
            setSelectedLocation(found);
          } else if (mode.counter_station.locationId) {
            // Es una ubicación personalizada
            setIsCustomMode(true);
            setCustomLocationId(mode.counter_station.locationId);
            setCustomLocationName(mode.counter_station.locationName || '');
          }
        }
      }
    } catch (error) {
      console.error('Error loading saved config:', error);
    }
  };

  const handleSelectLocation = (location: PredefinedLocation) => {
    setSelectedLocation(location);
    setIsCustomMode(false);
    setCustomLocationId('');
    setCustomLocationName('');
  };

  const handleCustomMode = () => {
    setIsCustomMode(true);
    setSelectedLocation(null);
  };

  const handleSave = async () => {
    let locationId: string;
    let locationName: string;

    if (isCustomMode) {
      if (!customLocationId.trim() || !customLocationName.trim()) {
        Alert.alert('Error', 'Debes ingresar el ID y nombre de la ubicación');
        return;
      }
      locationId = customLocationId.trim().toLowerCase().replace(/\s+/g, '_');
      locationName = customLocationName.trim();
    } else if (selectedLocation) {
      locationId = selectedLocation.id;
      locationName = selectedLocation.name;
    } else {
      Alert.alert('Error', 'Selecciona una ubicación');
      return;
    }

    // Crear configuración actualizada
    const updatedConfig = {
      ...COUNTER_STATION_CONFIG,
      counter_station: {
        ...COUNTER_STATION_CONFIG.counter_station!,
        locationId,
        locationName,
      },
    };

    try {
      await AsyncStorage.setItem(
        STORAGE_KEYS.RECORDING_MODE,
        JSON.stringify(updatedConfig)
      );
      await AsyncStorage.setItem(
        STORAGE_KEYS.SELECTED_LOCATION,
        JSON.stringify({ id: locationId, name: locationName })
      );

      Alert.alert(
        'Configuración Guardada',
        `Ubicación: ${locationName}`,
        [
          {
            text: 'OK',
            onPress: () => navigation.goBack(),
          },
        ]
      );
    } catch (error) {
      console.error('Error saving config:', error);
      Alert.alert('Error', 'No se pudo guardar la configuración');
    }
  };

  const renderLocationItem = ({ item }: { item: PredefinedLocation }) => (
    <TouchableOpacity
      style={[
        styles.locationCard,
        selectedLocation?.id === item.id && styles.locationCardSelected,
      ]}
      onPress={() => handleSelectLocation(item)}
    >
      <View style={styles.locationIcon}>
        <Text style={styles.locationIconText}>
          {item.type === 'farmacia' ? '💊' : item.type === 'bodega' ? '📦' : '🏪'}
        </Text>
      </View>
      <View style={styles.locationInfo}>
        <Text style={styles.locationName}>{item.name}</Text>
        <Text style={styles.locationAddress}>{item.address}</Text>
        <Text style={styles.locationId}>ID: {item.id}</Text>
      </View>
      <View style={[
        styles.locationRadio,
        selectedLocation?.id === item.id && styles.locationRadioSelected,
      ]}>
        {selectedLocation?.id === item.id && (
          <View style={styles.locationRadioInner} />
        )}
      </View>
    </TouchableOpacity>
  );

  return (
    <View style={styles.container}>
      {/* Header */}
      <View style={styles.header}>
        <TouchableOpacity
          style={styles.backButton}
          onPress={() => navigation.goBack()}
        >
          <Text style={styles.backButtonText}>← Volver</Text>
        </TouchableOpacity>
        <Text style={styles.headerTitle}>Configurar Counter</Text>
        <Text style={styles.headerSubtitle}>
          Selecciona la ubicación del punto de venta
        </Text>
      </View>

      <ScrollView style={styles.content}>
        {/* Lista de ubicaciones predefinidas */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Ubicaciones Disponibles</Text>
          
          {isLoading ? (
            <ActivityIndicator size="large" color="#3b82f6" />
          ) : (
            <FlatList
              data={locations}
              renderItem={renderLocationItem}
              keyExtractor={(item) => item.id}
              scrollEnabled={false}
            />
          )}
        </View>

        {/* Opción personalizada */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Ubicación Personalizada</Text>
          
          <TouchableOpacity
            style={[
              styles.customCard,
              isCustomMode && styles.customCardSelected,
            ]}
            onPress={handleCustomMode}
          >
            <View style={styles.locationIcon}>
              <Text style={styles.locationIconText}>✏️</Text>
            </View>
            <View style={styles.locationInfo}>
              <Text style={styles.locationName}>Ingresar manualmente</Text>
              <Text style={styles.locationAddress}>
                Si tu ubicación no está en la lista
              </Text>
            </View>
            <View style={[
              styles.locationRadio,
              isCustomMode && styles.locationRadioSelected,
            ]}>
              {isCustomMode && <View style={styles.locationRadioInner} />}
            </View>
          </TouchableOpacity>

          {isCustomMode && (
            <View style={styles.customInputs}>
              <Text style={styles.inputLabel}>ID de ubicación</Text>
              <TextInput
                style={styles.input}
                placeholder="ej: farmacia_norte_caja1"
                placeholderTextColor="#64748b"
                value={customLocationId}
                onChangeText={setCustomLocationId}
                autoCapitalize="none"
              />
              
              <Text style={styles.inputLabel}>Nombre de ubicación</Text>
              <TextInput
                style={styles.input}
                placeholder="ej: Farmacia Norte - Caja 1"
                placeholderTextColor="#64748b"
                value={customLocationName}
                onChangeText={setCustomLocationName}
              />
            </View>
          )}
        </View>

        {/* Configuración actual */}
        {savedConfig && savedConfig.locationId && (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Configuración Actual</Text>
            <View style={styles.currentConfig}>
              <Text style={styles.currentConfigText}>
                📍 {savedConfig.locationName || savedConfig.locationId}
              </Text>
            </View>
          </View>
        )}
      </ScrollView>

      {/* Botón guardar */}
      <View style={styles.footer}>
        <TouchableOpacity
          style={[
            styles.saveButton,
            (!selectedLocation && !isCustomMode) && styles.saveButtonDisabled,
          ]}
          onPress={handleSave}
          disabled={!selectedLocation && !isCustomMode}
        >
          <Text style={styles.saveButtonText}>💾 Guardar Configuración</Text>
        </TouchableOpacity>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0f172a',
  },
  header: {
    padding: 16,
    paddingTop: 48,
    backgroundColor: '#1e293b',
  },
  backButton: {
    marginBottom: 8,
  },
  backButtonText: {
    color: '#3b82f6',
    fontSize: 16,
  },
  headerTitle: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#fff',
  },
  headerSubtitle: {
    fontSize: 14,
    color: '#94a3b8',
    marginTop: 4,
  },
  content: {
    flex: 1,
  },
  section: {
    padding: 16,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#fff',
    marginBottom: 12,
  },
  locationCard: {
    backgroundColor: '#1e293b',
    borderRadius: 12,
    padding: 16,
    marginBottom: 8,
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 2,
    borderColor: 'transparent',
  },
  locationCardSelected: {
    borderColor: '#3b82f6',
    backgroundColor: '#1e3a5f',
  },
  customCard: {
    backgroundColor: '#1e293b',
    borderRadius: 12,
    padding: 16,
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 2,
    borderColor: 'transparent',
  },
  customCardSelected: {
    borderColor: '#22c55e',
    backgroundColor: '#14532d',
  },
  locationIcon: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: '#334155',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 12,
  },
  locationIconText: {
    fontSize: 24,
  },
  locationInfo: {
    flex: 1,
  },
  locationName: {
    fontSize: 14,
    fontWeight: '600',
    color: '#fff',
  },
  locationAddress: {
    fontSize: 12,
    color: '#94a3b8',
    marginTop: 2,
  },
  locationId: {
    fontSize: 10,
    color: '#64748b',
    marginTop: 4,
    fontFamily: 'monospace',
  },
  locationRadio: {
    width: 24,
    height: 24,
    borderRadius: 12,
    borderWidth: 2,
    borderColor: '#475569',
    justifyContent: 'center',
    alignItems: 'center',
  },
  locationRadioSelected: {
    borderColor: '#3b82f6',
  },
  locationRadioInner: {
    width: 12,
    height: 12,
    borderRadius: 6,
    backgroundColor: '#3b82f6',
  },
  customInputs: {
    marginTop: 16,
  },
  inputLabel: {
    fontSize: 14,
    color: '#94a3b8',
    marginBottom: 8,
  },
  input: {
    backgroundColor: '#1e293b',
    borderRadius: 8,
    padding: 12,
    color: '#fff',
    fontSize: 14,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#334155',
  },
  currentConfig: {
    backgroundColor: '#1e293b',
    borderRadius: 8,
    padding: 12,
    borderLeftWidth: 4,
    borderLeftColor: '#22c55e',
  },
  currentConfigText: {
    color: '#94a3b8',
    fontSize: 14,
  },
  footer: {
    padding: 16,
    backgroundColor: '#1e293b',
    borderTopWidth: 1,
    borderTopColor: '#334155',
  },
  saveButton: {
    backgroundColor: '#3b82f6',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
  },
  saveButtonDisabled: {
    backgroundColor: '#475569',
  },
  saveButtonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
});

export default CounterSetupScreen;

