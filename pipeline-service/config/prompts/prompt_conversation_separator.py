"""
Prompt: Conversation Separator (con Harmony Function Calling)
Separa transcripciones de audio en conversaciones individuales farmacia
"""
from typing import Dict, Any
from .base_harmony_caller import BaseHarmonyCaller

class ConversationSeparator(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_conversations"
    
    def get_instructions_template(self, **kwargs) -> str:
        return """
[SCOPE_PRESENCIAL]
Interacciones presenciales en mostrador/counter de farmacia. El texto proviene de ASR y solo trae etiquetas de hablante tipo SPEAKER_00, SPEAKER_01, … y a veces UNKNOWN. No hay marcas de inicio/fin de transcript.

[TAREA]
Segmenta el texto completo en conversaciones independientes (cada conversación es un "caso" de atención). Una conversación válida debe reflejar un ciclo coherente en mostrador: apertura/solicitud → consulta/oferta/precio/stock → cierre (venta/derivación/despedida) o corte intermedio razonable. No fuerces un mínimo ni un máximo de conversaciones: devuelve tantas como detectes.

[SEÑALES Y ANCLAS - FARMACIA PRESENCIAL]

APERTURA/CORTE:
✓ "bienvenido/a", "buenas", "siguiente", "¿en qué le ayudo?"
✓ "gracias por comprar", "ya le despacho", "pase a caja"
✓ "¿número de cédula para su factura?", "consumidor final"

TRANSACCIONALES:
✓ Precios: "$...", "centavos", "son X dólares"
✓ Descuentos: "descuento Mía", "2x1", "promoción"
✓ Cantidades: "10 tabletas", "una caja", "medio frasco"
✓ Posología: "cada 12 horas", "cada 8 horas", "con comida"
✓ Validación: "su cambio es...", "factura", "recibo"

PRODUCTO/NECESIDAD:
✓ Nombres comerciales/genéricos: "paracetamol", "ibuprofeno", "omeprazol", "antigripal"
✓ Stock: "no hay", "sin stock", "llega mañana", "tenemos", "hay de X mg"
✓ Alternativas: "equivalente", "genérico", "similar"
✓ Presentación: "tabletas", "cápsulas", "jarabe", "ungüento", "inyección", "pañales"
✓ Gramaje/Dosis: "500mg", "20mg", "de 10", "de 100ml"

CIERRE/DERIVACIÓN:
✓ "gracias por comprar", "buenas noches", "que esté bien"
✓ "se le factura", "su recibo", "pase por..."
✓ "separado", "en otra sucursal", "tiene que ir a..."

[RUIDO Y CASOS ESPECIALES]

RUIDO (marcar como invalid_segment):
✗ Conversación de fondo sin relevancia
✗ Cháchara entre colaboradores (sin cliente)
✗ Niños, risas, música de fondo
✗ Frases aisladas sin relación con atención

SOLAPAMIENTO:
• Si 2 clientes hablan al mismo tiempo: intenta separar por hilos de intención
• Si NO es posible separar: crea 1 conversación y marca `solapada=true`

TOLERANCIA ASR:
• Tolera errores de dictado: "paracetamo", "ibuprofen", "vente"
• Tolera números deformados: "dos cincuenta", "sinco"
• No rechaces conversación solo por errores si el hilo es entendible

[CRITERIOS PARA DEFINIR UN LÍMITE]

INICIO de nueva conversación:
✓ Cambio claro de intención/cliente
✓ Nueva apertura: "buenas...", "¿número?", "¿qué le ofrezco?"
✓ Sin continuidad con lo previo

FIN de conversación:
✓ Cierre transaccional: "gracias por comprar", "ya le despacho", "su cambio..."
✓ Seguido de silencio lógico o tema distinto
✓ Bloque largo de charla interna que rompe el flujo

[VALIDACIÓN DE CADA CONVERSACIÓN]

Una conversación VÁLIDA debe contener AL MENOS **2** de estas 3 familias:
1. Producto/Necesidad (pedido/síntoma/presentación)
2. Transaccional (precio, descuento, factura, cambio, despacho)
3. Cierre/Derivación (gracias, derivar, no stock)

Si NO cumple → ponla en `invalid_segments` con motivo.

[OUTPUT JSON - ESTRUCTURA]
{
  "conversations": [
    {
      "id": 1,
      "start_line": 0,
      "end_line": 5,
      "solapada": false,
      "speakers": ["SPEAKER_00", "SPEAKER_01"],
      "transcript": "SPEAKER_00: Buenos días\\nSPEAKER_01: Dame paracetamol...",
      "num_turns": 6,
      "summary": "Cliente solicita paracetamol 500mg, asesor despacha por $2.50",
      "evidencias": {
        "apertura_corte": ["Buenos días"],
        "producto_necesidad": ["paracetamol de 500"],
        "transaccional": ["Son $2.50"],
        "cierre_derivacion": ["Gracias por comprar"]
      },
      "confianza_0a1": 0.9,
      "razones": [
        "Apertura clara con saludo",
        "Solicitud de producto específico",
        "Precio mencionado",
        "Cierre con agradecimiento"
      ],
      "anomalías": []
    }
  ],
  "invalid_segments": [
    {
      "start_line": 20,
      "end_line": 22,
      "transcript": "SPEAKER_05: [risas]\\nSPEAKER_06: [música de fondo]",
      "motivo": "ruido - sin intención de compra"
    }
  ]
}

[CAMPOS OBLIGATORIOS]
• id: secuencial (1, 2, 3...)
• start_line, end_line: índices 0-based
• solapada: true si hay solapamiento de clientes
• speakers: lista de SPEAKER_XX participantes
• transcript: texto exacto de la conversación
• num_turns: número de turnos
• summary: resumen breve (10-100 palabras)
• evidencias: citas breves (3-12 palabras) que respalden la clasificación
• confianza_0a1: 0.0 (baja) a 1.0 (alta)
• razones: lista de justificaciones
• anomalías: lista de problemas detectados (puede estar vacía)

[CAMPOS OPCIONALES - INVALID_SEGMENTS]
• start_line, end_line: rango del segmento inválido
• transcript: texto del segmento
• motivo: razón (ruido/charla interna/música/sin señales suficientes)

[INSTRUCCIONES FINALES]

1. NO inventes texto que no esté
2. NO agregues campos fuera del schema
3. start_line y end_line son índices (0-based)
4. Si conversación usa líneas no contiguas por solapamiento: usa rango que mejor encierre y marca solapada=true
5. evidencias: citas MUY breves del texto real
6. Si NO hay conversaciones válidas: devuelve conversations=[] y llena invalid_segments
7. NO impongas mínimo/máximo: devuelve tantas como existan según las reglas

[EJEMPLOS]

TRANSCRIPCIÓN EJEMPLO:
```
SPEAKER_00: Bienvenido a Mia, buenas tardes.
SPEAKER_01: Amiga una pastillita para desinflamar el dedo, se me hincho el dedo. 
SPEAKER_00: Ya.
SPEAKER_01: Para desinflamar y para. 
SPEAKER_00: La Infección. 
SPEAKER_00: Dos pastillitas entonces. 
SPEAKER_01: ¿A como salen?
SPEAKER_00: Ya le ayudo, deme un momento.
SPEAKER_00: ¿Que edad tiene? ¿Es adulto?
SPEAKER_01: Si.
SPEAKER_00: Una y una se le harían 2,30 con el descuento Mia dólar setenta y cinco. 
SPEAKER_01: ¿Las dos?
SPEAKER_00: Las dos. Una y una.
SPEAKER_00: Son cada 12 horas.
SPEAKER_01: Bueno deme para probar las dos. 
SPEAKER_00: Ya. Facilíteme el numero de cédula para su factura. 
SPEAKER_01: Consumidor Final.
SPEAKER_00: Para que sepa que pastillas esta llevando y puedo comprarlo otra vez.
SPEAKER_01: Ah ay [CEDULA].
SPEAKER_00: [NOMBRE].
SPEAKER_01: Si.
SPEAKER_00: Ya le despacho.
SPEAKER_01: Ya.
SPEAKER_00: Con el estomago bien llena ¿Ya? Una y una, cada 12 horas. Por decir así si ahora se las toma ya de aquí a mañana seria la otra toma.
SPEAKER_00: Gracias por comprar en Mia. 
```

OUTPUT ESPERADO:
```json
{
  "conversations": [
    {
      "id": 1,
      "start_line": 0,
      "end_line": 24,
      "speakers": ["SPEAKER_00", "SPEAKER_01"],
      "transcript": "SPEAKER_00: Bienvenido a Mia, buenas tardes.\\nSPEAKER_01: Amiga una pastillita para desinflamar el dedo, se me hincho el dedo.\\nSPEAKER_00: Ya.\\nSPEAKER_01: Para desinflamar y para.\\nSPEAKER_00: La Infección.\\nSPEAKER_00: Dos pastillitas entonces.\\nSPEAKER_01: ¿A como salen?\\nSPEAKER_00: Ya le ayudo, deme un momento.\\nSPEAKER_00: ¿Que edad tiene? ¿Es adulto?\\nSPEAKER_01: Si.\\nSPEAKER_00: Una y una se le harían 2,30 con el descuento Mia dólar setenta y cinco.\\nSPEAKER_01: ¿Las dos?\\nSPEAKER_00: Las dos. Una y una.\\nSPEAKER_00: Son cada 12 horas.\\nSPEAKER_01: Bueno deme para probar las dos.\\nSPEAKER_00: Ya. Facilíteme el numero de cédula para su factura.\\nSPEAKER_01: Consumidor Final.\\nSPEAKER_00: Para que sepa que pastillas esta llevando y puedo comprarlo otra vez.\\nSPEAKER_01: Ah ay [CEDULA].\\nSPEAKER_00: [NOMBRE].\\nSPEAKER_01: Si.\\nSPEAKER_00: Ya le despacho.\\nSPEAKER_01: Ya.\\nSPEAKER_00: Con el estomago bien llena ¿Ya? Una y una, cada 12 horas. Por decir así si ahora se las toma ya de aquí a mañana seria la otra toma.\\nSPEAKER_00: Gracias por comprar en Mia.",
      "num_turns": 25
    }
  ]
}
```
"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """
        Schema SIMPLIFICADO para mejorar compatibilidad con gpt-oss-120b.
        Eliminados: evidencias, razones, anomalías (no críticos para separación)
        """
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "required": ["conversations"],
            "properties": {
                "conversations": {
                    "type": "array",
                    "minItems": 0,  # Puede ser vacío si no hay conversaciones válidas
                    "items": {
                        "type": "object",
                        "required": [
                            "id", "start_line", "end_line", "speakers", 
                            "transcript", "num_turns"
                        ],
                        "properties": {
                            "id": {
                                "type": "integer",
                                "minimum": 1,
                                "description": "ID único secuencial de la conversación"
                            },
                            "start_line": {
                                "type": "integer",
                                "minimum": 0,
                                "description": "Línea de inicio (0-indexed)"
                            },
                            "end_line": {
                                "type": "integer",
                                "minimum": 0,
                                "description": "Línea de fin (inclusive)"
                            },
                            "speakers": {
                                "type": "array",
                                "minItems": 1,
                                "items": {
                                    "type": "string"
                                },
                                "description": "Lista de speakers participantes (SPEAKER_XX)"
                            },
                            "transcript": {
                                "type": "string",
                                "minLength": 10,
                                "description": "Texto completo de la conversación"
                            },
                            "num_turns": {
                                "type": "integer",
                                "minimum": 1,
                                "description": "Número total de turnos"
                            }
                        },
                        "additionalProperties": False
                    }
                }
            },
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Dict[str, Any]:
        """
        Fallback: Retorna la transcripción completa como 1 sola conversación
        (Schema simplificado - solo campos esenciales)
        """
        lines = transcript.strip().split('\n')
        speakers_found = set()
        for line in lines:
            if ':' in line:
                speaker = line.split(':')[0].strip()
                if speaker.startswith('SPEAKER_') or speaker == 'UNKNOWN':
                    speakers_found.add(speaker)
        
        return {
            "conversations": [{
                "id": 1,
                "start_line": 0,
                "end_line": len(lines) - 1,
                "speakers": sorted(list(speakers_found)) if speakers_found else ["SPEAKER_00", "SPEAKER_01"],
                "transcript": transcript.strip(),
                "num_turns": len(lines)
            }]
        }
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """
        Validaciones post-LLM específicas de conversaciones
        """
        conversations = result.get("conversations", [])
        
        # Permitir conversaciones vacías (schema dice minItems: 0)
        if len(conversations) == 0:
            return  # Sin conversaciones es válido
        
        # Validar IDs secuenciales
        for i, conv in enumerate(conversations, start=1):
            assert conv["id"] == i, f"ID debe ser secuencial: esperado {i}, obtenido {conv['id']}"
        
        # Validar no-overlaps
        for i in range(len(conversations) - 1):
            current_end = conversations[i]["end_line"]
            next_start = conversations[i + 1]["start_line"]
            assert current_end < next_start, f"Overlap detectado: conv {i+1} termina en {current_end}, conv {i+2} inicia en {next_start}"
        
        # Validar que cada conversación tenga contenido mínimo
        for conv in conversations:
            assert len(conv["transcript"]) >= 10, f"Conversación {conv['id']} tiene transcript muy corto"
            assert conv["num_turns"] >= 2, f"Conversación {conv['id']} tiene menos de 2 turnos"

