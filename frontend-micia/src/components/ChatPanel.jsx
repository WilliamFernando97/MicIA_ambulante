import { useEffect, useState } from 'react'
import { apiClient } from '../api/client'
import { formatNumber, formatPercent } from '../lib/formatters'

function buildSeedConversation({ sessionId, correlations, productsSummary, sessionTimeline }) {
  if (!sessionId) {
    return {
      featured: 'Puedo resumir la sesion activa, sus productos y sus correlaciones.',
      user: 'Que pidio el cliente y como termino la interaccion',
      summary: 'Cuando selecciones una sesion voy a mostrar un resumen corto con sus hallazgos principales.',
    }
  }

  const strongestCorrelation = [...(correlations || [])].sort((a, b) => (b.score || 0) - (a.score || 0))[0]
  const timeline = sessionTimeline || []
  const firstAudio = timeline[0]?.audio?.text || 'No hay extracto disponible.'
  const uniqueProducts = productsSummary?.unique_products || 0

  return {
    featured: strongestCorrelation
      ? `La correlacion mas fuerte es ${strongestCorrelation.tipo} (${formatPercent(
          (strongestCorrelation.score || 0) * 100,
        )}). Esta sesion acumula ${formatNumber(correlations?.length || 0)} hallazgos y cobertura estimada de ${formatPercent(
          productsSummary?.cobertura || 74,
        )}.`
      : `La sesion ${sessionId} ya esta cargada con contexto resumido.`,
    user: 'Que pidio el cliente y como termino la interaccion',
    summary: `La sesion ${sessionId} concentra ${formatNumber(
      timeline.length || 0,
    )} segmentos, ${formatNumber(correlations?.length || 0)} correlaciones y ${formatNumber(
      uniqueProducts,
    )} productos unicos. El extracto mas representativo es "${firstAudio}".`,
  }
}

function buildQuestionSuggestions({ comparisonSessionId, productsSummary, sessionTimeline, sessionCorrelations }) {
  const topProduct = productsSummary?.top_products?.[0]?.nombre || productsSummary?.products?.[0]?.nombre
  const audioSnippet = sessionTimeline?.[0]?.audio?.text || ''
  const hasCorrelations = Number(sessionCorrelations?.correlations?.length || 0) > 0

  const suggestions = [
    'Que pidio el cliente y como termino la interaccion',
    topProduct ? `Que sabemos de ${topProduct}` : 'Que productos pidio el cliente y cuales aparecen en video',
    hasCorrelations
      ? 'Que correlacion destaca en esta sesion'
      : 'Por que no hubo correlacion entre audio y video',
    audioSnippet ? 'Resumen breve de la conversacion y el cierre comercial' : 'Que hallazgos relevantes hay en esta sesion',
  ]

  if (comparisonSessionId) {
    suggestions[3] = 'Compara la sesion activa con la otra sesion seleccionada'
  }

  return suggestions
}

function buildCypherLogEntry({ message, response }) {
  if (!response?.debug?.cypher) {
    return null
  }

  return {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    question: message,
    intent: response.intent || 'unknown',
    source: response.debug.source || 'chat',
    cypher: response.debug.cypher,
    params: response.debug.params || {},
    createdAt: new Date().toLocaleTimeString('es-ES', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }),
  }
}

export function ChatPanel({
  sessionId,
  comparisonSessionId,
  activeSession,
  sessionTimeline,
  sessionCorrelations,
  productsSummary,
}) {
  const [draft, setDraft] = useState('')
  const [messages, setMessages] = useState([])
  const [suggestions, setSuggestions] = useState([])
  const [queryLogs, setQueryLogs] = useState([])
  const [isLoading, setIsLoading] = useState(false)
  const [chatStatus, setChatStatus] = useState('Listo para responder')

  const seededConversation = buildSeedConversation({
    sessionId,
    correlations: sessionCorrelations?.correlations || [],
    productsSummary,
    sessionTimeline: sessionTimeline?.timeline || [],
  })
  const defaultSuggestions = buildQuestionSuggestions({
    comparisonSessionId,
    productsSummary,
    sessionTimeline: sessionTimeline?.timeline || [],
    sessionCorrelations,
  })

  let latestUserIndex = -1
  for (let index = messages.length - 1; index >= 0; index -= 1) {
    if (messages[index].role === 'user') {
      latestUserIndex = index
      break
    }
  }

  const latestUserMessage = latestUserIndex >= 0 ? messages[latestUserIndex] : null
  const previousAssistantMessage =
    latestUserIndex > 0
      ? [...messages.slice(0, latestUserIndex)].reverse().find((message) => message.role === 'assistant') || null
      : null
  const latestAssistantMessage =
    latestUserIndex >= 0
      ? [...messages.slice(latestUserIndex + 1)].reverse().find((message) => message.role === 'assistant') || null
      : null

  const featuredAssistantCopy = previousAssistantMessage?.content || seededConversation.featured
  const operatorCopy = latestUserMessage?.content || seededConversation.user
  const summaryAssistantCopy = latestAssistantMessage?.content || seededConversation.summary

  useEffect(() => {
    setMessages([])
    setSuggestions(defaultSuggestions)
    setQueryLogs([])
    setChatStatus(sessionId ? 'Respuesta actualizada' : 'Listo para responder')
  }, [sessionId, comparisonSessionId, productsSummary, sessionTimeline, sessionCorrelations])

  async function sendMessage(message) {
    if (!message.trim() || !sessionId) {
      return
    }

    const outgoing = { role: 'user', content: message }
    setMessages((current) => [...current, outgoing])
    setDraft('')
    setIsLoading(true)

    try {
      const response = await apiClient.chatGraph({
        message,
        session_id: sessionId,
        comparison_session_ids: comparisonSessionId ? [sessionId, comparisonSessionId] : [],
        include_debug: true,
      })
      const queryLog = buildCypherLogEntry({ message, response })

      setMessages((current) => [
        ...current,
        {
          role: 'assistant',
          content: response.answer,
          debug: response.debug,
          data: response.data,
        },
      ])
      if (queryLog) {
        setQueryLogs((current) => [queryLog, ...current].slice(0, 6))
        console.info('[OrejaChat Cypher]', queryLog)
      }
      setSuggestions(response.suggestions?.length ? response.suggestions : defaultSuggestions)
      setChatStatus('Respuesta actualizada')
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          role: 'assistant',
          content: `No pude consultar el chat: ${error.message}`,
        },
      ])
      setSuggestions(defaultSuggestions)
      setChatStatus('Error en respuesta')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <section className="panel chat-panel-card">
      <div className="chat-header">
        <div>
          <div className="section-kicker">Asistente conversacional</div>
          <h2>Oreja Ambulante Chat</h2>
          <p className="muted">
            Sesion activa: {activeSession?.session_id || 'sin seleccionar'}
          </p>
        </div>
        <small id="chatStatus">{chatStatus}</small>
      </div>

      <div className="chat-log chat-log-curated">
        {featuredAssistantCopy ? (
          <article className="chat-message chat-message-featured">
            <strong>Asistente</strong>
            <p>{featuredAssistantCopy}</p>
          </article>
        ) : null}

        {operatorCopy ? (
          <div className="chat-operator-block">
            <span className="chat-operator-label">Operador</span>
            <button
              type="button"
              className="chat-operator-chip"
              onClick={() => sendMessage(operatorCopy)}
            >
              {operatorCopy}
            </button>
          </div>
        ) : null}

        {summaryAssistantCopy ? (
          <article className="chat-message chat-message-summary">
            <strong>Asistente</strong>
            <p>{summaryAssistantCopy}</p>
          </article>
        ) : null}
      </div>

      <div className="chat-suggestions">
        <div className="suggestions-label">Preguntas sugeridas</div>
        <div className="question-list question-list-two-column">
          {suggestions.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              className="question-chip"
              onClick={() => sendMessage(suggestion)}
            >
              {suggestion}
            </button>
          ))}
        </div>
      </div>

      {queryLogs.length ? (
        <details className="chat-debug-panel">
          <summary>
            Traza Cypher
            <span>{queryLogs.length} consultas</span>
          </summary>
          <div className="chat-debug-log">
            {queryLogs.map((entry) => (
              <article key={entry.id} className="chat-debug-entry">
                <div className="chat-debug-meta">
                  <strong>{entry.intent}</strong>
                  <span>{entry.createdAt}</span>
                </div>
                <p className="chat-debug-question">{entry.question}</p>
                <div className="chat-debug-source">Fuente: {entry.source}</div>
                <pre className="chat-debug-pre">{entry.cypher}</pre>
                <pre className="chat-debug-pre">{JSON.stringify(entry.params, null, 2)}</pre>
              </article>
            ))}
          </div>
        </details>
      ) : null}

      <form
        className="chat-input-shell"
        onSubmit={(event) => {
          event.preventDefault()
          sendMessage(draft)
        }}
      >
        <div className="chat-form">
          <input
            type="text"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="Pregunta sobre la sesion, los productos o las correlaciones..."
            autoComplete="off"
            spellCheck={false}
          />
          <button className="primary-button" type="submit" disabled={isLoading || !sessionId}>
            {isLoading ? 'Consultando...' : 'Preguntar'}
          </button>
        </div>
      </form>
    </section>
  )
}
