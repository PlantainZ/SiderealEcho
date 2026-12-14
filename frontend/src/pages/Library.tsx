import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { Novel } from '../types'

const STATUS_LABEL: Record<string, string> = {
  uploaded: '已上传', parsing: '解析中', chunking: '切分中', embedding: '嵌入中',
  extracting: '抽取中', ready: '就绪', failed: '失败',
}

export default function Library() {
  const [novels, setNovels] = useState<Novel[]>([])
  const [title, setTitle] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function load() {
    try { setNovels(await api.listNovels()) } catch (e) { setError(String(e)) }
  }
  useEffect(() => { load() }, [])

  async function upload(e: React.FormEvent) {
    e.preventDefault()
    const input = document.getElementById('file') as HTMLInputElement
    const file = input?.files?.[0]
    if (!file) { setError('请选择文件'); return }
    setBusy(true); setError('')
    try {
      await api.uploadNovel(file, title)
      setTitle(''); input.value = ''; await load()
    } catch (err) { setError(String(err)) } finally { setBusy(false) }
  }

  return (
    <div>
      <h2>书库</h2>
      <form onSubmit={upload} className="card">
        <div className="row">
          <input type="file" id="file" accept=".pdf,.docx,.txt" style={{ maxWidth: 340, width: 'auto' }} />
          <input placeholder="标题（可选）" value={title} onChange={e => setTitle(e.target.value)} style={{ maxWidth: 240, width: 'auto' }} />
          <button className="primary" disabled={busy}>{busy ? '上传中…' : '上传并开始处理'}</button>
        </div>
        <p className="muted">支持 PDF / DOCX / TXT。上传后自动解析、切分、嵌入、抽取角色与剧情（需运行 worker）。</p>
      </form>
      {error && <div className="card" style={{ color: '#b91c1c' }}>{error}</div>}
      <div className="grid">
        {novels.map(n => (
          <div className="card" key={n.id}>
            <div className="spread">
              <Link to={`/novels/${n.id}`} style={{ fontSize: 17, fontWeight: 600 }}>{n.title}</Link>
              <span className={`badge ${n.status === 'ready' ? 'green' : n.status === 'failed' ? 'red' : 'gray'}`}>
                {STATUS_LABEL[n.status] || n.status}
              </span>
            </div>
            <p className="muted">{n.file_format} · {n.status_message || '—'}</p>
            <div className="row muted">
              <span>章节 {n.chapter_count ?? '-'}</span>
              <span>分块 {n.chunk_count ?? '-'}</span>
              <span>角色 {n.character_count ?? '-'}</span>
            </div>
          </div>
        ))}
        {novels.length === 0 && <p className="muted">还没有小说，上传一本开始吧。</p>}
      </div>
    </div>
  )
}
