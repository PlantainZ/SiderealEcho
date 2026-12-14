import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import ReactMarkdown from 'react-markdown'
import { api } from '../api'
import type { Message, Source } from '../types'

interface SSEEvent { event: string; data: any }

function parseSSE(part: string): SSEEvent | null {
  let event = 'message'
  let data: any = null
  for (const line of part.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) {
      try { data = JSON.parse(line.slice(5).trim()) } catch { data = line.slice(5).trim() }
    }
  }
  return { event, data }
}

export default function Chat() {
  const { id = '' } = useParams()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [error, setError] = useState('')
  const [latestSources, setLatestSources] = useState<Source[]>([])
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (id) api.messages(id).then(setMessages).catch(e => setError(String(e)))
  }, [id])

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  async function send() {
    const text = input.trim()
    if (!text || streaming || !id) return
    setInput('')
    setStreaming(true)
    setError('')
    setLatestSources([])
    setMessages(prev => [...prev, { id: Date.now(), role: 'user', content: text, sources: [], rating: null, created_at: '' }])

    try {
      const res = await fetch(`/api/conversations/${id}/chat/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text }),
      })
      if (!res.ok || !res.body) throw new Error(`请求失败（HTTP ${res.status}）`)
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buf = ''
      let acc = ''
      const assistantId = Date.now() + 1
      setMessages(prev => [...prev, { id: assistantId, role: 'assistant', content: '', sources: [], rating: null, created_at: '' }])

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buf += decoder.decode(value, { stream: true })
        const parts = buf.split('\n\n')
        buf = parts.pop() ?? ''
        for (const part of parts) {
          const ev = parseSSE(part)
          if (!ev) continue
          if (ev.event === 'delta') {
            acc += ev.data
            setMessages(prev => prev.map(m => (m.id === assistantId ? { ...m, content: acc } : m)))
          } else if (ev.event === 'sources') {
            setLatestSources(ev.data)
          } else if (ev.event === 'error') {
            setError(String(ev.data))
          }
        }
      }
      api.messages(id).then(setMessages).catch(() => {})
    } catch (e) {
      setError(String(e))
    } finally {
      setStreaming(false)
    }
  }

  async function rate(mid: number, rating: string) {
    try {
      await api.rateMessage(mid, rating)
      setMessages(prev => prev.map(m => (m.id === mid ? { ...m, rating } : m)))
    } catch (e) { setError(String(e)) }
  }

  return (
    <div>
      <div className="spread" style={{ marginBottom: 8 }}>
        <Link to="/" className="muted">← 返回书库</Link>
        {latestSources.length > 0 && <span className="muted">本轮引用 {latestSources.length} 段剧情</span>}
      </div>
      <div className="chat-window card">
        <div className="chat-messages">
          {messages.map(m => (
            <div key={m.id} className={`msg ${m.role}`}>
              <div className="bubble">
                {m.role === 'assistant' ? <ReactMarkdown>{m.content}</ReactMarkdown> : <span>{m.content}</span>}
              </div>
              <div className="meta">
                {m.role === 'assistant' && (
                  <>
                    {(m.sources?.length ?? 0) > 0 && (
                      <details className="sources">
                        <summary>引用来源（{m.sources.length}）</summary>
                        {m.sources.map(s => (
                          <div key={s.id} style={{ marginBottom: 6 }}>
                            <span style={{ color: '#2563eb' }}>[第{s.chapter_no}章]</span> {s.text.slice(0, 120)}…
                          </div>
                        ))}
                      </details>
                    )}
                    {!streaming && (
                      <span className="actions">
                        <button style={{ padding: '2px 8px', fontSize: 12 }} onClick={() => rate(m.id, 'up')}>👍 {m.rating === 'up' ? '已赞' : ''}</button>
                        <button style={{ padding: '2px 8px', fontSize: 12 }} onClick={() => rate(m.id, 'down')}>👎 {m.rating === 'down' ? '已踩' : ''}</button>
                      </span>
                    )}
                  </>
                )}
              </div>
            </div>
          ))}
          {streaming && <div className="muted">生成中…</div>}
          <div ref={bottomRef} />
        </div>
        {error && <div style={{ color: '#b91c1c', padding: '0 4px' }}>{error}</div>}
        <div className="chat-input">
          <input
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
            placeholder="输入消息，Enter 发送，Shift+Enter 换行"
            disabled={streaming}
          />
          <button className="primary" onClick={send} disabled={streaming || !input.trim()}>发送</button>
        </div>
      </div>
    </div>
  )
}
