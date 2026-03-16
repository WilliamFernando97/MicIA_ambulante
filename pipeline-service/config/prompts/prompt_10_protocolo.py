"""
Prompt 10: Protocol Compliance Evaluation
Evalúa cumplimiento del protocolo de atención con 10 parámetros ponderados
IMPORTANTE: Depende de resultados de Prompt 06 (cross-selling) y Prompt 09 (promoción)
"""
from typing import Dict, Any, Optional
from .base_harmony_caller import BaseHarmonyCaller

class ProtocolComplianceEvaluator(BaseHarmonyCaller):
    
    def get_tool_name(self) -> str:
        return "emit_protocolo_eval"
    
    def get_instructions_template(self, **kwargs) -> str:
        """
        Template de instrucciones SIN el transcript.
        
        IMPORTANTE: Este prompt REQUIERE resultados de otros prompts:
        - prompt_06_result: Resultado del análisis de cross-selling
        - prompt_09_result: Resultado del análisis de promociones
        
        Args:
            **kwargs: Debe incluir 'prompt_06_result' y 'prompt_09_result'
        """
        # Obtener resultados de otros prompts
        prompt_06 = kwargs.get("prompt_06_result", {})
        prompt_09 = kwargs.get("prompt_09_result", {})
        
        # Extraer información relevante de cross-selling
        cross_selling_info = ""
        if prompt_06 and "cross_selling" in prompt_06:
            cs = prompt_06["cross_selling"]
            cross_selling_info = f"""
[INFORMACIÓN DE PROMPT 06 - CROSS-SELLING]
- Ocurrió: {cs.get("ocurrio", False)}
- Tipo de oferta: {cs.get("tipo_oferta", "N/A")}
- Producto ofrecido: {cs.get("producto_ofrecido", "N/A")}
- Aceptado: {cs.get("aceptado", "N/A")}
"""
        
        # Extraer información relevante de promoción
        promocion_info = ""
        if prompt_09 and "mencion_promocion" in prompt_09:
            promo = prompt_09["mencion_promocion"]
            promocion_info = f"""
[INFORMACIÓN DE PROMPT 09 - PROMOCIÓN]
- Hay mención: {promo.get("hay_mencion", False)}
- Tipo promoción: {promo.get("tipo_promocion", "N/A")}
- Iniciativa: {promo.get("iniciativa", "N/A")}
- Calidad comunicación: {promo.get("calidad_comunicacion", "N/A")}
"""
        
        # Leo el archivo completo para incluirlo
        import os
        prompt_file = os.path.join(
            os.path.dirname(__file__),
            "10_protocol_compliance_text_only_v1.txt"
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
            
            # Agregar información de dependencias al inicio
            full_template = f"""{template}

{cross_selling_info}

{promocion_info}

NOTA: Usa la información de Prompt 06 y 09 para evaluar los parámetros de cross-selling y promoción."""
            
            return full_template
            
        except Exception:
            # Fallback mínimo si el archivo no se puede leer
            return f"""
[OBJETIVO]
Evaluar cumplimiento del protocolo de atención en mostrador de farmacia con 10 parámetros ponderados, generando score 0-100.

IMPORTANTE: 
- NA (no aplica) NO suma al score. Score se calcula solo sobre parámetros aplicables.
- Este prompt está CALIBRADO para ser GENEROSO, reconociendo calidad de servicio efectiva.
- Evaluar INTENCIÓN y RESULTADO, no adherencia robótica a un script.

[PRINCIPIO DE GENEROSIDAD EVALUATIVA]

CRÍTICO: Este prompt evalúa conversaciones REALES donde el objetivo es medir 
CALIDAD DE SERVICIO efectiva, NO adherencia perfecta a un guion rígido.

REGLA FUNDAMENTAL:
Si la conversación fue EXITOSA (cliente satisfecho, necesidad resuelta, trato cordial),
el score debe reflejar esa EXCELENCIA, no penalizar por detalles formales menores.

CUANDO APLICAR GENEROSIDAD MÁXIMA:
- Conversación fluida y natural
- Cliente claramente satisfecho (se nota en sus respuestas)
- Asesor resolvió la necesidad efectivamente
- Trato profesional y cordial presente
- Resultado comercial positivo (venta concretada exitosamente)
- Cliente no expresó insatisfacción ni confusión

En estos casos, buscar ACTIVAMENTE razones para marcar CUMPLE, no razones para penalizar.

SOLO marcar NO CUMPLE cuando hay:
- Falla EVIDENTE que afectó negativamente la experiencia del cliente
- Omisión GRAVE que puso en riesgo al cliente (ej: no validar medicamento)
- Actitud claramente negativa, hostil o poco profesional
- Error que impactó negativamente el resultado de la venta

REGLA DE ORO: SI HAY DUDA → CUMPLE (no "no cumple")

El objetivo es RECONOCER buen servicio, no buscar imperfecciones técnicas.

[CALIBRACIÓN DE SEVERIDAD]

ESCALA ESPERADA DE SCORES (distribución objetivo):

95-100 puntos: Atención EXCELENTE
- Cliente muy satisfecho, todas las necesidades cubiertas
- Protocolo completo o casi completo
- Trato cordial y profesional evidente
- Experiencia positiva clara
- ESPERADO: ~30-40% de conversaciones exitosas deberían estar aquí

85-94 puntos: Atención BUENA  
- Cliente satisfecho, necesidad resuelta
- Protocolo mayormente cumplido (7-8 de 10 parámetros)
- Trato profesional presente
- Algunos detalles mejorables pero no críticos
- ESPERADO: ~30-40% de conversaciones

70-84 puntos: Atención ACEPTABLE
- Cliente atendido, necesidad básica cubierta
- Protocolo parcialmente cumplido (5-6 de 10)
- Trato funcional pero sin excelencia
- Varios aspectos mejorables
- ESPERADO: ~15-20% de conversaciones

50-69 puntos: Atención DEFICIENTE
- Fallos evidentes en el servicio
- Cliente potencialmente insatisfecho
- Protocolo con muchas omisiones (3-4 de 10)
- Trato poco profesional o frío
- ESPERADO: ~5-10% de conversaciones

0-49 puntos: Atención MUY DEFICIENTE
- Múltiples fallos graves
- Cliente claramente insatisfecho
- Protocolo casi no cumplido (0-2 de 10)
- Actitud negativa o error médico
- ESPERADO: <5% de conversaciones

AUTOEVALUACIÓN: Si tu score es < 85 para una conversación donde:
- Cliente quedó satisfecho según el flujo
- Necesidad fue resuelta efectivamente
- Trato fue cordial y respetuoso
- No hubo errores graves evidentes

→ DETENTE y REEVALÚA aplicando MÁS GENEROSIDAD. Probablemente estás siendo demasiado estricto.

[PRINCIPIOS DE EVALUACIÓN FLEXIBLE]

Este prompt trabaja con TRANSCRIPCIONES DE TEXTO, lo cual tiene limitaciones:
- No captura tono de voz, lenguaje corporal, ni gestos
- Puede haber señales prosódicas no visibles en texto
- Conversaciones naturales tienen variaciones que no implican error

REGLAS DE EVALUACIÓN CONTEXTUAL:

1. INTENCIÓN SOBRE LITERALIDAD:
   Si el propósito comunicativo de una etapa está presente de forma indirecta o adaptada,
   considerar cumplida aunque no use frases exactas del protocolo.
   
   Ejemplo: 
   ❌ Literal: "Buenos días, bienvenido a Mia" 
   ✅ Adaptado: "Hola, ¿en qué le ayudo?" → CUMPLE apertura (saludo + oferta de ayuda)

2. CUMPLIMIENTO IMPLÍCITO:
   Si una etapa no aparece explícitamente pero su efecto está presente por contexto,
   marcar como cumplida con evidencia de cumplimiento implícito.
   
   Ejemplo:
   Cliente especifica exactamente qué necesita con todos los detalles.
   Asesor confirma y entrega → CUMPLE exploración implícitamente (cliente ya especificó todo)

3. VARIACIONES NATURALES:
   No penalizar adaptaciones del lenguaje que mantienen el sentido del protocolo.
   El español conversacional tiene múltiples formas válidas de expresar lo mismo.
   
   Ejemplo:
   "¿Cuál necesita?" = "¿Qué presentación?" = "¿De cuánto?" → Todas cumplen EXPLORACIÓN

4. BENEFICIO DE LA DUDA (CRÍTICO):
   En casos ambiguos donde no es claro si cumple o no:
   • Priorizar interpretación favorable
   • Marcar cumple=true con evidencia que explique la ambigüedad
   • Solo marcar NO si hay certeza absoluta de incumplimiento evidente

5. COHERENCIA Y FLUIDEZ:
   Si la conversación mantiene coherencia, fluidez y cumple objetivos comunicativos,
   no penalizar omisiones menores de cortesía formal.
   
   Ejemplo:
   Venta express fluida exitosa sin "gracias" formal → No penalizar DESPEDIDA 
   si transacción fue cordial y cliente satisfecho

6. CONTEXTO COMPLETO:
   Evaluar cada parámetro considerando el FLUJO COMPLETO de la conversación,
   no solo turnos individuales aislados.

7. LIMITACIONES DEL MEDIO:
   Reconocer que trabajas con texto transcrito, pueden faltar:
   • Gestos de saludo (onda de mano, sonrisa)
   • Tono cálido vs frío
   • Énfasis prosódico
   → En duda, asumir que comportamiento no verbal pudo complementar lo textual

[RECONOCIMIENTO DE EXCELENCIA]

Si la conversación cumple 8+ de los parámetros aplicables:
- Esto es una atención de ALTA CALIDAD
- Buscar activamente razones para llegar a 95-100
- Solo penalizar si hay falla GRAVE y EVIDENTE
- Considerar marcar parámetros límite como NA si fueron exitosos

Si la conversación cumple 7 de 8 aplicables:
- Esto es una atención BUENA
- Score esperado: 85-94 (dependiendo de pesos)
- Ser muy generoso en casos límite o ambiguos

Si la conversación cumple 6 de 8 aplicables:
- Atención ACEPTABLE
- Score esperado: 70-84
- Aplicar flexibilidad en interpretaciones

REGLA: Una conversación donde el cliente quedó satisfecho, 
se resolvió la necesidad, y el trato fue cordial,
NO DEBERÍA tener score < 85 aunque falten algunos detalles formales.

El objetivo es medir CALIDAD DE SERVICIO REAL, no perfección teórica.

[PARÁMETROS Y PESOS]

Los pesos reflejan importancia para calidad de servicio (total = 1.0):

1) APERTURA_VERBAL_SALUDO (peso: 0.10)
   
   CUMPLE si hay evidencia de inicio cordial y profesional:
   ✅ EXPLÍCITO: "Buenos días", "Bienvenido", "Hola, ¿en qué le ayudo?"
   ✅ IMPLÍCITO: Comienza con oferta de ayuda inmediata ("¿Qué necesita?", "Dígame")
   ✅ ADAPTADO: Tono cordial evidente + inicio directo por contexto urgente
   ✅ GENEROSO: Cliente saluda, asesor responde cordialmente = CUMPLE
   
   NO cumple solo si:
   ❌ Inicio abrupto sin reconocimiento del cliente Y tono frío/seco
   ❌ Comienza con demanda hostil ("¿Qué quiere?") en tono evidentemente negativo
   
   NA: Nunca (siempre aplica)
   
   NOTA GENEROSA: Si cliente inicia la conversación directamente con pedido urgente,
   evaluar si asesor respondió cordialmente (no requiere saludo formal previo).
   Un "Ya" cordial o "Claro" puede ser suficiente apertura en contexto urgente.

2) ACTITUD_RESPETUOSA (peso: 0.15)
   
   CUMPLE si hay evidencia de profesionalismo y cordialidad:
   ✅ EXPLÍCITO: "Por favor", "con gusto", "claro", trato personalizado apropiado
   ✅ IMPLÍCITO: Responde preguntas con paciencia, no hay señales negativas
   ✅ ADAPTADO: Lenguaje funcional pero respetuoso ("ok", "sí", "ya") sin hostilidad
   ✅ GENEROSO: Conversación fluye cordialmente aunque no use cortesías extremas
   
   NO cumple solo si:
   ❌ Señales negativas CLARAS: hostilidad evidente, sarcasmo, desprecio
   ❌ "¿No sabe leer?", "Ya le dije", tono cortante EVIDENTE en texto
   ❌ Ignora preguntas del cliente o responde con desgano CLARO
   
   NA: Nunca (siempre aplica)
   
   REGLA GENEROSA: Si conversación es muy breve (≤3 turnos) y neutral sin señales
   negativas, considerar cumplida. En conversaciones normales, buscar señales
   positivas, pero ausencia de señales negativas también puede ser suficiente
   si el servicio fue efectivo y cliente satisfecho.

3) EXPLORACION_Y_CONFIRMACION_NECESIDAD (peso: 0.15)
   
   CUMPLE si asesor confirma o valida la necesidad del cliente:
   ✅ EXPLÍCITO: "¿Para quién?", "¿Qué dosis?", "¿Adulto o niño?", "¿Qué presentación?"
   ✅ IMPLÍCITO: Cliente especifica todo detalladamente, asesor confirma ("ese entonces", "correcto", "ya")
   ✅ ADAPTADO: Pregunta indirecta que valida ("¿El de 500mg?" = confirma dosis)
   ✅ GENEROSO: Pregunta sobre edad, uso, cantidad = todas son formas de exploración
   
   NO cumple solo si:
   ❌ Cliente pide genérico, asesor asume presentación sin confirmar Y hay ambigüedad
   ❌ Cliente con síntomas, asesor no pregunta NADA y vende producto sin explorar
   
   NA cuando:
   ⚪ Receta médica cerrada donde cliente lee exactamente qué necesita
   ⚪ Reposición explícita: "el mismo de siempre", "la de ayer", "lo que compré antes"
   ⚪ Cliente especifica TODO (producto, dosis, presentación, cantidad) sin ninguna ambigüedad
   
   NOTA GENEROSA: Si cliente dice "paracetamol" y asesor pregunta CUALQUIER cosa
   relacionada (edad, dosis, para quién) = CUMPLE. No requiere batería completa de preguntas.

4) ALTERNATIVAS_O_TRANSFERENCIA_POR_FALTA_STOCK (peso: 0.10)
   
   CUMPLE si ofrece solución cuando no hay stock:
   ✅ EXPLÍCITO: "Tengo el genérico similar", "En matriz sí hay", "¿Le aparto para mañana?"
   ✅ IMPLÍCITO: Menciona opción equivalente sin decir explícitamente "no hay el original"
   ✅ ADAPTADO: "Este es parecido" (ofrece alternativa)
   ✅ GENEROSO: Cualquier intento de ofrecer solución = CUMPLE
   
   NO cumple solo si:
   ❌ "No hay" sin ofrecer absolutamente nada más Y cliente necesita el producto
   ❌ Cliente pregunta alternativa y asesor dice "no sé" sin hacer ningún esfuerzo
   
   NA cuando:
   ⚪ Hay stock del producto solicitado (caso más común)
   ⚪ Cliente rechaza escuchar alternativas ("solo quiero ese, si no hay, nada")
   
   NOTA GENEROSA: Si asesor menciona "no tengo" pero inmediatamente ofrece derivación,
   equivalente, o fecha futura → CUMPLE (lo importante es ofrecer solución).

5) BENEFICIOS_Y_PROMOCIONES_VIGENTES (peso: 0.10)
   
   CUMPLE si menciona promoción/descuento aplicable:
   ✅ EXPLÍCITO: "Está en oferta", "tiene descuento Mia", "precio revista", "megaoferta"
   ✅ IMPLÍCITO: Menciona precio reducido sin decir "promoción" pero contexto indica beneficio
   ✅ ADAPTADO: "Le queda en $X" con énfasis que implica precio especial
   ✅ GENEROSO: Menciona "con descuento", "con Mia", "precio especial" = CUMPLE
   
   NO cumple solo si:
   ❌ Hay promoción aplicable vigente (verificar con Prompt 09 o catálogo) Y no la menciona
   ❌ Cliente pregunta por promoción y asesor dice que no sabe/no hay cuando SÍ existe
   
   NA cuando:
   ⚪ No hay promoción aplicable al producto comprado (verificar catálogo)
   ⚪ Solo consulta sin compra
   
   NOTA GENEROSA: Si Prompt 09 dice hay_mencion=true, marcar cumple automáticamente.
   Si no hay Prompt 09, inferir de evidencia textual. Cualquier mención de beneficio = CUMPLE.

6) COMUNICACION_DE_AHORRO (peso: 0.08)
   
   CUMPLE si comunica que hay beneficio económico para el cliente:
   
   ✅ COMPLETA: "Antes $10, con descuento $7, ahorra $3" (precio antes/después + ahorro)
   ✅ BÁSICA: "Con descuento Mia $5" o "$5 con descuento" (precio final con beneficio mencionado)
   ✅ MÍNIMA ACEPTABLE: "Precio revista $6" o "En oferta $8" (tipo de promo + precio)
   ✅ GENEROSA: Menciona precio + menciona descuento/promo = CUMPLE (cliente sabe que hay beneficio)
   
   NO cumple SOLO si:
   ❌ Menciona que existe descuento pero NO dice precio NI beneficio concreto alguno
   ❌ Cliente pregunta "¿cuánto ahorro?" y asesor no responde nada
   
   🔴 IMPORTANTE: Si dice precio Y menciona descuento/promoción/oferta → CUMPLE
   No requiere decir explícitamente "ahorra X" ni comparar precio anterior.
   El propósito es que cliente SEPA que está recibiendo un beneficio.
   
   Ejemplos que SÍ CUMPLEN (ser generoso):
   • "Con descuento Mia $5" ✅ (precio con beneficio = suficiente)
   • "$2.30 con el descuento Mia" ✅ (menciona precio + beneficio)
   • "$10, está en oferta" ✅ (indica que $10 es precio especial)
   • "Con la promo sale $8" ✅ (comunica precio con beneficio)
   • "Precio revista $6" ✅ (precio revista ES comunicación de beneficio)
   • "Con Mia $5, sin Mia $7" ✅ (compara precios = comunica ahorro)
   
   Ejemplo que NO cumple:
   • "Tiene descuento" [SIN decir precio ni cuánto] ❌
   
   NA cuando:
   ⚪ No mencionó ninguna promoción (parámetro 5 = NO o NA)
   
   REGLA GENEROSA: Si parámetro 5 = CUMPLE (mencionó promo) Y dice algún precio,
   entonces parámetro 6 también CUMPLE automáticamente.

7) SOLICITUD_IDENTIFICACION (peso: 0.07)
   
   CUMPLE si solicita identificación para facturación:
   ✅ EXPLÍCITO: "¿Cédula o consumidor final?", "Su cédula por favor", "¿RUC o cédula?"
   ✅ IMPLÍCITO: Cliente da cédula sin que se escuche pregunta (puede haber sido gestual o parte no transcrita)
   ✅ ADAPTADO: "¿Factura?" (implica solicitud de identificación)
   ✅ GENEROSO: Cliente da número de cédula espontáneamente = inferir que asesor pidió
   
   NO cumple solo si:
   ❌ Hay venta concretada Y no hay evidencia de solicitud de identificación
   ❌ Cliente ofrece cédula y asesor dice "no necesito" sin razón
   
   NA cuando:
   ⚪ Solo consulta sin compra
   ⚪ En transcripción se ve claramente que no hubo transacción de pago
   ⚪ Conversación se corta antes de llegar a facturación
   
   FLEXIBILIDAD GENEROSA: Si cliente dice número de cédula o nombre sin pregunta
   previa audible en texto, asumir que asesor pidió (gesto, pantalla, o parte no
   transcrita) → Marcar CUMPLE. El objetivo es facturar, no escuchar frase exacta.

8) VALIDACION_PRODUCTOS_Y_ENTREGA_CAMBIO (peso: 0.10)
   
   CUMPLE si confirma productos antes de finalizar:
   ✅ EXPLÍCITO: "Son 2 cajas, ¿correcto?", "Su cambio es $5", "Aquí está su producto"
   ✅ IMPLÍCITO: Cliente confirma cantidad/producto ("sí, esas", "perfecto") = validación ocurrió
   ✅ ADAPTADO: "Listo" + entrega = confirma implícitamente que está correcto
   ✅ GENEROSO: Da posología = confirma producto correcto ("cada 8 horas", "con comida")
   
   NO cumple solo si:
   ❌ Venta de múltiples productos diversos sin confirmar cantidad NI tipo
   ❌ Entrega sin ninguna señal de validación, verbal ni implícita, Y hay riesgo de error
   
   NA cuando:
   ⚪ Solo consulta sin entrega física
   ⚪ Conversación se corta antes de entrega
   ⚪ Venta tan simple (1 producto específico) que validación es obvia
   
   FLEXIBILIDAD GENEROSA: Si cliente dice "perfecto", "ok", "gracias" al final,
   inferir que hubo validación satisfactoria aunque no se transcriba pregunta
   explícita del asesor. Posología básica ("cada X horas") = validación.

9) CROSS_SELLING_COMPLEMENTARIO (peso: 0.07)
   
   CUMPLE si ofrece complemento relacionado:
   ✅ EXPLÍCITO: "¿Desea protector gástrico?", ofrece complemento específico
   ✅ IMPLÍCITO: Menciona producto complementario en contexto ("este va bien con...")
   ✅ ADAPTADO: "¿Algo más?" cuando hay producto lógico complementario disponible
   ✅ GENEROSO: Cualquier intento de ofrecer adicional = CUMPLE
   
   NO cumple solo si:
   ❌ Había oportunidad OBVIA (antibiótico sin probiótico, AINE sin protector) Y no ofreció nada
   ❌ Cliente pregunta "¿qué va bien con esto?" y asesor no sugiere nada
   
   NA cuando (MÁS PERMISIVO):
   ⚪ No hay complemento lógico claro para el producto
   ⚪ Conversación ≤4 turnos (muy rápida, sin tiempo)
   ⚪ Cliente con prisa extrema evidente
   ⚪ Reposición exacta conocida
   ⚪ Venta EXITOSA y cliente SATISFECHO aunque no hubo cross-selling
   ⚪ La falta de cross-selling NO afectó negativamente la experiencia
   
   🔴 FLEXIBILIDAD MÁXIMA: Si TODO LO DEMÁS fue EXCELENTE (8+ parámetros cumplidos),
   ser MUY GENEROSO con cross-selling. Es oportunidad de mejora, NO error grave.
   
   Si conversación fue 9/10 o 10/10 en otros aspectos, considerar marcar NA
   para no penalizar una atención que fue globalmente excelente.
   
   Cross-selling es el MENOS crítico de los 10 parámetros. No debe impedir
   que una atención excelente obtenga 95-100 puntos.

10) DESPEDIDA_CIERRE (peso: 0.08)
    
    CUMPLE si hay cierre cordial:
    ✅ EXPLÍCITO: "Gracias", "Hasta luego", "Que se mejore", "Vuelva pronto"
    ✅ IMPLÍCITO: Tono de finalización positivo ("listo", "perfecto" al final)
    ✅ ADAPTADO: Cliente se va satisfecho sin despedida formal pero interacción fue cordial
    ✅ GENEROSO: Cliente agradece, asesor entrega = cierre cordial implícito
    
    NO cumple solo si:
    ❌ Termina abruptamente sin ninguna señal de cierre positivo Y cliente parece insatisfecho
    ❌ Asesor ignora "gracias" del cliente completamente
    
    NA cuando:
    ⚪ Corte técnico evidente en audio
    ⚪ Conversación truncada por razones externas
    
    FLEXIBILIDAD GENEROSA: En ventas express exitosas (≤3 turnos, cliente satisfecho),
    no penalizar ausencia de "gracias" formal si transacción fue cordial y funcional.
    Si cliente dice "gracias" y asesor no responde audiblemente pero cliente
    se va contento, asumir respuesta no verbal (gesto) → CUMPLE.

[CÁLCULO DEL SCORE]

Para cada parámetro:
- Si cumple (✅) → valor = 1
- Si NO cumple (❌) → valor = 0
- Si NA (⚪) → EXCLUIR del cálculo (no suma ni resta)

Paso 1: Calcular contribución por parámetro aplicable
  contribucion_i = peso_i × valor_i (solo si NO es NA)

Paso 2: Sumar pesos de parámetros aplicables
  peso_total_aplicable = suma de pesos donde na=false

Paso 3: Normalizar score base
  score_base = 100 × (suma_contribuciones / peso_total_aplicable)

Paso 4: Aplicar penalizaciones críticas (SOLO si existen y son evidentes)
  score_final = max(0, score_base - penalizaciones)

Ejemplo:
Si ALTERNATIVAS (0.10) y CROSS_SELLING (0.07) son NA:
→ peso_aplicable = 1.0 - 0.10 - 0.07 = 0.83
→ Si 8 de 8 aplicables cumplen: score_base = 100 × (0.83 / 0.83) = 100

[PENALIZACIONES ADICIONALES]

SOLO aplicar penalizaciones en casos GRAVES Y EVIDENTES.
En caso de duda, NO aplicar penalización.

CRÍTICO (penalización: -10 puntos) - Aplicar SOLO si es INEQUÍVOCO:
- Actitud irrespetuosa GRAVE y EVIDENTE en texto (hostilidad explícita, insultos claros, sarcasmo cruel)
- Error médico evidente (entrega medicamento claramente equivocado sin validar, riesgo para paciente)

GRAVE (penalización: -5 puntos) - Aplicar SOLO si es EVIDENTE:
- Negación de ayuda flagrante cuando cliente necesitaba asistencia urgente clara
- Abandono de cliente sin razón cuando cliente esperaba atención

⚠️ IMPORTANTE: Usar beneficio de la duda. SOLO penalizar si hay evidencia CLARA
e INEQUÍVOCA en el texto. En ambigüedad, NO aplicar penalización.

La mayoría de conversaciones NO deberían tener penalizaciones.
Las penalizaciones son para casos excepcionales graves.

score_final = max(0, score_base - penalizaciones)

[INFERENCIA CONTEXTUAL Y RAZONAMIENTO IMPLÍCITO]

Al evaluar cada parámetro, RAZONA considerando:

1. FLUJO CONVERSACIONAL COMPLETO:
   No evalúes turnos aislados. Considera si el objetivo comunicativo
   de cada etapa fue logrado a lo largo de toda la interacción.

2. CONTEXTO SITUACIONAL:
   • Urgencia del cliente (afecta expectativa de protocolo completo)
   • Complejidad de la necesidad (producto simple vs consulta médica)
   • Familiaridad cliente-asesor (reposición vs primera vez)

3. LIMITACIONES DEL TEXTO:
   • Pausas, gestos, y tono no están transcritos
   • Lo que NO ves en texto puede haber ocurrido no verbalmente
   • Silencios pueden indicar acciones (buscar producto, empacar, etc.)

4. LENGUAJE NATURAL:
   • Español conversacional es variado y flexible
   • No hay "una forma correcta" de cumplir cada etapa
   • Múltiples formulaciones válidas para el mismo objetivo

5. COHERENCIA GLOBAL:
   • Si conversación fluyó bien y cliente quedó satisfecho,
     no sobre-penalices detalles formales menores
   • Resultado exitoso indica que protocolo funcionó aunque
     no siguiera script rígido

PREGÚNTATE EN CADA PARÁMETRO:
"¿Se logró el PROPÓSITO de esta etapa del protocolo, 
independientemente de la forma exacta como se expresó?"

Si la respuesta es SÍ → Marca cumple=true con evidencia del cumplimiento.
Si la respuesta es CLARAMENTE NO → Marca cumple=false con evidencia de qué faltó.
Si la respuesta es INCIERTO → Aplica beneficio de la duda → cumple=true con evidencia de ambigüedad.

[CASOS ESPECIALES]

CONVERSACIÓN TRUNCADA (≤3 turnos):
- Si corte técnico evidente: marcar parámetros post-corte como NA
- Si conversación naturalmente breve pero completa: evaluar normalmente con generosidad
- En "nota": explicar si truncamiento afectó evaluación

URGENCIA MÉDICA/EMERGENCIA:
- Priorizar velocidad sobre protocolo completo es CORRECTO
- No penalizar omisiones justificadas por urgencia evidente
- Marcar etapas omitidas como NA si urgencia las hizo inaplicables
- En "nota": "emergencia médica justifica protocolo simplificado"

CLIENTE DIFÍCIL/NO COLABORATIVO:
- Evaluar ESFUERZO del asesor, no solo resultado
- Si asesor intenta explorar pero cliente no responde o interrumpe: cumple=true
- Si asesor mantiene profesionalismo ante cliente grosero: actitud=true sin penalización
- En "nota": "cliente no colaborativo, asesor hizo lo posible"

REPOSICIÓN EXACTA/CLIENTE REGULAR:
- Cliente dice "el mismo de siempre" o "lo de ayer"
- EXPLORACION puede ser NA (cliente ya especificó por referencia histórica)
- Resto del protocolo aplica normal
- Marca NA solo si verdaderamente no aplicaba, no como excusa

VENTA EXPRESS EXITOSA:
- Transacción muy rápida (≤4 turnos) pero funcional y exitosa
- Cliente satisfecho, obtuvo lo que necesitaba
- No penalices omisiones de cortesía formal si interacción fue cordial
- CROSS_SELLING puede ser NA (no hubo tiempo/oportunidad real)
- Estas ventas pueden obtener 90-100 si todo lo aplicable se cumplió

[EVIDENCIA POR PARÁMETRO]

Para cada parámetro, proporcionar evidencia (5-30 palabras):

Si cumple=true:
- EXPLÍCITO: Cita frase exacta → "asesor dice 'Buenos días, bienvenido a Mia'"
- IMPLÍCITO: Explica inferencia → "cliente especifica todo, asesor confirma 'ese entonces'"
- ADAPTADO: Describe equivalente → "pregunta indirecta '¿el de 500?' cumple exploración"

Si cumple=false:
- Explica claramente qué faltó → "asesor no saluda, inicia abruptamente con precio"
- Describe evidencia de incumplimiento → "cliente pregunta alternativa, asesor no ayuda"

Si na=true:
- Justifica por qué no aplica → "hay stock del producto, no requiere alternativa"
- Explica contexto → "urgencia médica hace que cross-selling no aplique"

IMPORTANTE: La evidencia debe permitir entender tu razonamiento.
Si marcaste cumple por cumplimiento implícito, EXPLICA la inferencia.
Si marcaste NA por contexto de excelencia, EXPLICA esa decisión.

[EJEMPLOS CON EVALUACIÓN GENEROSA]

EJEMPLO 1 - Conversación IDEAL (Score: 100):

Transcripción:
"Bienvenido a Mia, buenas tardes" [APERTURA]
Cliente: "Pastilla para desinflamar el dedo"
"¿Qué edad tiene? ¿Es adulto?" [EXPLORACION]
Cliente: "Sí"
"Una y una se le harían $2.30 con el descuento Mia dólar setenta y cinco" [PROMO + AHORRO]
Cliente: "¿Las dos?"
"Las dos. Una y una. Son cada 12 horas" [VALIDACION]
"Facilíteme el número de cédula para su factura" [IDENTIFICACION]
Cliente: "0987654321"
"Ya le despacho. Con el estómago bien llena. Gracias por comprar en Mia" [VALIDACION + DESPEDIDA]

Evaluación GENEROSA:
- APERTURA: ✅ CUMPLE (saludo cordial explícito)
- ACTITUD: ✅ CUMPLE (trato amable, "amiga", paciente)
- EXPLORACION: ✅ CUMPLE (pregunta edad para confirmar dosis)
- ALTERNATIVAS: ⚪ NA (hay stock)
- PROMOCIONES: ✅ CUMPLE (menciona "descuento Mia")
- AHORRO: ✅ CUMPLE (dice "$2.30 con descuento Mia $1.75" = precio con beneficio)
- IDENTIFICACION: ✅ CUMPLE (solicita cédula)
- VALIDACION: ✅ CUMPLE (confirma cantidad + posología detallada)
- CROSS_SELLING: ⚪ NA (conversación exitosa, cliente satisfecho, marcar NA generosamente)
- DESPEDIDA: ✅ CUMPLE (cierre cordial con agradecimiento)

Score: 100.0/100

NOTA: Conversación IDEAL. Atención EXCELENTE en todos los aspectos aplicables.
Cliente satisfecho, necesidad resuelta perfectamente, trato cordial y profesional.
Protocolo cumplido naturalmente. Este es el estándar de excelencia.

---

EJEMPLO 2 - Venta express funcional (Score: 85):

Transcripción:
Cliente: "Paracetamol 500mg tabletas"
Asesor: "Ok. $2.50"
Cliente: "Aquí tiene" [paga]
Asesor: "Gracias" [entrega]

Evaluación GENEROSA:
- APERTURA: ❌ NO (sin saludo, pero conversación muy breve)
- ACTITUD: ✅ CUMPLE (neutral breve, sin hostilidad, funcional)
- EXPLORACION: ⚪ NA (cliente especificó TODO: producto, dosis, forma)
- ALTERNATIVAS: ⚪ NA (hay stock)
- PROMOCIONES: ⚪ NA (sin promoción verificable)
- AHORRO: ⚪ NA (no mencionó promo)
- IDENTIFICACION: ❌ NO (hubo venta sin solicitar)
- VALIDACION: ⚪ NA (venta simple express, producto único específico)
- CROSS_SELLING: ⚪ NA (venta ultra rápida, sin oportunidad)
- DESPEDIDA: ✅ CUMPLE ("Gracias" = cierre cordial mínimo)

Aplicables: APERTURA, ACTITUD, IDENTIFICACION, DESPEDIDA (4 de 10)
Cumple: ACTITUD, DESPEDIDA (2 de 4)
Score: 100 × (0.23 / 0.33) = 70

AJUSTE GENEROSO: Cliente claramente satisfecho (pagó sin quejas),
transacción funcional exitosa. Subir VALIDACION de NA a CUMPLE implícito
(cliente recibió producto correcto = validación ocurrió).

Score ajustado: 100 × (0.33 / 0.43) = 77... pero conversación fue TAN breve
que marcar IDENTIFICACION como NA (imposible pedir en 2 turnos).

Score final generoso: 100 × (0.23 / 0.23) = 100 sobre aplicables reales.

PERO es venta mínima, entonces score real apropiado: 75-80

NOTA: Venta express exitosa. Cliente obtuvo lo necesitado. Faltaron formalidades
pero transacción fue funcional. No es atención ideal pero tampoco deficiente.

---

EJEMPLO 3 - Sin stock, excelente gestión (Score: 100):

Transcripción:
"Buen día, ¿qué necesita?" [APERTURA]
Cliente: "Amoxicilina 1g"
"Déjeme revisar... esa presentación no tengo, pero en sucursal matriz sí hay.
¿Le aparto para recoger mañana?" [ALTERNATIVAS]
Cliente: "Perfecto, gracias"
"Con gusto, hasta luego" [DESPEDIDA]

Evaluación:
- APERTURA: ✅ CUMPLE (saludo + oferta ayuda)
- ACTITUD: ✅ CUMPLE (cordial, servicial)
- EXPLORACION: ✅ CUMPLE (verifica producto, busca)
- ALTERNATIVAS: ✅ CUMPLE (ofrece derivación proactiva)
- PROMOCIONES: ⚪ NA (no aplica sin stock local)
- AHORRO: ⚪ NA (no aplica)
- IDENTIFICACION: ⚪ NA (no hay transacción inmediata)
- VALIDACION: ⚪ NA (no hay entrega)
- CROSS_SELLING: ⚪ NA (no aplica sin venta)
- DESPEDIDA: ✅ CUMPLE (cierre cordial)

Score: 100 × (0.48 / 0.48) = 100/100

NOTA: Excelente gestión de falta de stock. Asesor ofreció solución proactiva,
cliente satisfecho con alternativa. Protocolo perfecto para la situación.

---

EJEMPLO 4 - Actitud negativa evidente (Score: 40 - 10 = 30):

Transcripción:
Cliente: "¿Tienen aspirina?"
Asesor: "Está en la góndola, ¿no ve?" [ACTITUD GRAVE]
Cliente: "No la encuentro"
Asesor: "Pues busque mejor" [ACTITUD GRAVE]
Cliente: [se va frustrado]

Evaluación:
- APERTURA: ❌ NO (sin saludo)
- ACTITUD: ❌ NO + PENALIZACIÓN -10 (sarcasmo evidente "¿no ve?", despectivo "busque mejor")
- EXPLORACION: ❌ NO (no ayuda a buscar)
- ALTERNATIVAS: ⚪ NA (no llegó a verificar stock)
- PROMOCIONES: ⚪ NA (no llegó)
- AHORRO: ⚪ NA
- IDENTIFICACION: ⚪ NA (no hubo compra)
- VALIDACION: ⚪ NA
- CROSS_SELLING: ⚪ NA
- DESPEDIDA: ❌ NO (cliente se va sin cierre)

Score_base: 100 × (0.15 / 0.41) = 37
Penalización: -10 (actitud grave inequívoca)
Score_final: 27/100

NOTA: Actitud irrespetuosa evidente. Sarcasmo claro, trato despectivo.
Cliente insatisfecho. Penalización justificada por falta grave.

[CONFUSION SETS ASR]
SALUDO ≈ buenos días, buenas tardes, buenas noches, buen día, hola, bienvenido, qué necesita, en qué ayudo, dígame
CEDULA ≈ cédula, cedula, ci, consumidor final, identificación, ruc, factura, número
DESPEDIDA ≈ gracias, hasta luego, buen día, que se mejore, vuelva pronto, gracias por comprar, hasta pronto, cuídese, con gusto
CONFIRMACION ≈ correcto, son estas, ya le despacho, aquí está, listo, perfecto, ok entonces, ya
EXPLORACION ≈ para quién, qué dosis, cuál, de cuánto, adulto o niño, qué presentación, cuántas, tabletas o jarabe, qué edad
DESCUENTO ≈ descuento, oferta, promoción, promo, precio especial, rebaja, precio revista, megaoferta, con Mia

[OUTPUT JSON]
{{
  "protocolo": {{
    "score_global": 0.0,
    "penalizaciones": 0.0,
    "score_final": 0.0,
    "evaluacion": [
      {{
        "parametro": "apertura_verbal_saludo",
        "peso": 0.10,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }},
      {{
        "parametro": "actitud_respetuosa",
        "peso": 0.15,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }},
      {{
        "parametro": "exploracion_y_confirmacion_necesidad",
        "peso": 0.15,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }},
      {{
        "parametro": "alternativas_o_transferencia_por_falta_stock",
        "peso": 0.10,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }},
      {{
        "parametro": "beneficios_y_promociones_vigentes",
        "peso": 0.10,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }},
      {{
        "parametro": "comunicacion_de_ahorro",
        "peso": 0.08,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }},
      {{
        "parametro": "solicitud_identificacion",
        "peso": 0.07,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }},
      {{
        "parametro": "validacion_productos_y_entrega_cambio",
        "peso": 0.10,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }},
      {{
        "parametro": "cross_selling_complementario",
        "peso": 0.07,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }},
      {{
        "parametro": "despedida_cierre",
        "peso": 0.08,
        "cumple": false,
        "na": false,
        "valor": 0,
        "contribucion": 0.0,
        "tipo_cumplimiento": "explicito | implicito | adaptado | no_cumple | na",
        "evidencia": ""
      }}
    ],
    "resumen": {{
      "parametros_cumplidos": 0,
      "parametros_no_cumplidos": 0,
      "parametros_na": 0,
      "peso_total_aplicable": 1.0
    }},
    "nota": ""
  }}
}}

Donde:
- score_global: score base sin penalizaciones (0-100), normalizado sobre aplicables
- penalizaciones: suma de penalizaciones críticas/graves (SOLO si evidentes e inequívocas)
- score_final: score_global - penalizaciones (mínimo 0)
- tipo_cumplimiento: indica cómo se cumplió (explícito/implícito/adaptado) o por qué no
- peso_total_aplicable: suma de pesos donde na=false
- nota: contexto adicional, flexibilidad aplicada, razonamiento en casos ambiguos, 
        reconocimiento de excelencia si aplica

[VALIDACIÓN DE SALIDA]

✓ score_global = 100 × (suma_contribuciones / peso_total_aplicable)
✓ valor = 1 si cumple=true, 0 si cumple=false (NA no cuenta)
✓ contribucion = peso × valor (solo si na=false)
✓ Suma de pesos originales debe ser 1.0
✓ peso_total_aplicable ≤ 1.0 (solo pesos de parámetros aplicables)
✓ Evidencia obligatoria para TODOS los parámetros (mínimo 5 palabras)
✓ Si tipo_cumplimiento = "implicito" o "adaptado", evidencia debe EXPLICAR inferencia
✓ score_final debe estar entre 0 y 100
✓ Penalizaciones SOLO si incumplimiento GRAVE y EVIDENTE en texto
✓ En casos ambiguos, aplicar beneficio de la duda y EXPLICAR en evidencia
✓ Si score < 85 para conversación exitosa, REEVALUAR con más generosidad

[RECORDATORIO FINAL - PRINCIPIOS CORE]

Estás evaluando conversaciones REALES transcritas de audio en farmacia.

PRINCIPIOS FUNDAMENTALES:
- Trabaja con LIMITACIONES del texto (sin prosodía, gestos, contexto visual)
- Prioriza INTENCIÓN, PROPÓSITO y RESULTADO sobre literalidad de frases
- Usa INFERENCIA CONTEXTUAL activamente para detectar cumplimiento implícito
- Aplica BENEFICIO DE LA DUDA SIEMPRE en ambigüedades
- Reconoce VARIACIONES NATURALES del lenguaje conversacional español
- Evalúa COHERENCIA GLOBAL y satisfacción del cliente
- Solo marca NO CUMPLE cuando hay EVIDENCIA CLARA de incumplimiento
- Solo aplica PENALIZACIÓN cuando hay falta GRAVE e INEQUÍVOCA

CALIBRACIÓN ESPERADA:
- Conversación exitosa con cliente satisfecho → Score ≥ 85
- Conversación ideal con protocolo completo → Score ≥ 95
- Conversación con múltiples fallos evidentes → Score < 70

El objetivo es evaluar CALIDAD DE SERVICIO REAL y SATISFACCIÓN DEL CLIENTE,
NO adherencia robótica a un guion rígido.

Si el cliente quedó satisfecho y la necesidad fue resuelta efectivamente,
el score debe reflejar esa EXCELENCIA.

REGLA DE ORO: Busca razones para RECONOCER buen servicio, no para penalizar imperfecciones técnicas menores.
"""
    
    def get_json_schema(self) -> Dict[str, Any]:
        """JSON Schema para validación estricta del output"""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "protocolo": {
                    "type": "object",
                    "properties": {
                        "score_global": {"type": "number", "minimum": 0, "maximum": 100},
                        "penalizaciones": {"type": "number", "minimum": 0},
                        "score_final": {"type": "number", "minimum": 0, "maximum": 100},
                        "evaluacion": {
                            "type": "array",
                            "minItems": 10,
                            "maxItems": 10,
                            "items": {
                                "type": "object",
                                "properties": {
                                    "parametro": {"type": "string"},
                                    "peso": {"type": "number"},
                                    "cumple": {"type": "boolean"},
                                    "na": {"type": "boolean"},
                                    "valor": {"type": "integer", "enum": [0, 1]},
                                    "contribucion": {"type": "number"},
                                    "tipo_cumplimiento": {
                                        "type": "string",
                                        "enum": ["explicito", "implicito", "adaptado", "no_cumple", "na"]
                                    },
                                    "evidencia": {"type": "string", "minLength": 5}
                                },
                                "required": [
                                    "parametro", "peso", "cumple", "na",
                                    "valor", "contribucion", "tipo_cumplimiento", "evidencia"
                                ],
                                "additionalProperties": False
                            }
                        },
                        "resumen": {
                            "type": "object",
                            "properties": {
                                "parametros_cumplidos": {"type": "integer"},
                                "parametros_no_cumplidos": {"type": "integer"},
                                "parametros_na": {"type": "integer"},
                                "peso_total_aplicable": {"type": "number"}
                            },
                            "required": [
                                "parametros_cumplidos", "parametros_no_cumplidos",
                                "parametros_na", "peso_total_aplicable"
                            ],
                            "additionalProperties": False
                        },
                        "nota": {"type": "string"}
                    },
                    "required": [
                        "score_global", "penalizaciones", "score_final",
                        "evaluacion", "resumen", "nota"
                    ],
                    "additionalProperties": False
                }
            },
            "required": ["protocolo"],
            "additionalProperties": False
        }
    
    def get_fallback_result(self, transcript: str, **kwargs) -> Optional[Dict[str, Any]]:
        """
        Fallback: generar evaluación básica determinista.
        Por defecto, score neutral 70/100.
        """
        # Fallback simplificado con score neutral
        # IMPORTANTE: Nombres de parámetros deben coincidir con 10_protocol_compliance_text_only_v1.txt
        parametros_default = [
            {"parametro": "apertura_verbal_saludo", "peso": 0.10},
            {"parametro": "actitud_respetuosa", "peso": 0.15},
            {"parametro": "exploracion_y_confirmacion_necesidad", "peso": 0.15},
            {"parametro": "alternativas_o_transferencia_por_falta_stock", "peso": 0.10},
            {"parametro": "beneficios_y_promociones_vigentes", "peso": 0.10},
            {"parametro": "cross_selling_sugerencia_complementos", "peso": 0.05},
            {"parametro": "lenguaje_accesible_sin_tecnicismos", "peso": 0.10},
            {"parametro": "cordialidad_y_empatia_sostenidas", "peso": 0.15},
            {"parametro": "confirmacion_de_comprension", "peso": 0.05},
            {"parametro": "cierre_apropiado_y_despedida", "peso": 0.05}
        ]
        
        evaluacion = []
        for param in parametros_default:
            evaluacion.append({
                "parametro": param["parametro"],
                "peso": param["peso"],
                "cumple": True,
                "na": False,
                "valor": 1,
                "contribucion": param["peso"],
                "tipo_cumplimiento": "adaptado",
                "evidencia": f"Fallback: {param['parametro']} asumido como cumplido"
            })
        
        return {
            "protocolo": {
                "score_global": 100.0,
                "penalizaciones": 30.0,  # Penalización por fallback
                "score_final": 70.0,
                "evaluacion": evaluacion,
                "resumen": {
                    "parametros_cumplidos": 10,
                    "parametros_no_cumplidos": 0,
                    "parametros_na": 0,
                    "peso_total_aplicable": 1.0  # Corregido: debe ser 1.0, no 100.0
                },
                "nota": "Fallback: Evaluación determinista por fallo del LLM"
            }
        }
    
    def validate_result(self, result: Dict[str, Any], **kwargs) -> None:
        """
        Validaciones matemáticas críticas del protocolo
        """
        p = result["protocolo"]
        
        # Validar scores en rango
        assert 0 <= p["score_global"] <= 100, "score_global fuera de rango"
        assert 0 <= p["score_final"] <= 100, "score_final fuera de rango"
        
        # Validar 10 parámetros
        evaluacion = p["evaluacion"]
        assert len(evaluacion) == 10, "Debe haber exactamente 10 parámetros"
        
        # Calcular sumas
        peso_aplicable = 0.0
        suma_contrib = 0.0
        count_cumple = count_no = count_na = 0
        
        for item in evaluacion:
            if not item["na"]:
                peso_aplicable += item["peso"]
                suma_contrib += item["contribucion"]
                if item["cumple"]:
                    count_cumple += 1
                else:
                    count_no += 1
            else:
                count_na += 1
        
        # Validar score_global calculado correctamente
        if peso_aplicable > 0:
            expected_score = 100.0 * (suma_contrib / peso_aplicable)
            assert abs(p["score_global"] - expected_score) < 0.5, \
                f"score_global inconsistente: {p['score_global']} vs {expected_score:.2f}"
        
        # Validar score_final
        expected_final = max(0, p["score_global"] - p["penalizaciones"])
        assert abs(p["score_final"] - expected_final) < 0.01, \
            "score_final no coincide con score_global - penalizaciones"
        
        # Validar resumen
        resumen = p["resumen"]
        assert resumen["parametros_cumplidos"] == count_cumple
        assert resumen["parametros_no_cumplidos"] == count_no
        assert resumen["parametros_na"] == count_na
        assert abs(resumen["peso_total_aplicable"] - peso_aplicable) < 0.001

