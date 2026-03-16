"""
Video Analysis Prompts

Prompts optimizados para análisis de video en farmacia usando LLaVA.
"""

# ============================================================================
# PROMPT: DETECCIÓN DE PRODUCTOS
# ============================================================================

PRODUCT_DETECTION_PROMPT = """Analiza esta imagen de un counter de farmacia.

TAREA: Detecta TODOS los productos farmacéuticos visibles en la imagen.

Para cada producto detectado, identifica:
1. Nombre del producto (si la etiqueta es legible, caso contrario describe el empaque)
2. Categoría: medicamento, suplemento, bebida, snack, higiene_personal, cosmetico, otro
3. Ubicación: counter, estante, mano_cliente, mano_asesor, bolsa, mostrador
4. ¿Está siendo manipulado? (alguien lo está sosteniendo o moviendo)

REGLAS:
- Solo reporta productos que puedas ver claramente
- Si no puedes leer la etiqueta, describe el tipo de empaque (caja blanca, frasco azul, etc.)
- Incluye TODOS los productos visibles, no solo los del cliente

Responde ÚNICAMENTE con JSON válido (sin explicaciones):
{
  "products": [
    {
      "name": "nombre o descripción del producto",
      "category": "medicamento|suplemento|bebida|snack|higiene_personal|cosmetico|otro",
      "location": "counter|estante|mano_cliente|mano_asesor|bolsa|mostrador",
      "being_handled": true|false,
      "readable_label": true|false,
      "description": "descripción breve si la etiqueta no es legible"
    }
  ],
  "scene_description": "descripción breve de la escena general"
}"""


# ============================================================================
# PROMPT: DETECCIÓN DE ACCIONES
# ============================================================================

ACTION_DETECTION_PROMPT = """Analiza esta imagen de un counter de farmacia.

TAREA: Detecta ACCIONES relacionadas con productos o la interacción cliente-asesor.

Tipos de acciones a detectar:
- hand_grab: mano tomando/agarrando un producto
- hand_give: mano entregando un producto a otra persona
- hand_receive: mano recibiendo un producto
- pointing: señalando un producto o estante
- examining: examinando/mirando un producto de cerca
- placing: colocando un producto en el counter/bolsa
- scanning: escaneando un producto (caja registradora)
- payment: acción de pago (dar/recibir dinero, tarjeta)

Actores:
- cliente: persona del lado del cliente (frente al counter)
- asesor: persona detrás del counter (empleado)
- mano: solo se ve la mano, no se puede determinar

REGLAS:
- Solo reporta acciones que puedas identificar claramente
- Una imagen puede tener múltiples acciones simultáneas
- Si hay un producto involucrado, intenta identificarlo

Responde ÚNICAMENTE con JSON válido (sin explicaciones):
{
  "actions": [
    {
      "type": "hand_grab|hand_give|hand_receive|pointing|examining|placing|scanning|payment",
      "actor": "cliente|asesor|mano",
      "product": "nombre del producto si es visible, null si no aplica",
      "target": "a quién o dónde se dirige la acción",
      "confidence": "high|medium|low"
    }
  ],
  "interaction_phase": "greeting|consultation|selection|transaction|farewell|unknown"
}"""


# ============================================================================
# PROMPT: ANÁLISIS DE ESCENA GENERAL
# ============================================================================

SCENE_ANALYSIS_PROMPT = """Analiza esta imagen de un punto de venta de farmacia.

TAREA: Proporciona un análisis general de la escena.

Evalúa:
1. Número de personas visibles y sus roles (cliente, asesor, otros)
2. Fase de la interacción (saludo, consulta, selección, pago, despedida)
3. Productos en el counter o siendo manipulados
4. Estado general del punto de venta (ordenado, ocupado, etc.)

Responde ÚNICAMENTE con JSON válido:
{
  "people_count": N,
  "roles_identified": {
    "clientes": N,
    "asesores": N,
    "otros": N
  },
  "interaction_phase": "greeting|consultation|selection|transaction|farewell|idle",
  "products_visible": N,
  "products_on_counter": N,
  "products_being_handled": N,
  "scene_status": "active_transaction|waiting|consulting|empty",
  "notes": "observaciones adicionales relevantes"
}"""


# ============================================================================
# PROMPT: VERIFICACIÓN DE PRODUCTO ESPECÍFICO
# ============================================================================

def get_product_verification_prompt(product_name: str) -> str:
    """Genera prompt para verificar si un producto específico está visible"""
    return f"""Analiza esta imagen de un counter de farmacia.

TAREA: Verifica si el producto "{product_name}" está visible en la imagen.

Busca:
1. El producto exacto con ese nombre en la etiqueta
2. Productos similares (misma marca, diferente presentación)
3. Productos de la misma categoría

Responde ÚNICAMENTE con JSON válido:
{{
  "product_found": true|false,
  "exact_match": true|false,
  "similar_products": [
    {{"name": "...", "similarity": "high|medium|low"}}
  ],
  "location_if_found": "counter|estante|mano_cliente|mano_asesor|bolsa|not_visible",
  "being_handled": true|false,
  "confidence": "high|medium|low"
}}"""


# ============================================================================
# PROMPT: CONTEO DE PRODUCTOS
# ============================================================================

PRODUCT_COUNT_PROMPT = """Analiza esta imagen de un counter de farmacia.

TAREA: Cuenta los productos visibles en diferentes ubicaciones.

Cuenta separadamente:
1. Productos en el counter/mostrador
2. Productos en manos del cliente
3. Productos en manos del asesor
4. Productos en bolsas/cajas de empaque
5. Productos en estantes visibles (si aplica)

Responde ÚNICAMENTE con JSON válido:
{
  "counts": {
    "on_counter": N,
    "in_client_hands": N,
    "in_staff_hands": N,
    "in_bags": N,
    "on_shelves": N,
    "total_visible": N
  },
  "products_identified": [
    {"name": "...", "location": "...", "quantity": N}
  ]
}"""


# ============================================================================
# PROMPT: ANÁLISIS DE CROSS-SELLING
# ============================================================================

CROSS_SELLING_ANALYSIS_PROMPT = """Analiza esta imagen de un counter de farmacia.

CONTEXTO: El cliente está en proceso de compra. Queremos identificar oportunidades
de cross-selling (venta cruzada) basadas en los productos visibles.

TAREA: Identifica productos que el cliente está comprando y sugiere productos
complementarios que un buen asesor podría ofrecer.

Responde ÚNICAMENTE con JSON válido:
{
  "products_being_purchased": [
    {"name": "...", "category": "..."}
  ],
  "cross_selling_opportunities": [
    {
      "product": "producto sugerido",
      "reason": "por qué complementa la compra",
      "category": "categoría del producto sugerido"
    }
  ],
  "visible_promotions": ["promociones visibles en la imagen"],
  "missed_opportunities": ["productos complementarios NO ofrecidos pero visibles"]
}"""

