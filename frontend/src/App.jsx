import React, { useState, useEffect, useRef } from 'react'
import axios from 'axios'
import ChatWindow from './components/ChatWindow'
import SubjectFilter from './components/SubjectFilter'

export default function App() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [subjectFilter, setSubjectFilter] = useState('')
  const [subjects, setSubjects] = useState([])
  const [ingestStatus, setIngestStatus] = useState(null)
  const ingestPollRef = useRef(null)

  useEffect(() => {
    axios.get('/api/subjects')
      .then(res => setSubjects(res.data.subjects || res.data || []))
      .catch(() => {})
  }, [])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!input.trim() || loading) return

    const userMsg = { role: 'user', content: input.trim(), citations: null }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const res = await axios.post('/api/query', {
        query: userMsg.content,
        subject_filter: subjectFilter || null,
      })
      const data = res.data
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.answer || data.response || '',
        citations: data.citations || [],
      }])
    } catch (err) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Sorry, something went wrong while processing your query. Please try again.',
        citations: null,
      }])
    } finally {
      setLoading(false)
    }
  }

  const handleIngest = async () => {
    setIngestStatus({ status: 'starting', message: 'Starting ingestion...' })
    try {
      const res = await axios.post('/api/ingest')
      const jobId = res.data.job_id
      setIngestStatus({ status: 'running', message: 'Ingesting notes...' })

      ingestPollRef.current = setInterval(async () => {
        try {
          const statusRes = await axios.get(`/api/ingest/status/${jobId}`)
          const s = statusRes.data
          setIngestStatus({ status: s.status, message: s.message || s.status })
          if (s.status === 'completed' || s.status === 'failed') {
            clearInterval(ingestPollRef.current)
          }
        } catch {
          clearInterval(ingestPollRef.current)
          setIngestStatus({ status: 'failed', message: 'Failed to get ingest status.' })
        }
      }, 2000)
    } catch (err) {
      setIngestStatus({ status: 'failed', message: 'Failed to start ingestion.' })
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit(e)
    }
  }

  const ingestStatusColor = ingestStatus?.status === 'completed'
    ? 'text-green-400'
    : ingestStatus?.status === 'failed'
    ? 'text-red-400'
    : 'text-yellow-400'

  return (
    <div className="flex flex-col h-screen bg-gray-900 text-gray-100">
      {/* Header */}
      <header className="flex items-center justify-between px-6 py-3 border-b border-gray-700 bg-gray-800 shrink-0">
        <div className="flex items-center gap-4">
          <h1 className="text-lg font-semibold text-white">Notes RAG</h1>
          {ingestStatus && (
            <span className={`text-xs ${ingestStatusColor}`}>
              {ingestStatus.message}
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={handleIngest}
            disabled={ingestStatus?.status === 'running' || ingestStatus?.status === 'starting'}
            className="text-sm px-3 py-1.5 rounded-md bg-gray-700 hover:bg-gray-600 text-gray-200 border border-gray-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            Ingest Notes
          </button>
          <SubjectFilter
            subjects={subjects}
            value={subjectFilter}
            onChange={setSubjectFilter}
          />
        </div>
      </header>

      {/* Chat area */}
      <ChatWindow messages={messages} loading={loading} />

      {/* Input */}
      <form
        onSubmit={handleSubmit}
        className="flex items-end gap-3 px-4 py-3 border-t border-gray-700 bg-gray-800 shrink-0"
      >
        <textarea
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask a question about your notes..."
          rows={1}
          className="flex-1 resize-none bg-gray-700 text-gray-100 placeholder-gray-500 border border-gray-600 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent leading-relaxed"
          style={{ maxHeight: '120px', overflowY: 'auto' }}
          onInput={e => {
            e.target.style.height = 'auto'
            e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'
          }}
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="px-4 py-2.5 bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium rounded-xl disabled:opacity-50 disabled:cursor-not-allowed transition-colors shrink-0"
        >
          Send
        </button>
      </form>
    </div>
  )
}
