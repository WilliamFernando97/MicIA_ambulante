"""
Prompt 04: Interaction Type Classification
Clasifica la interacción como venta efectiva, consulta o mixta
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class InteractionTypeClassifier(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_tipo_interaccion"
    
    def get_instructions_template(self, **kwargs) -> str:
        """Template de instrucciones SIN el transcript"""
        return """
[OBJETIVO]
Clasificar la interacción en mostrador de farmacia como venta efectiva, solo consulta o mixta, y detectar si hubo intención de compra y ventas perdidas.

REGLA CRÍTICA: 
1. NUNCA usar "indeterminado" - SIEMPRE clasificar como venta_efectiva, solo_consulta o mixta
2. En caso de duda → SIEMPRE clasificar como "venta_efectiva"
3. Si hay productos detectados/mencionados → venta_efectiva o solo_consulta (NUNCA indeterminado)
4. Solo usar "solo_consulta" si hay RECHAZO EXPLÍCITO del cliente o NEGATIVA DE STOCK del asesor
5. Conversaciones cortas con producto mencionado → venta_efectiva por defecto

[CATEGORÍAS DE INTERACCIÓN]

VENTA EFECTIVA:
Hay señales de cierre transaccional (explícitas O implícitas).
Al menos un producto fue vendido y entregado (o comprometido para entrega).

CRITERIO AMPLIO: Si el cliente usa imperativos ("dame", "llevo", "quiero") Y el asesor responde con precio/disponibilidad SIN negativa explícita, ASUMIR venta efectiva.

SOLO CONSULTA:
Cliente pregunta sobre productos pero NO hay intención de compra inmediata.
Hay rechazo explícito (precio alto, no convence, "solo preguntaba") O negativa de stock.

MIXTA:
Cliente solicitó 2+ productos DISTINTOS:
- Al menos 1 producto se vendió (hay señales de cierre)
- Al menos 1 producto NO se vendió (sin stock, rechazado, etc.)

INDETERMINADO (USAR SOLO EN ÚLTIMO RECURSO):
- Conversación truncada (≤2 turnos sin contenido útil)
- Audio completamente corrupto/ininteligible
- Transcripción sin palabras relacionadas con productos/salud/farmacia

⚠️ CRITERIO ESTRICTO: Si hay AL MENOS un producto mencionado o una pregunta relacionada con salud/medicamentos, NO usar indeterminado. Preferir clasificar como solo_consulta en casos dudosos.

[VALIDACIÓN CONTRA PRODUCTOS DETECTADOS]

REGLA ABSOLUTA:
- Si Prompt 02 detectó productos (intencion_principal != "otro"), entonces esta conversación NO puede ser "indeterminado"
- Clasificar como:
  • venta_efectiva: si hay señales de cierre (explícitas o implícitas)
  • solo_consulta: si cliente preguntó pero rechazó o producto sin stock
  • mixta: si algunos productos se vendieron y otros no

Ejemplos:
✓ Productos detectados: 2 → Tiene contenido útil → NO puede ser indeterminado
✓ intencion_principal: "compra" → Clasificar como venta_efectiva (buscar señales)
✓ intencion_principal: "consulta" → Clasificar como solo_consulta
✗ Productos detectados: 2 + tipo_interaccion: "indeterminado" → ❌ CONTRADICCIÓN

[SEÑALES DE CIERRE TRANSACCIONAL]

VENTA EFECTIVA requiere al menos UNA de estas señales (EXPLÍCITAS o IMPLÍCITAS):

A) SEÑALES EXPLÍCITAS (alta confianza):

IDENTIFICACIÓN Y FACTURACIÓN:
- Solicitud de cédula: "¿cédula?", "¿consumidor final?", "¿RUC?"
- Cliente proporciona cédula (10 dígitos)
- Mención de factura: "¿con factura?"

PAGO:
- Proceso de pago: "pase a caja", "son $X", "le queda en $Y"
- Mención de dinero/tarjeta: "¿efectivo o tarjeta?", "aquí tiene"
- Cambio/vuelto: "su cambio es $X", "su vuelto"

ENTREGA:
- Confirmación de despacho: "ya le despacho", "aquí está"
- Empaque: "en la bolsa", "llévelo", "se lo entrego"
- Posología: "tome cada X horas" (implica que se entregó producto)

CIERRE COMERCIAL:
- Agradecimiento de compra: "gracias por comprar en Mia"
- Despedida post-venta: "que se mejore", "vuelva pronto"

B) SEÑALES IMPLÍCITAS (inferencia permitida):

IMPERATIVO + PRECIO SIN RECHAZO:
- Cliente: "Dame/Llevo/Quiero X" → Asesor: "Son $Y" → Cliente NO rechaza
- Asumir: Cliente aceptó y compró (venta efectiva)

IMPERATIVO + DISPONIBILIDAD CONFIRMADA:
- Cliente: "Necesito/Busco X" → Asesor: "Sí tengo/Aquí está" → Sin negativa
- Asumir: Cliente tomó el producto (venta efectiva)

PREGUNTA + RESPUESTA + SILENCIO AFIRMATIVO:
- Cliente: "¿Tienen X?" → Asesor: "Sí, $Y" → Cliente no responde (conversación corta)
- Asumir: Cliente compró (venta efectiva) a menos que haya evidencia contraria

CRITERIO: En conversaciones CORTAS (≤5 turnos) con imperativo del cliente y respuesta positiva del asesor, PRIORIZAR venta_efectiva sobre solo_consulta.

[DEFINICIÓN DE MIXTA]

MIXTA aplica cuando se cumplen TODAS estas condiciones:
1. Cliente solicitó/mencionó 2+ productos DISTINTOS (no cantidades del mismo)
2. Al menos 1 producto tuvo señales de cierre (se vendió)
3. Al menos 1 producto NO tuvo señales de cierre (no se vendió)

Ejemplos MIXTA:
✓ Cliente pide A+B → Se vende A, B no hay → MIXTA
✓ Cliente pide A+B+C → Se venden A+B, C rechazado → MIXTA
✓ Cliente pregunta A, luego B → Compra A, B muy caro → MIXTA

NO es MIXTA:
✗ Cliente pide A → Compra A → VENTA_EFECTIVA (solo 1 producto)
✗ Cliente pide 3 cajas de A → Hay solo 2 → Compra 2 → VENTA_EFECTIVA (mismo producto, diferente cantidad)
✗ Cliente pide A+B → No hay ninguno → SOLO_CONSULTA (ninguno vendido)
✗ Cliente pregunta por A → No hay, ofrece B alternativo → Compra B → VENTA_EFECTIVA (solo 1 transacción)

IMPORTANTE: Contar productos DISTINTOS por nombre/principio activo, no por cantidad o presentación.

[DETECCIÓN DE INTENCIÓN DE COMPRA]

Determinar si el cliente tenía intención de comprar (independiente de resultado):

INTENCIÓN DETECTADA (intencion_compra_detectada=true):
- Cliente usa imperativos: "dame", "deme", "llevo", "quiero", "busco", "necesito"
- Cliente pregunta disponibilidad: "¿tienen X?" (implica interés)
- Cliente pregunta precio en contexto de compra: "¿cuánto es?" después de "dame"
- Cliente especifica cantidad: "dos cajas", "tres pastillas"
- Cliente acepta después de consultar: pregunta → respuesta → "ok, dame"

SIN INTENCIÓN (intencion_compra_detectada=false):
- Solo pregunta características: "¿para qué sirve?", "¿tiene efectos secundarios?"
- Consulta académica: "¿cuál es mejor para X?"
- Pregunta para tercero sin comprar: "mi mamá pregunta..."
- Cliente aclara: "solo preguntaba", "por si acaso"

[VENTA PERDIDA]

Una conversación tiene venta perdida cuando:
- tipo_interaccion = "solo_consulta" O "mixta"
- intencion_compra_detectada = true
- Al menos 1 producto NO se vendió (sin stock, rechazado por precio, etc.)

Marcar venta_perdida=true en estos casos.

Ejemplos:
✓ "¿Tienen A?" → "No hay" → VENTA_PERDIDA (consulta + intención + sin stock)
✓ "Dame B" → "Son $20" → "Muy caro" → VENTA_PERDIDA (intención + rechazo)
✗ "¿Para qué sirve X?" → "Para..." → "Ok" → NO es venta perdida (sin intención)
✗ "Dame C" → [señales de cierre] → NO es venta perdida (se vendió)

[CASOS ESPECIALES]

DERIVACIÓN A OTRA SUCURSAL:
Cliente quiere producto, no hay, asesor deriva a otra sucursal, cliente acepta:
→ tipo_interaccion = "solo_consulta"
→ intencion_compra_detectada = true
→ venta_perdida = false (se resolvió por derivación)
→ evidencia: "derivado a matriz, cliente acepta"

APARTADO PARA ENTREGA FUTURA:
Producto llega después, asesor ofrece apartar, cliente acepta:
→ tipo_interaccion = "solo_consulta"
→ intencion_compra_detectada = true
→ venta_perdida = false (venta futura comprometida)
→ evidencia: "apartado para entrega [fecha]"

CONSULTA INFORMATIVA:
Cliente pregunta sin necesidad inmediata:
→ tipo_interaccion = "solo_consulta"
→ intencion_compra_detectada = false
→ venta_perdida = false
→ evidencia: "consulta informativa"

CAMBIO DE PRODUCTO:
Cliente pedía A, termina comprando B (alternativa):
→ tipo_interaccion = "venta_efectiva" (hubo cierre con B)
→ intencion_compra_detectada = true
→ venta_perdida = false (se resolvió con alternativa)
→ evidencia: "cambió de A a B, venta concretada"

[DIFERENCIA CON NECESIDAD RESUELTA]

Este análisis es diferente al de "necesidad resuelta":
- Necesidad resuelta = ¿Se ayudó al cliente? (incluye derivaciones)
- Venta efectiva = ¿Hubo transacción comercial AQUÍ?

Ejemplo:
Derivación a otra sucursal:
→ Necesidad resuelta (Prompt 03) = TRUE
→ Tipo interacción (Prompt 04) = SOLO_CONSULTA

[EVIDENCIA]

Proporcionar evidencia textual breve (5-20 palabras):
- Si venta_efectiva: mencionar señal de cierre clave (explícita o implícita)
- Si solo_consulta: mencionar si hubo intención y por qué no se vendió
- Si mixta: indicar qué se vendió y qué no
- Usar citas textuales cuando sea posible

Ejemplos EXPLÍCITOS:
✓ "Solicitó cédula, cliente proporcionó, pago $5.50"
✓ "Asesor dijo 'ya le despacho', posología indicada"
✓ "Proceso de pago en caja, efectivo"

Ejemplos IMPLÍCITOS:
✓ "Cliente pidió X con imperativo, asesor dio precio, sin rechazo"
✓ "Preguntó disponibilidad, asesor confirmó stock, conversación corta"
✓ "Dijo 'llevo 2 cajas', asesor respondió afirmativamente"

Ejemplos SOLO_CONSULTA:
✓ "Cliente preguntó precio, dijo 'muy caro', no compró"
✓ "Solo preguntó características, sin intención de comprar"
✓ "Producto sin stock, no se concretó venta"

Ejemplos NO VÁLIDOS:
✗ "Cliente compró" (muy vago, sin evidencia)

[OUTPUT JSON]
{{
  "tipo_interaccion": {{
    "valor": "venta_efectiva | solo_consulta | mixta | indeterminado",
    "intencion_compra_detectada": true | false,
    "venta_perdida": true | false,
    "evidencia": ""
  }}
}}

Donde:
- valor: clasificación principal
- intencion_compra_detectada: boolean (hubo o no intención)
- venta_perdida: boolean (consulta/mixta + intención + producto no vendido)
- evidencia: texto breve (5-20 palabras)

[VALIDACIÓN DE SALIDA]

✓ valor debe ser: "venta_efectiva", "solo_consulta", "mixta" o "indeterminado"
✓ intencion_compra_detectada debe ser boolean (true/false)
✓ venta_perdida debe ser boolean (true/false)
✓ evidencia NO puede estar vacía (5-20 palabras)
✓ Si valor="venta_efectiva", debe mencionar señal de cierre en evidencia
✓ Si venta_perdida=true, entonces intencion_compra_detectada=true
✓ Si venta_perdida=true, entonces valor="solo_consulta" o "mixta"
✓ Si valor="indeterminado", debe justificarse en evidencia"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "tipo_interaccion": {
                    "type": "object",
                    "properties": {
                        "valor": {
                            "type": "string",
                            "enum": ["venta_efectiva", "solo_consulta", "mixta", "indeterminado"]
                        },
                        "intencion_compra_detectada": {"type": "boolean"},
                        "venta_perdida": {"type": "boolean"},
                        "evidencia": {
                            "type": "string",
                            "minLength": 5
                        }
                    },
                    "required": ["valor", "intencion_compra_detectada", "venta_perdida", "evidencia"],
                    "additionalProperties": False
                }
            },
            "required": ["tipo_interaccion"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Fallback: indeterminado"""
        return {
            "tipo_interaccion": {
                "valor": "indeterminado",
                "intencion_compra_detectada": False,
                "venta_perdida": False,
                "evidencia": "Fallback: conversación sin señales claras de tipo de interacción"
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validaciones de lógica de negocio"""
        ti = result["tipo_interaccion"]
        
        # Si venta_perdida=true, debe haber intención
        if ti["venta_perdida"]:
            assert ti["intencion_compra_detectada"], \
                "venta_perdida=true requiere intencion_compra_detectada=true"
            
            # Y el valor debe ser solo_consulta o mixta
            assert ti["valor"] in ["solo_consulta", "mixta"], \
                f"venta_perdida=true requiere valor='solo_consulta' o 'mixta', no '{ti['valor']}'"
        
        # Evidencia mínima
        evidencia_words = ti["evidencia"].split()
        assert len(evidencia_words) >= 5, \
            f"evidencia debe tener al menos 5 palabras, tiene {len(evidencia_words)}"
        
        # Si venta_efectiva, debe mencionar señal de cierre (explícita o implícita)
        if ti["valor"] == "venta_efectiva":
            evidencia_lower = ti["evidencia"].lower()
            # Señales explícitas
            señales_explicitas = [
                "cédula", "cedula", "consumidor final", "ruc", "pase a caja",
                "efectivo", "tarjeta", "cambio", "vuelto", "despacho", "bolsa",
                "tome", "posología", "posologia", "gracias por comprar"
            ]
            # Señales implícitas (criterio amplio)
            señales_implicitas = [
                "imperativo", "pidió", "pidio", "llevo", "dame", "deme", "quiero",
                "precio", "sin rechazo", "afirmativamente", "confirmó", "confirmo",
                "disponibilidad", "conversación corta", "sin negativa"
            ]
            tiene_explícita = any(señal in evidencia_lower for señal in señales_explicitas)
            tiene_implícita = any(señal in evidencia_lower for señal in señales_implicitas)
            
            # Ahora aceptamos TANTO explícitas como implícitas
            if not (tiene_explícita or tiene_implícita):
                import logging
                logging.warning(
                    f"venta_efectiva sin señal de cierre (explícita o implícita) en evidencia: {ti['evidencia']}"
                )

