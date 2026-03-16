"""
Prompt 08: Sentiment Analysis
Evalúa el sentimiento emocional predominante del cliente
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class SentimentAnalyzer(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_sentimiento_cliente"
    
    def get_instructions_template(self, **kwargs) -> str:
        """Template de instrucciones SIN el transcript"""
        #  Leo el archivo completo para incluirlo
        import os
        prompt_file = os.path.join(
            os.path.dirname(__file__),
            "08_customer_sentiment.txt"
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
            return template
            
        except Exception:
            # Fallback si el archivo no se puede leer
            return """
[OBJETIVO]
Evaluar el sentimiento emocional PREDOMINANTE del cliente durante la interacción.

Sentimiento = Actitud emocional del cliente, expresada en tono, palabras y comportamiento.

IMPORTANTE: Este análisis evalúa SENTIMIENTO (emoción), NO resultado comercial (si compró o no).

[CONTEXTO DE ANÁLISIS]

Este análisis es independiente de:
- Si compró o no (evaluado en Prompt 04)
- Si hubo queja (evaluado en Prompt 07)
- Si necesidad resuelta (evaluado en Prompt 03)

Enfoque: Evaluar ACTITUD EMOCIONAL del cliente.

Ejemplos:
✓ Cliente satisfecho (positivo) aunque no compre por falta de stock
✓ Cliente compra (venta) aunque esté molesto por precio (negativo)
✓ Cliente neutral en transacción sin emociones destacadas

[REGLA DE PRIORIZACIÓN]

Si sentimiento cambia durante conversación:
- Priorizar TRAMO FINAL (último 30% de conversación)
- El cierre determina experiencia que cliente se lleva
- Excepción: Momento muy negativo intenso sobrescribe

Ejemplos:
"Inicio neutral → Final positivo" → Sentimiento: POSITIVO
"Inicio positivo → Final negativo" → Sentimiento: NEGATIVO
"Inicio negativo → Recuperación → Final positivo" → Sentimiento: POSITIVO

MOMENTO INTENSO:
Si hay momento muy negativo (queja severa, escalamiento):
→ Sentimiento NEGATIVO aunque termine neutral/leve positivo

[ESCALA DE SENTIMIENTO]

POSITIVO:
Señales de satisfacción o actitud amable:
- Agradecimientos: "Muchas gracias", "Excelente", "Perfecto"
- Satisfacción: "Justo lo que necesitaba", "Qué bien"
- Tono cálido: "Buenos días" energético, despedidas cordiales
- Elogios: "Muy buen servicio", "Amable", "Ayudaron mucho"
- Compra satisfecho, regresa después de buena experiencia

NEUTRAL:
Interacción transaccional sin carga emocional notable:
- Respuestas breves: "Ok", "Sí", "No", "Ya"
- Tono plano, profesional, funcional
- Cliente con prisa pero cortés (prisa ≠ molestia)
- Completa transacción sin comentarios positivos ni negativos
- Conversación funcional sin momentos destacados
- Ni agradecimientos efusivos ni quejas

NEGATIVO:
Señales de insatisfacción, molestia o frustración:
- Quejas: "Qué mal", "Pésimo", "Terrible", "Decepcionante"
- Frustración: "Uff", "No puede ser", "Otra vez lo mismo"
- Tono elevado, molesto, sarcástico, cortante
- Rechaza/critica: "Muy caro", "Mala atención", "No sirve"
- Amenazas: "No vuelvo", "Voy a reclamar"
- Se va sin comprar estando molesto
- Comparaciones negativas: "En otra farmacia mejor"

[INTENSIDAD DEL SENTIMIENTO]

Si sentimiento es positivo o negativo, evaluar fuerza:

LEVE (intensidad="leve"):
- Una o dos señales sutiles
- Expresión breve sin énfasis
- Ejemplos: "Gracias", "Ok, bien", "Un poco caro"

MODERADA (intensidad="moderada"):
- Varias señales claras
- Expresión directa con énfasis
- Ejemplos: "Muy bien, gracias", "Excelente", "Muy caro, no compro"

FUERTE (intensidad="fuerte"):
- Múltiples señales intensas
- Énfasis alto, repetición, superlativos
- Ejemplos: "Muchísimas gracias, excelente", "Pésimo, horrible, no vuelvo"

Si sentimiento es neutral → intensidad = null (no aplica)

[AMBIVALENCIA]

Marcar ambivalencia_detectada=true si:
- Cliente expresa satisfacción Y insatisfacción en proporción similar
- Agradece pero también reclama
- Compra pero queda insatisfecho con algo
- Ejemplo: "Gracias por atender, pero muy caro"

Si hay ambivalencia, clasificar según señal DOMINANTE:
- Si positivo > negativo → sentimiento=positivo, ambivalencia=true
- Si negativo > positivo → sentimiento=negativo, ambivalencia=true
- Si 50-50 → sentimiento=neutral, ambivalencia=true

[CAMBIO DE SENTIMIENTO]

Marcar cambio_observado=true si:
- Sentimiento cambia claramente durante conversación
- Inicio y final tienen tonos diferentes
- Recuperación de servicio efectiva (negativo → positivo)
- Deterioro de experiencia (positivo → negativo)

En evidencia: Mencionar el cambio y dirección.

[EJEMPLOS COMPACTOS]

POSITIVO FUERTE:
"Muchas gracias, excelente atención, muy amables" + tono satisfecho
→ sentimiento=positivo, intensidad=fuerte

POSITIVO MODERADO:
"Gracias, perfecto" + compra satisfecho
→ sentimiento=positivo, intensidad=moderada

POSITIVO LEVE:
"Gracias" [breve] + obtiene producto + se va
→ sentimiento=positivo, intensidad=leve

NEUTRAL TRANSACCIONAL:
"Dame X" → [entrega] → "Ok" [se va sin más]
→ sentimiento=neutral

NEUTRAL CON PRISA:
"Rápido, paracetamol" → [despacha] → "Ya" [se va apurado]
→ sentimiento=neutral (prisa no es molestia)

NEGATIVO LEVE:
"Un poco caro" pero compra igual sin mayor énfasis
→ sentimiento=negativo, intensidad=leve

NEGATIVO MODERADO:
"Muy caro, no compro" + tono molesto + se va
→ sentimiento=negativo, intensidad=moderada

NEGATIVO FUERTE:
"Qué pésimo servicio, no vuelvo más, voy a reclamar"
→ sentimiento=negativo, intensidad=fuerte

CAMBIO POSITIVO (recuperación):
Inicio: "Qué mal servicio" [negativo]
Final: "Ah ok, gracias por ayudar" [positivo]
→ sentimiento=positivo, cambio_observado=true, evidencia="recuperación efectiva"

AMBIVALENCIA:
"Gracias por atender bien, pero los precios son carísimos"
→ sentimiento=positivo (domina agradecimiento), ambivalencia_detectada=true

[EVIDENCIA]

Proporcionar cita textual que demuestra sentimiento (5-20 palabras):
- Incluir expresiones emocionales clave del cliente
- Si cambió sentimiento, mencionar cambio y citar tramo final
- Usar citas textuales cuando sea posible

Ejemplos:
✓ "Cliente dice 'muchas gracias, excelente', tono muy satisfecho"
✓ "Cliente molesto 'muy caro, no compro', se va insatisfecho"
✓ "Interacción funcional sin expresiones emocionales, tono neutral"
✓ "Inicia molesto 'qué mal', termina 'gracias por ayudar' [positivo]"
✗ "Bien" (muy corto, falta contexto)
✗ "" (vacío no permitido)

[OUTPUT JSON]
{{
  "sentimiento_cliente": {{
    "sentimiento": "positivo | neutral | negativo",
    "intensidad": "leve | moderada | fuerte | null",
    "cambio_observado": true | false,
    "ambivalencia_detectada": true | false,
    "evidencia": ""
  }}
}}

Donde:
- sentimiento: actitud emocional predominante
- intensidad: fuerza del sentimiento (null si neutral)
- cambio_observado: si sentimiento cambió durante interacción
- ambivalencia_detectada: si expresó señales mixtas
- evidencia: cita textual (5-20 palabras)

[VALIDACIÓN DE SALIDA]

✓ sentimiento debe ser exactamente: "positivo", "neutral" o "negativo"
✓ evidencia NO puede estar vacía (5-20 palabras)
✓ Si sentimiento="positivo" o "negativo", intensidad NO puede ser null
✓ Si sentimiento="neutral", intensidad debe ser null
✓ intensidad debe ser: "leve", "moderada", "fuerte" o null
✓ cambio_observado debe ser boolean (true/false)
✓ ambivalencia_detectada debe ser boolean (true/false)
✓ Si cambio_observado=true, debe mencionarse en evidencia
✓ Si ambivalencia_detectada=true, evidencia debe tener señales mixtas
"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "sentimiento_cliente": {
                    "type": "object",
                    "properties": {
                        "sentimiento": {
                            "type": "string",
                            "enum": ["positivo", "neutral", "negativo"]
                        },
                        "intensidad": {
                            "anyOf": [
                                {"type": "string", "enum": ["leve", "moderada", "fuerte"]},
                                {"type": "null"}
                            ]
                        },
                        "cambio_observado": {"type": "boolean"},
                        "ambivalencia_detectada": {"type": "boolean"},
                        "evidencia": {
                            "type": "string",
                            "minLength": 5
                        }
                    },
                    "required": [
                        "sentimiento", "intensidad", "cambio_observado",
                        "ambivalencia_detectada", "evidencia"
                    ],
                    "additionalProperties": False
                }
            },
            "required": ["sentimiento_cliente"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Fallback: neutral por defecto"""
        return {
            "sentimiento_cliente": {
                "sentimiento": "neutral",
                "intensidad": None,
                "cambio_observado": False,
                "ambivalencia_detectada": False,
                "evidencia": "Fallback: conversación sin señales emocionales claras detectables"
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validar coherencia intensidad/sentimiento"""
        sc = result["sentimiento_cliente"]
        
        # Verificar enum
        assert sc["sentimiento"] in {"positivo", "neutral", "negativo"}, \
            "sentimiento debe ser positivo/neutral/negativo"
        
        # Coherencia intensidad
        if sc["sentimiento"] == "neutral":
            assert sc["intensidad"] is None, \
                "neutral → intensidad debe ser null"
        else:
            assert sc["intensidad"] in {"leve", "moderada", "fuerte"}, \
                "positivo/negativo → intensidad debe ser leve/moderada/fuerte"
        
        # Evidencia mínima
        ev = (sc.get("evidencia") or "").strip()
        assert len(ev.split()) >= 5, \
            "evidencia debe tener al menos 5 palabras"

