"""
Prompt 09: Promotion Mention Detection + RAG
Detecta si el asesor mencionó promoción o descuento
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class PromotionMentionDetector(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_mencion_promocion"
    
    def get_instructions_template(self, **kwargs) -> str:
        """
        Template de instrucciones SIN el transcript.
        
        Args:
            **kwargs: Debe incluir 'rag_chunks' con promociones vigentes
        """
        # Obtener chunks RAG de promociones
        rag_chunks = kwargs.get("rag_chunks", "[Sin chunks RAG de promociones disponibles]")
        
        # Leo el archivo completo para incluirlo
        import os
        prompt_file = os.path.join(
            os.path.dirname(__file__),
            "09_promotions_compliance_check.txt"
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
            template = template.replace('{CHUNKS_PROMOS}', rag_chunks)
            
            return template
            
        except Exception:
            # Fallback si el archivo no se puede leer
            return f"""
[OBJETIVO]
Detectar si el asesor mencionó promoción o descuento durante la atención en farmacia.

Identificar: SI mencionó, QUÉ tipo, QUIÉN inició, SI se aplicó.

REGLA: Solo contar menciones EXPLÍCITAS con palabras clave de promoción/descuento.

[RAG - CATÁLOGO DE PROMOCIONES]
Promociones vigentes desde Milvus:
Formato: SKU | Producto | Tipo_Promo | Descripción | Vigencia_Inicio | Vigencia_Fin
{rag_chunks}

[TIPOS DE PROMOCIÓN Y PALABRAS CLAVE]

Detectar tipo según palabras clave:

DESCUENTO_MIA:
- Frases: "descuento Mia", "beneficio Mia", "precio Mia", "tarjeta Mia", "cliente Mia"
- Ejemplos: "con el descuento Mia", "beneficio de cliente Mia"

PRECIO_REVISTA:
- Frases: "precio revista", "catálogo", "revista", "precio especial revista"
- Ejemplos: "está en precio revista", "precio de catálogo"

MEGAOFERTA:
- Frases: "megaoferta", "mega oferta", "súper oferta", "ofertón"
- Ejemplos: "está en megaoferta", "gran oferta especial"

DESCUENTO_PORCENTUAL:
- Frases: "[N]% descuento", "[N]% off", "[N] por ciento off", "rebaja del [N]%"
- Ejemplos: "10% de descuento", "30 por ciento off"

2X1_3X2:
- Frases: "dos por uno", "2x1", "lleva 2 paga 1", "3x2", "lleva 3 paga 2"
- Ejemplos: "llevando dos paga uno", "promoción 3x2"

COMBO_PACK:
- Frases: "combo", "pack", "paquete", "llévelos juntos", "en conjunto"
- Ejemplos: "combo especial", "pack de productos"

OTRO:
- Frases genéricas: "descuento", "oferta", "promoción", "rebaja", "precio especial", "sale"
- Cuando no encaja en categorías específicas

NO CUENTA como mención:
❌ Solo precio sin contexto: "son $5", "le queda en $7"
❌ "Es buen precio" o "precio especial" SIN palabra clave explícita
❌ Cliente pregunta pero asesor no confirma existencia

[INICIATIVA EN LA MENCIÓN]

Si hay mención, determinar quién inició:

ASESOR_PROACTIVO:
- Asesor menciona promoción SIN que cliente pregunte
- Ofrece descuento por iniciativa propia
Ejemplo: Cliente pide producto → Asesor: "está en megaoferta"

ASESOR_REACTIVO:
- Cliente pregunta por promoción/descuento
- Asesor responde confirmando
Ejemplo: Cliente: "¿tiene descuento?" → Asesor: "Sí, precio revista"

CLIENTE:
- Cliente menciona promoción primero
- Asesor solo confirma o procesa
Ejemplo: Cliente: "Dame el de la megaoferta" → Asesor: "Ok"

NO_DETERMINADO:
- No se puede determinar quién inició
- Conversación ambigua

IMPORTANTE: Para KPI de desempeño, solo contar iniciativa="asesor_proactivo".

[APLICACIÓN DE LA PROMOCIÓN]

Si hay mención, determinar si se aplicó:

APLICADA (promocion_aplicada=true):
- Cliente acepta la promoción mencionada
- Señales de cierre con descuento
- Cliente compra con beneficio aplicado
Ejemplo: "Con Mia $5" → Cliente acepta → Compra

NO APLICADA (promocion_aplicada=false):
- Cliente rechaza la promoción
- Promoción no aplica al producto comprado
- Cliente no califica
Ejemplo: "Con Mia $8" → "No tengo Mia" → Paga normal

INDETERMINADO (promocion_aplicada=null):
- Sin suficiente información
- Conversación se corta antes de confirmar
- No se puede determinar

[CALIDAD DE LA COMUNICACIÓN]

Si hay mención, evaluar qué tan bien comunicó:

MINIMA:
- Solo menciona que existe promoción
- No da detalles del beneficio
Ejemplos: "Tiene descuento", "Está en promo"

BASICA:
- Menciona tipo de promoción
- Da precio con descuento O porcentaje
Ejemplos: "Con Mia $5", "20% de descuento"

COMPLETA:
- Menciona tipo Y beneficio numérico claro
- Da precio antes/después O porcentaje + monto
- Enfatiza el ahorro
Ejemplos: "Antes $10, con megaoferta solo $7, ahorra $3"

[VALIDACIÓN CON CATÁLOGO]

existe_en_catalogo = true si:
- El tipo de promoción mencionado existe en RAG vigente HOY
- O el producto tiene promoción activa en RAG

existe_en_catalogo = false si:
- No se puede validar en RAG (sin info suficiente)
- O no aparece en catálogo
- O promoción vencida

Usar fecha actual: Monday, October 13, 2025 para validar vigencia.

[VARIANTES ASR Y COLOQUIALES]

DESCUENTO: descuento, dto, desc, rebaja, oferta, promo, promoción, sale, especial, de descuento, $ off, menos

REVISTA: revista, catálogo, folleto, precio revista

MIA: Mia, mía, farmamia, beneficio mia, cliente mia, tarjeta mia

MEGAOFERTA: megaoferta, mega oferta, súper oferta, mega, ofertón, gran oferta

PORCENTAJE: [N]%, [N] por ciento, [N] porciento

2X1_3X2: 2x1, dos por uno, dos por 1, lleva 2 paga 1, 3x2, tres por dos, lleva 3 paga 2

COMBO: combo, pack, paquete, llévelos juntos

[EJEMPLOS COMPACTOS]

ASESOR PROACTIVO - DESCUENTO MIA:
"Con el descuento Mia $2.30"
→ mencion=true, tipo=DESCUENTO_MIA, iniciativa=asesor_proactivo, calidad=basica

PRECIO REVISTA:
"Está en precio revista a $8.50"
→ mencion=true, tipo=PRECIO_REVISTA, iniciativa=asesor_proactivo, calidad=basica

SOLO PRECIO (no cuenta):
"Son $5.50" [sin palabra clave]
→ mencion=false

CLIENTE PREGUNTA:
Cliente: "¿Tiene descuento?" → Asesor: "Sí, con Mia"
→ mencion=true, tipo=DESCUENTO_MIA, iniciativa=asesor_reactivo

MENCIONADA NO APLICADA:
"Con Mia $8" → Cliente: "No tengo" → Paga $10
→ mencion=true, promocion_aplicada=false

MEGAOFERTA COMPLETA:
"Megaoferta, antes $10 ahora $7, ahorra $3"
→ mencion=true, tipo=MEGAOFERTA, iniciativa=asesor_proactivo, calidad=completa

[OUTPUT JSON]
{{
  "mencion_promocion": {{
    "hay_mencion": true | false,
    "tipo_promocion": "DESCUENTO_MIA | PRECIO_REVISTA | MEGAOFERTA | DESCUENTO_PORCENTUAL | 2X1_3X2 | COMBO_PACK | OTRO | null",
    "iniciativa": "asesor_proactivo | asesor_reactivo | cliente | no_determinado | null",
    "promocion_aplicada": true | false | null,
    "calidad_comunicacion": "minima | basica | completa | null",
    "existe_en_catalogo": true | false,
    "evidencia": ""
  }}
}}

Donde:
- hay_mencion: true si usa palabras clave de promoción/descuento
- tipo_promocion: categoría específica (null si hay_mencion=false)
- iniciativa: quién mencionó primero (null si hay_mencion=false)
- promocion_aplicada: si se concretó el beneficio (null si indeterminado)
- calidad_comunicacion: qué tan bien comunicó (null si hay_mencion=false)
- existe_en_catalogo: validación con RAG
- evidencia: frase textual (5-20 palabras, vacío si hay_mencion=false)

[VALIDACIÓN DE SALIDA]

✓ Si hay_mencion=true, entonces tipo_promocion NO puede ser null
✓ Si hay_mencion=true, entonces iniciativa NO puede ser null
✓ Si hay_mencion=true, entonces calidad_comunicacion NO puede ser null
✓ Si hay_mencion=true, entonces evidencia NO puede estar vacía (5-20 palabras)
✓ Si hay_mencion=false, entonces tipo, iniciativa, calidad deben ser null
✓ tipo_promocion debe ser uno de los 7 valores listados
✓ evidencia debe contener al menos una palabra clave de promoción
"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "mencion_promocion": {
                    "type": "object",
                    "properties": {
                        "hay_mencion": {"type": "boolean"},
                        "tipo_promocion": {
                            "anyOf": [
                                {
                                    "type": "string",
                                    "enum": [
                                        "DESCUENTO_MIA", "PRECIO_REVISTA", "MEGAOFERTA",
                                        "DESCUENTO_PORCENTUAL", "2X1_3X2", "COMBO_PACK", "OTRO"
                                    ]
                                },
                                {"type": "null"}
                            ]
                        },
                        "iniciativa": {
                            "anyOf": [
                                {
                                    "type": "string",
                                    "enum": [
                                        "asesor_proactivo", "asesor_reactivo",
                                        "cliente", "no_determinado"
                                    ]
                                },
                                {"type": "null"}
                            ]
                        },
                        "promocion_aplicada": {
                            "anyOf": [
                                {"type": "boolean"},
                                {"type": "null"}
                            ]
                        },
                        "calidad_comunicacion": {
                            "anyOf": [
                                {"type": "string", "enum": ["minima", "basica", "completa"]},
                                {"type": "null"}
                            ]
                        },
                        "existe_en_catalogo": {"type": "boolean"},
                        "evidencia": {
                            "type": "string",
                            "minLength": 5
                        }
                    },
                    "required": [
                        "hay_mencion", "tipo_promocion", "iniciativa",
                        "promocion_aplicada", "calidad_comunicacion",
                        "existe_en_catalogo", "evidencia"
                    ],
                    "additionalProperties": False
                }
            },
            "required": ["mencion_promocion"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Fallback: sin mención de promoción"""
        return {
            "mencion_promocion": {
                "hay_mencion": False,
                "tipo_promocion": None,
                "iniciativa": None,
                "promocion_aplicada": None,
                "calidad_comunicacion": None,
                "existe_en_catalogo": False,
                "evidencia": "Fallback: no se detectó mención de promoción o descuento"
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """Validar coherencia hay_mencion con otros campos"""
        m = result["mencion_promocion"]
        
        if m["hay_mencion"]:
            # Si hay mención, estos campos NO pueden ser null
            assert m["tipo_promocion"] is not None, \
                "hay_mencion=true → tipo_promocion no puede ser null"
            assert m["iniciativa"] is not None, \
                "hay_mencion=true → iniciativa no puede ser null"
            assert m["calidad_comunicacion"] is not None, \
                "hay_mencion=true → calidad_comunicacion no puede ser null"
        else:
            # Si no hay mención, deben ser null
            assert m["tipo_promocion"] is None, \
                "hay_mencion=false → tipo_promocion debe ser null"
            assert m["iniciativa"] is None, \
                "hay_mencion=false → iniciativa debe ser null"
            assert m["calidad_comunicacion"] is None, \
                "hay_mencion=false → calidad_comunicacion debe ser null"
        
        # Evidencia mínima
        evidencia_words = m["evidencia"].split()
        assert len(evidencia_words) >= 5, \
            f"evidencia debe tener al menos 5 palabras, tiene {len(evidencia_words)}"

