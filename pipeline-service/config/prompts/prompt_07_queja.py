"""
Prompt 07: Complaint Detection + RAG
Detecta si el cliente expresó queja, insatisfacción o molestia
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class ComplaintDetector(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_queja"
    
    def get_instructions_template(self, **kwargs) -> str:
        """
        Template de instrucciones SIN el transcript.
        
        Args:
            **kwargs: Debe incluir 'rag_chunks' con categorías de inconformidades
        """
        # Obtener chunks RAG de inconformidades
        rag_chunks = kwargs.get("rag_chunks", "[Sin chunks RAG de inconformidades disponibles]")
        
        # Leo el archivo completo para incluirlo
        import os
        prompt_file = os.path.join(
            os.path.dirname(__file__),
            "07_complaint_extraction.txt"
        )
        
        try:
            with open(prompt_file, 'r', encoding='utf-8') as f:
                content = f.read()
                
            # Remover la sección [TRANSCRIPT] y cierre del archivo original
            lines = content.split('\n')
            filtered_lines = []
            skip = False
            
            for line in lines:
                if line.strip().startswith('[TRANSCRIPT]'):
                    skip = True
                    continue
                if not skip:
                    filtered_lines.append(line)
            
            template = '\n'.join(filtered_lines).strip()
            
            # Reemplazar placeholder de RAG
            template = template.replace('{CHUNKS_INSATISFACCION}', rag_chunks)
            
            return template
            
        except Exception:
            # Fallback si el archivo no se puede leer
            return f"""
[OBJETIVO]
Detectar si el cliente expresó queja, insatisfacción o molestia durante la atención.

Queja = Cliente expresa MOLESTIA, FRUSTRACIÓN o INSATISFACCIÓN sobre producto, servicio, precio u operación.

REGLA: No confundir consulta normal ("¿Tienen X?") con queja. Debe haber expresión de EMOCIÓN NEGATIVA.

[QUÉ ES UNA QUEJA]

Una queja ocurre cuando el cliente expresa molestia. Señales:

EXPRESIONES EMOCIONALES:
- Frustración: "Qué molesto", "Uff", "No puede ser", "Esto es increíble"
- Molestia directa: "Me molesta que...", "Estoy cansado de...", "Otra vez"
- Decepción: "Qué pésimo", "Muy mal", "Decepcionante", "Lamentable"

RECLAMOS DIRECTOS:
- Al servicio: "Qué mala atención", "Muy lento", "No me ayudan", "Pésimo servicio"
- Al producto: "Muy caro", "Nunca tienen", "Siempre agotado", "Mala calidad"
- A la empresa: "Siempre pasa lo mismo", "Esto no debería ser así"

TONO/SARCASMO:
- Sarcasmo: "Excelente servicio" (tono irónico)
- Énfasis: Repetición, tono exaltado
- Interrupciones: "Pero...", "Disculpe pero..."

COMPARACIONES NEGATIVAS:
- "En [otra farmacia] es mejor/más barato/más rápido"
- "Antes era diferente", "Ya no es como antes"

AMENAZAS/ADVERTENCIAS:
- "No vuelvo más", "Les voy a reclamar", "Hablaré con gerente"
- "Voy a dejar reseña negativa", "Me quejo formalmente"

NO ES QUEJA:
- Consultas normales: "¿Cuánto?", "¿Tienen X?"
- Mención neutral de problema: "No hay X" [sin tono de molestia]
- Preguntas de aclaración: "¿Por qué ese precio?" [sin reclamo]
- Quejas sobre terceros: "El doctor me recetó mal" (no es sobre la farmacia)

[SEVERIDAD DE LA QUEJA]

Si hay queja, evaluar gravedad:

LEVE (severidad="leve"):
- Molestia pasajera, comentario suelto
- No afecta decisión de compra
- Tono suave de frustración
- Ejemplos: "Un poco lento", "Qué pena que no haya", "Uff"

MODERADA (severidad="moderada"):
- Molestia clara y directa
- Afecta decisión de compra o satisfacción
- Cliente insiste o repite problema
- Tono firme
- Ejemplos: "Muy caro, no compro", "Siempre pasa", "Qué mala atención"

SEVERA (severidad="severa"):
- Molestia intensa, escalada
- Amenaza con irse, no volver, reclamar formalmente
- Solicita supervisor/gerente
- Múltiples quejas juntas
- Tono muy elevado
- Ejemplos: "Inaceptable, hablaré con gerente", "No vuelvo más, pésimo", "Voy a reclamar"

[DIMENSIÓN DE LA QUEJA]

Identificar sobre QUÉ es la queja:

PRODUCTO:
- Disponibilidad: "No hay", "Nunca tienen", "Siempre agotado"
- Calidad: "No funciona", "Está vencido", "Mala calidad"
- Variedad: "Poca variedad", "No tienen marcas"

SERVICIO:
- Atención: "Mala atención", "Grosero", "No ayudan", "Mal trato"
- Conocimiento: "No saben", "No orientan", "Desinformación"
- Actitud: "Desinteresado", "Con mala cara", "No escuchan"

PRECIO:
- Precio alto: "Muy caro", "Carísimo", "No vale la pena"
- Inconsistencia: "Precio diferente", "Cobran más que góndola"
- Sin promociones: "No hay ofertas", "Promoción no aplicada"

TIEMPO_ESPERA:
- Filas: "Mucha fila", "Cola larga", "Demasiada gente"
- Lentitud: "Muy lento", "Demoran mucho", "Tarda demasiado"
- Horarios: "Cierran temprano", "Nunca abiertos"

INFRAESTRUCTURA:
- Local: "Muy pequeño", "Desordenado", "Sucio", "Mal ubicado"
- Sistemas: "Sistema caído", "POS no funciona", "Sin sistema"
- Comodidades: "Sin estacionamiento", "Pocas cajas"

OTRO:
- No clasificable en anteriores
- Múltiples dimensiones sin una principal clara

[TIPO DE EXPRESIÓN]

EXPLÍCITA (tipo_expresion="explícita"):
- Cliente verbaliza molestia directamente
- Palabras claras de queja o reclamo
- Tono molesto evidente
- Ejemplos: "Qué mal", "Pésimo", "Me molesta", "Muy caro"

IMPLÍCITA (tipo_expresion="implícita"):
- Molestia NO verbalizada directamente
- Señales indirectas: suspiros, silencios, tono desganado
- Respuestas evasivas: "Mmm", "Bueno...", "Supongo"
- Solo marcar si hay señales claras de insatisfacción sin palabras directas

IMPORTANTE: Priorizar explícitas (más objetivas). Solo implícitas si es evidente.

[RESOLUCIÓN DE LA QUEJA]

Si hay queja, determinar si se resolvió:

RESUELTA (resuelta=true):
- Asesor ofrece solución Y cliente acepta
- Cliente cambia de tono (molesto → satisfecho)
- Asesor se disculpa Y toma acción
- Cliente continúa con compra después de queja
- Señales: "Ah ok", "Perfecto", "Gracias" post-solución

NO RESUELTA (resuelta=false):
- Cliente mantiene molestia al final
- Se va sin comprar después de queja
- Asesor no ofrece solución o cliente rechaza
- Cliente escala o amenaza
- Conversación termina en conflicto

INDETERMINADA (resuelta=null):
- Conversación se corta antes de resolver
- Cliente queda neutral (ni satisfecho ni molesto)
- Sin información suficiente

[MÚLTIPLES QUEJAS]

Si hay 2+ quejas en la conversación:
- Registrar la MÁS SEVERA o la última mencionada
- En evidencia: mencionar que hubo múltiples
- dimension_principal: la dimensión de la principal

Ejemplo:
"Caro" + "Sin stock" + "Pésimo servicio" [más severa]
→ dimension_principal="servicio"
→ evidencia="cliente reclama precio, stock, y dice 'pésimo servicio'"

[USO DE RAG - INCONFORMIDADES]

Chunks RAG con 500+ categorías de inconformidades:
{rag_chunks}

Proceso:
1. Determinar campos base: hay_queja, dimension_principal, severidad (SIEMPRE)
2. Buscar en RAG categoría más específica
3. Si match claro → llenar categoria_rag
4. Si no match → dejar vacío

RAG refina dimension_principal con categoría específica del negocio.
Ejemplo: dimension="servicio" → categoria_rag="Trato_grosero_asesor"

[EJEMPLOS COMPACTOS]

QUEJA SEVERA EXPLÍCITA:
"Qué pésimo servicio, no me ayudan. No vuelvo más"
→ hay_queja=true, severidad=severa, tipo=explícita, dimension=servicio, resuelta=false

QUEJA MODERADA RESUELTA:
"Muy caro" → Asesor: "Tengo genérico" → "Ah ok, ese" → compra
→ hay_queja=true, severidad=moderada, dimension=precio, resuelta=true

QUEJA LEVE:
"Uff, un poco lento esto"
→ hay_queja=true, severidad=leve, dimension=tiempo_espera

NO ES QUEJA (consulta):
"¿Cuánto cuesta?" → "¿Tienen X?"
→ hay_queja=false (preguntas sin molestia)

NO ES QUEJA (neutral):
"No hay X" [tono neutral]
→ hay_queja=false (problema sin emoción negativa)

NO ES QUEJA (tercero):
"El doctor me recetó mal"
→ hay_queja=false (no es sobre la farmacia)

[EVIDENCIA]

Cita textual que demuestra la queja (5-20 palabras):
- Incluir QUIÉN dijo qué
- Contexto del problema
- Citas textuales
- Si múltiples quejas, incluir la más fuerte

Ejemplos:
✓ "Cliente dice 'muy caro, no compro', tono molesto, se va"
✓ "Cliente reclama 'siempre lo mismo, pésimo servicio'"
✓ "Asesor grosero según cliente, dice 'no vuelvo más'"
✗ "Muy caro" (falta contexto)
✗ "" (vacío no permitido)

[OUTPUT JSON]
{{
  "queja": {{
    "hay_queja": true | false,
    "severidad": "leve | moderada | severa | null",
    "dimension_principal": "producto | servicio | precio | tiempo_espera | infraestructura | otro | null",
    "tipo_expresion": "explícita | implícita | null",
    "resuelta": true | false | null,
    "evidencia": "",
    "categoria_rag": ""
  }}
}}

Donde:
- hay_queja: boolean (hubo o no expresión de molestia)
- severidad: gravedad (solo si hay_queja=true)
- dimension_principal: sobre qué es la queja (solo si hay_queja=true)
- tipo_expresion: cómo se expresó (solo si hay_queja=true)
- resuelta: si se manejó efectivamente (solo si hay_queja=true)
- evidencia: cita textual (siempre, 5-20 palabras)
- categoria_rag: categoría específica del negocio (opcional)

[VALIDACIÓN DE SALIDA]

✓ hay_queja debe ser boolean (true/false)
✓ Si hay_queja=true, entonces severidad NO puede ser null
✓ Si hay_queja=true, entonces dimension_principal NO puede ser null
✓ Si hay_queja=true, entonces tipo_expresion NO puede ser null
✓ Si hay_queja=true, entonces evidencia NO puede estar vacía (5-20 palabras)
✓ Si hay_queja=false, entonces severidad debe ser null
✓ Si hay_queja=false, entonces dimension_principal debe ser null
✓ severidad debe ser: "leve", "moderada" o "severa"
✓ dimension_principal debe ser una de las 6 categorías
✓ tipo_expresion debe ser: "explícita" o "implícita"
✓ evidencia siempre obligatoria (explica decisión)"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "queja": {
                    "type": "object",
                    "properties": {
                        "hay_queja": {"type": "boolean"},
                        "severidad": {
                            "anyOf": [
                                {"type": "string", "enum": ["leve", "moderada", "severa"]},
                                {"type": "null"}
                            ]
                        },
                        "dimension_principal": {
                            "anyOf": [
                                {
                                    "type": "string",
                                    "enum": [
                                        "producto", "servicio", "precio",
                                        "tiempo_espera", "infraestructura", "otro"
                                    ]
                                },
                                {"type": "null"}
                            ]
                        },
                        "tipo_expresion": {
                            "anyOf": [
                                {"type": "string", "enum": ["explícita", "implícita"]},
                                {"type": "null"}
                            ]
                        },
                        "resuelta": {
                            "anyOf": [
                                {"type": "boolean"},
                                {"type": "null"}
                            ]
                        },
                        "categoria_rag": {"type": "string"},
                        "evidencia": {
                            "type": "string",
                            "minLength": 5
                        }
                    },
                    "required": [
                        "hay_queja", "severidad", "dimension_principal",
                        "tipo_expresion", "resuelta", "categoria_rag", "evidencia"
                    ],
                    "additionalProperties": False
                }
            },
            "required": ["queja"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Fallback: sin queja detectada"""
        return {
            "queja": {
                "hay_queja": False,
                "severidad": None,
                "dimension_principal": None,
                "tipo_expresion": None,
                "resuelta": None,
                "categoria_rag": "",
                "evidencia": "Fallback: no se detectó expresión de queja o insatisfacción"
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validaciones de lógica de negocio"""
        q = result["queja"]
        
        # Coherencia hay_queja con otros campos
        if q["hay_queja"]:
            assert q["severidad"] is not None, \
                "hay_queja=true requiere severidad no null"
            assert q["dimension_principal"] is not None, \
                "hay_queja=true requiere dimension_principal no null"
            # categoria puede ser string vacío si no se pudo clasificar más
        else:
            assert q["severidad"] is None, \
                "hay_queja=false requiere severidad null"
            assert q["dimension_principal"] is None, \
                "hay_queja=false requiere dimension_principal null"
        
        # Evidencia mínima
        evidencia_words = q["evidencia"].split()
        assert len(evidencia_words) >= 5, \
            f"evidencia debe tener al menos 5 palabras, tiene {len(evidencia_words)}"

