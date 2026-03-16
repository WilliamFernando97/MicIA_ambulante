#!/usr/bin/env python3
"""
Script de validación: Verifica sincronización entre data_visualization_node.py y chart_catalog.py
"""

import sys
from pathlib import Path

# Agregar path del proyecto
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from chart_catalog import CHART_CATALOG_FIXED, ChartType, ChartCategory

# ===============================================================
# MAPEO DE FUNCIONES DEL NODO A GRÁFICOS DEL CATÁLOGO
# ===============================================================

NODE_TO_CATALOG_MAPPING = {
    # CATEGORÍA 1: DISPONIBILIDAD DE PRODUCTOS
    "product_availability": {
        "pie_disponibilidad_productos": {
            "node_function": None,  # ❌ NO EXISTE
            "status": "missing",
            "notes": "Función nueva a implementar"
        },
        "bar_top_productos_solicitados": {
            "node_function": "_visualizar_top_productos_solicitados",
            "node_lines": "1201-1262",
            "status": "ok"
        }
    },
    
    # CATEGORÍA 2: RESOLUCIÓN DE NECESIDADES
    "need_resolution": {
        "donut_resolucion_necesidades": {
            "node_function": "_visualizar_resolucion_necesidades",
            "node_lines": "1263-1357",
            "status": "ok"
        },
        "wordcloud_razones_no_resolucion": {
            "node_function": "_visualizar_wordcloud_no_resolucion",
            "node_lines": "1358-1448",
            "status": "ok"
        }
    },
    
    # CATEGORÍA 3: TIPO DE INTERACCIÓN
    "interaction_type": {
        "pie_tipo_interaccion": {
            "node_function": "_visualizar_tipo_interaccion",
            "node_lines": "1449-1530",
            "status": "ok"
        },
        "line_tasa_conversion_diaria": {
            "node_function": None,  # ❌ MARCADO COMO ELIMINADO
            "status": "missing",
            "notes": "Comentado como ELIMINADO en línea 177"
        }
    },
    
    # CATEGORÍA 4: VENTAS PERDIDAS
    "lost_sales": {
        "line_ventas_perdidas_tiempo": {
            "node_function": None,  # ❌ MARCADO COMO ELIMINADO
            "status": "missing",
            "notes": "Comentado como ELIMINADO en línea 204"
        },
        "bar_top_productos_venta_perdida": {
            "node_function": "_visualizar_productos_farmamia",
            "node_lines": "1070-1144",
            "status": "ok"
        }
    },
    
    # CATEGORÍA 5: CROSS-SELLING
    "cross_selling": {
        "donut_cross_selling": {
            "node_function": "_visualizar_cross_selling_farmamia",
            "node_lines": "659-708",
            "status": "ok"
        },
        "wordcloud_productos_cross_selling": {
            "node_function": "_visualizar_wordcloud_productos_crossselling",
            "node_lines": "709-828",
            "status": "ok"
        }
    },
    
    # CATEGORÍA 6: PROMOCIONES Y OFERTAS
    "promotions": {
        "pie_iniciativa_promociones": {
            "node_function": "_visualizar_iniciativa_promociones",
            "node_lines": "1643-1689",
            "status": "ok"
        },
        "bar_tipo_promociones": {
            "node_function": "_visualizar_tipo_promociones",
            "node_lines": "1690-1743",
            "status": "ok"
        }
    },
    
    # CATEGORÍA 7: SATISFACCIÓN DEL CLIENTE
    "customer_satisfaction": {
        "donut_satisfaccion_cliente": {
            "node_function": "_visualizar_sentimientos_farmamia",
            "node_lines": "259-350",
            "status": "ok"
        },
        "wordcloud_keywords_satisfaccion": {
            "node_function": "_visualizar_wordcloud_satisfaccion",
            "node_lines": "351-458",
            "status": "ok"
        },
        "wordcloud_keywords_insatisfaccion": {
            "node_function": "_visualizar_wordcloud_insatisfaccion",
            "node_lines": "459-608",
            "status": "ok"
        }
    },
    
    # CATEGORÍA 8: QUEJAS Y RECLAMOS
    "complaints": {
        "bar_quejas_por_categoria": {
            "node_function": "_visualizar_severidad_quejas",
            "node_lines": "1531-1642",
            "status": "ok",
            "notes": "Misma función genera ambos gráficos 15 y 16"
        },
        "bar_stacked_severidad_quejas": {
            "node_function": "_visualizar_severidad_quejas",
            "node_lines": "1531-1642",
            "status": "ok",
            "notes": "Misma función genera ambos gráficos 15 y 16"
        }
    },
    
    # CATEGORÍA 9: CUMPLIMIENTO DE PROTOCOLO
    "protocol_compliance": {
        "bar_cumplimiento_por_parametro": {
            "node_function": "_visualizar_protocolo_farmamia",
            "node_lines": "829-1031",
            "status": "ok",
            "notes": "Con 10 parámetros, 2 líneas verticales y colores dinámicos"
        }
    }
}

# ===============================================================
# FUNCIONES BONUS EN EL NODO (no en catálogo)
# ===============================================================

# NOTA: Anteriormente _visualizar_wordcloud_satisfaccion era BONUS,
# pero ahora está incluido en el catálogo como wordcloud_keywords_satisfaccion
BONUS_FUNCTIONS = {}

# ===============================================================
# FUNCIONES OBSOLETAS EN EL NODO
# ===============================================================

OBSOLETE_FUNCTIONS = [
    "_visualizar_wordcloud_cordialidad_baja",  # Línea 609, no llamada
    "_visualizar_distribucion_scores_protocolo",  # Línea 1032, duplicada
    "_visualizar_distribucion_scores_protocolo",  # Línea 1145, duplicada
    "_visualizar_cancelacion_retencion",  # Línea 1744, Netlife
    "_visualizar_identificacion_productos",  # Línea 2010, Netlife
    "_visualizar_resolucion_problemas",  # Línea 2161, Netlife
    "_visualizar_satisfaccion_cliente",  # Línea 2373, Netlife
    "_visualizar_comunicacion_efectiva",  # Línea 2492, Netlife
    "_visualizar_protocolo",  # Línea 2545, Netlife
    "_visualizar_empatia_predisposicion",  # Línea 2657, Netlife
    "_visualizar_keywords_satisfaccion",  # Línea 2744, Netlife
    "_visualizar_sentimientos_speakers",  # Línea 2788, Netlife
    "_visualizar_tiempo_resolucion",  # Línea 2941, Netlife
    "_visualizar_evolucion_sentimiento",  # Línea 3122, Netlife
    "_visualizar_calidad_servicio",  # Línea 3219, Netlife
    "_visualizar_seguimiento_casos",  # Línea 3249, Netlife
    "_visualizar_escalamiento_casos",  # Línea 3281, Netlife
    "_visualizar_categoria_generica",  # Línea 3313, Genérico
]

# ===============================================================
# VALIDACIÓN
# ===============================================================

def validate_sync():
    """Valida la sincronización entre el catálogo y el nodo"""
    print("\n" + "="*80)
    print("VALIDACION: data_visualization_node.py <-> chart_catalog.py")
    print("="*80 + "\n")
    
    total_charts_catalog = 0
    total_charts_ok = 0
    total_charts_missing = 0
    missing_charts = []
    
    # Validar catálogo
    print("1. VALIDANDO CATALOGO...\n")
    for category_key, category_data in CHART_CATALOG_FIXED.items():
        chart_count = len(category_data["charts"])
        total_charts_catalog += chart_count
        print(f"   [{category_key}] {chart_count} graficos")
    
    print(f"\n   Total graficos en catalogo: {total_charts_catalog}")
    
    # Validar mapeo
    print("\n2. VALIDANDO MAPEO NODO <-> CATALOGO...\n")
    
    for category_key, charts in NODE_TO_CATALOG_MAPPING.items():
        print(f"\n   CATEGORIA: {category_key}")
        for chart_id, mapping in charts.items():
            status_icon = "OK" if mapping["status"] == "ok" else "FALTA"
            node_func = mapping.get("node_function", "None")
            node_lines = mapping.get("node_lines", "-")
            notes = mapping.get("notes", "")
            
            if mapping["status"] == "ok":
                total_charts_ok += 1
                print(f"      [{status_icon}] {chart_id} -> {node_func} (lineas {node_lines})")
                if notes:
                    print(f"             Nota: {notes}")
            else:
                total_charts_missing += 1
                missing_charts.append({
                    "category": category_key,
                    "chart_id": chart_id,
                    "notes": notes
                })
                print(f"      [{status_icon}] {chart_id} -> {notes}")
    
    # Validar funciones bonus
    print("\n3. FUNCIONES BONUS EN EL NODO (no en catalogo)...\n")
    if BONUS_FUNCTIONS:
        for func_name, func_data in BONUS_FUNCTIONS.items():
            print(f"   [BONUS] {func_name}")
            print(f"           Lineas: {func_data['node_lines']}")
            print(f"           Descripcion: {func_data['description']}")
            print(f"           Estado: {func_data['status']}")
    else:
        print("   (Ninguna) - Todas las funciones del nodo estan en el catalogo")
    
    # Resumen final
    print("\n" + "="*80)
    print("RESUMEN")
    print("="*80 + "\n")
    
    print(f"   Total graficos en catalogo: {total_charts_catalog}")
    print(f"   Graficos implementados en nodo: {total_charts_ok} ({total_charts_ok/total_charts_catalog*100:.1f}%)")
    print(f"   Graficos faltantes en nodo: {total_charts_missing} ({total_charts_missing/total_charts_catalog*100:.1f}%)")
    print(f"   Funciones bonus en nodo: {len(BONUS_FUNCTIONS)}")
    print(f"   Funciones obsoletas en nodo: {len(OBSOLETE_FUNCTIONS)}")
    
    # Detallar gráficos faltantes
    if missing_charts:
        print("\n" + "-"*80)
        print("GRAFICOS FALTANTES EN EL NODO")
        print("-"*80 + "\n")
        for i, chart in enumerate(missing_charts, 1):
            print(f"   {i}. [{chart['category']}] {chart['chart_id']}")
            print(f"      {chart['notes']}")
    
    # Estado final
    print("\n" + "="*80)
    if total_charts_missing == 0:
        print("ESTADO: SINCRONIZACION COMPLETA (100%)")
        print("="*80 + "\n")
        return True
    else:
        print(f"ESTADO: SINCRONIZACION PARCIAL ({total_charts_ok}/{total_charts_catalog})")
        print("="*80 + "\n")
        print("ACCION REQUERIDA: Implementar las funciones faltantes en el nodo")
        print("\nVer detalles en: bl-api-farmamia/COMPARACION_NODE_VS_CATALOG.md")
        print("="*80 + "\n")
        return False

if __name__ == "__main__":
    is_synced = validate_sync()
    sys.exit(0 if is_synced else 1)

