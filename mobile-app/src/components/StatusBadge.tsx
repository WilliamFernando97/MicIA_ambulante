/**
 * StatusBadge - Componente de Estado Visual
 * 
 * Componente reutilizable para mostrar estados con colores e iconos.
 * Adaptado de FrameCaptureApp_codigo para MicIA Multimodal.
 * 
 * Estados soportados:
 * - capturing: Gris - Capturando
 * - compressing: Azul claro - Comprimiendo
 * - uploading: Azul - Subiendo
 * - uploaded: Verde - Subido
 * - pending: Naranja - Pendiente
 * - failed: Rojo - Fallido
 * - cancelled: Gris oscuro - Cancelado
 */

import React from 'react';
import { View, Text, StyleSheet, ViewStyle, TextStyle } from 'react-native';
import { CaptureStatus } from '../types';

// ============================================================================
// TYPES
// ============================================================================

export type BadgeStatus = CaptureStatus | 'cancelled' | 'processing' | 'completed';

export type BadgeSize = 'small' | 'medium' | 'large';

export interface StatusBadgeProps {
  status: BadgeStatus;
  size?: BadgeSize;
  showIcon?: boolean;
  showText?: boolean;
  customText?: string;
  style?: ViewStyle;
  textStyle?: TextStyle;
}

interface StatusConfig {
  color: string;
  backgroundColor: string;
  icon: string;
  text: string;
}

// ============================================================================
// STATUS CONFIGURATIONS
// ============================================================================

const STATUS_CONFIGS: Record<BadgeStatus, StatusConfig> = {
  capturing: {
    color: '#fff',
    backgroundColor: '#6b7280', // Gray
    icon: '📸',
    text: 'Capturando',
  },
  compressing: {
    color: '#fff',
    backgroundColor: '#0ea5e9', // Light blue
    icon: '🗜️',
    text: 'Comprimiendo',
  },
  uploading: {
    color: '#fff',
    backgroundColor: '#3b82f6', // Blue
    icon: '⬆️',
    text: 'Subiendo',
  },
  uploaded: {
    color: '#fff',
    backgroundColor: '#10b981', // Green
    icon: '✅',
    text: 'Subido',
  },
  pending: {
    color: '#fff',
    backgroundColor: '#f59e0b', // Orange
    icon: '⏳',
    text: 'Pendiente',
  },
  failed: {
    color: '#fff',
    backgroundColor: '#ef4444', // Red
    icon: '❌',
    text: 'Fallido',
  },
  cancelled: {
    color: '#fff',
    backgroundColor: '#374151', // Dark gray
    icon: '🚫',
    text: 'Cancelado',
  },
  processing: {
    color: '#fff',
    backgroundColor: '#8b5cf6', // Purple
    icon: '⚙️',
    text: 'Procesando',
  },
  completed: {
    color: '#fff',
    backgroundColor: '#10b981', // Green
    icon: '✅',
    text: 'Completado',
  },
};

const SIZE_CONFIGS: Record<BadgeSize, { paddingH: number; paddingV: number; fontSize: number; borderRadius: number }> = {
  small: {
    paddingH: 6,
    paddingV: 2,
    fontSize: 10,
    borderRadius: 4,
  },
  medium: {
    paddingH: 10,
    paddingV: 5,
    fontSize: 12,
    borderRadius: 6,
  },
  large: {
    paddingH: 14,
    paddingV: 8,
    fontSize: 14,
    borderRadius: 8,
  },
};

// ============================================================================
// COMPONENT
// ============================================================================

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  size = 'medium',
  showIcon = true,
  showText = true,
  customText,
  style,
  textStyle,
}) => {
  const config = STATUS_CONFIGS[status] || STATUS_CONFIGS.pending;
  const sizeConfig = SIZE_CONFIGS[size];

  const displayText = customText || config.text;

  return (
    <View
      style={[
        styles.badge,
        {
          backgroundColor: config.backgroundColor,
          paddingHorizontal: sizeConfig.paddingH,
          paddingVertical: sizeConfig.paddingV,
          borderRadius: sizeConfig.borderRadius,
        },
        style,
      ]}
    >
      <Text
        style={[
          styles.text,
          {
            color: config.color,
            fontSize: sizeConfig.fontSize,
          },
          textStyle,
        ]}
      >
        {showIcon && `${config.icon} `}
        {showText && displayText}
      </Text>
    </View>
  );
};

// ============================================================================
// UTILITY COMPONENTS
// ============================================================================

/**
 * StatusDot - Solo el punto de color (sin texto)
 */
export const StatusDot: React.FC<{
  status: BadgeStatus;
  size?: number;
  style?: ViewStyle;
}> = ({ status, size = 12, style }) => {
  const config = STATUS_CONFIGS[status] || STATUS_CONFIGS.pending;

  return (
    <View
      style={[
        styles.dot,
        {
          width: size,
          height: size,
          borderRadius: size / 2,
          backgroundColor: config.backgroundColor,
        },
        style,
      ]}
    />
  );
};

/**
 * StatusIcon - Solo el icono
 */
export const StatusIcon: React.FC<{
  status: BadgeStatus;
  size?: number;
}> = ({ status, size = 16 }) => {
  const config = STATUS_CONFIGS[status] || STATUS_CONFIGS.pending;

  return (
    <Text style={{ fontSize: size }}>
      {config.icon}
    </Text>
  );
};

/**
 * StatusText - Solo el texto
 */
export const StatusText: React.FC<{
  status: BadgeStatus;
  style?: TextStyle;
  customText?: string;
}> = ({ status, style, customText }) => {
  const config = STATUS_CONFIGS[status] || STATUS_CONFIGS.pending;

  return (
    <Text style={[{ color: config.backgroundColor, fontWeight: '600' }, style]}>
      {customText || config.text}
    </Text>
  );
};

// ============================================================================
// HELPER FUNCTIONS
// ============================================================================

/**
 * Obtiene el color de un estado
 */
export const getStatusColor = (status: BadgeStatus): string => {
  return STATUS_CONFIGS[status]?.backgroundColor || STATUS_CONFIGS.pending.backgroundColor;
};

/**
 * Obtiene el icono de un estado
 */
export const getStatusIcon = (status: BadgeStatus): string => {
  return STATUS_CONFIGS[status]?.icon || STATUS_CONFIGS.pending.icon;
};

/**
 * Obtiene el texto de un estado
 */
export const getStatusText = (status: BadgeStatus): string => {
  return STATUS_CONFIGS[status]?.text || STATUS_CONFIGS.pending.text;
};

/**
 * Obtiene la configuración completa de un estado
 */
export const getStatusConfig = (status: BadgeStatus): StatusConfig => {
  return STATUS_CONFIGS[status] || STATUS_CONFIGS.pending;
};

// ============================================================================
// STYLES
// ============================================================================

const styles = StyleSheet.create({
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    alignSelf: 'flex-start',
  },
  text: {
    fontWeight: '600',
  },
  dot: {
    // Estilos básicos aplicados dinámicamente
  },
});

export default StatusBadge;
