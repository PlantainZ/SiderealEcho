import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, exportUrl } from '../api'
import type { Character, Conversation, Novel, Summary, Task } from '../types'

const STATUS_LABEL: Record<string, string> = {
  uploaded: '已上传', parsing: '解析中', chunking: '切分中', embedding: '嵌入中',
  extracting: '抽取中', ready: '就绪', failed: '失败',
}
const ROLE_LABEL: Record<string, string> = { protagonist: '主角', supporting: '配角', other: '其他' }

type Tab = 'characters' | 'summaries' | 'conversations' | 'export'

export default function NovelDetail() {
  const { id = '' } = useParams()
  const [novel, setNovel] = useState<Novel | null>(null)
  const [tab, setTab] = useState<Tab>('characters')
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    if (!id) return
    try { setNovel(await api.getNovel(id)) } catch (e) { setError(String(e)) }
  }, [id])
  useEffect(() => { load() }, [load])

  if (!novel) return <div className="muted">加载中…</div>

  return (
    <div>
      <Link to="/" className="muted">← 返回书库</Link>
      <div className="spread">
        <div>
          <h2 style={{ marginBottom: 4 }}>{novel.title}</h2>
          <p className="muted">
            <span className={`badge ${novel.status === 'ready' ? 'green' : novel.status === 'failed' ? 'red' : 'gray'}`}>
              {STATUS_LABEL[novel.status] || novel.status}
            </span>
            {' '}{novel.status_message || ''}
          </p>
        </div>
        <button onClick={async () => { try { await api.processNovel(id); load() } catch (e) { setError(String(e)) } }}>重新处理</button>
      </div>

      <TaskPanel novelId={id} />

      <div className="tabs">
        {([['characters', '角色'], ['summaries', '章节摘要'], ['conversations', '对话'], ['export', '导出']] as [Tab, string][]).map(([k, l]) => (
          <button key={k} className={`tab ${tab === k ? 'active' : ''}`} onClick={() => setTab(k)}>{l}</button>
        ))}
      </div>

      {error && <div className="card" style={{ color: '#b91c1c' }}>{error}</div>}
      {tab === 'characters' && <CharactersPanel novelId={id} />}
      {tab === 'summaries' && <SummariesPanel novelId={id} />}
      {tab === 'conversations' && <ConversationsPanel novelId={id} />}
      {tab === 'export' && <ExportPanel novelId={id} />}
    </div>
  )
}

function TaskPanel({ novelId }: { novelId: string }) {
  const [task, setTask] = useState<Task | null>(null)
  useEffect(() => {
    let timer: number | undefined
    async function poll() {
      try {
        const t = await api.tasks(novelId)
        const latest = t[0] ?? null
        setTask(latest)
        if (latest && (latest.status === 'pending' || latest.status === 'running')) {
          timer = window.setTimeout(poll, 2000)
        }
      } catch { /* 忽略轮询错误 */ }
    }
    poll()
    return () => window.clearTimeout(timer)
  }, [novelId])

  if (!task || task.status === 'done') return null
  if (task.status === 'failed') return <div className="card" style={{ color: '#b91c1c' }}>处理失败：{task.error}</div>
  return (
    <div className="card">
      <div className="muted" style={{ marginBottom: 6 }}>{task.message || '处理中'}（{task.progress}%）</div>
      <div className="progress"><div style={{ width: `${task.progress}%` }} /></div>
    </div>
  )
}

function CharactersPanel({ novelId }: { novelId: string }) {
  const [chars, setChars] = useState<Character[]>([])
  const [editing, setEditing] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)

  async function load() { setChars(await api.characters(novelId)) }
  useEffect(() => { load() }, [novelId])

  async function approve(c: Character) { await api.updateCharacter(c.id, { is_approved: true }); load() }
  async function remove(c: Character) {
    if (confirm(`删除角色「${c.name}」？其对话也会一并删除。`)) { await api.deleteCharacter(c.id); load() }
  }

  return (
    <div className="grid">
      {!creating && <div><button onClick={() => setCreating(true)}>+ 手动新增角色</button></div>}
      {creating && <CharacterForm novelId={novelId} onDone={() => { setCreating(false); load() }} onCancel={() => setCreating(false)} />}
      {chars.map(c => editing === c.id
        ? <CharacterForm key={c.id} novelId={novelId} initial={c} onDone={() => { setEditing(null); load() }} onCancel={() => setEditing(null)} />
        : (
          <div className="card" key={c.id}>
            <div className="spread">
              <div>
                <strong>{c.name}</strong>
                <span className="badge" style={{ marginLeft: 8 }}>{ROLE_LABEL[c.role] || c.role}</span>
                <span className={`badge ${c.is_approved ? 'green' : 'gray'}`} style={{ marginLeft: 8 }}>{c.is_approved ? '已审核' : '待审核'}</span>
                <span className="badge gray" style={{ marginLeft: 8 }}>{c.source === 'manual' ? '人工' : '自动'}</span>
              </div>
              <div className="row">
                {!c.is_approved && <button onClick={() => approve(c)}>通过</button>}
                <button onClick={() => setEditing(c.id)}>编辑</button>
                <button className="danger" onClick={() => remove(c)}>删除</button>
              </div>
            </div>
            <dl className="kv">
              {c.personality && <><dt>性格</dt><dd>{c.personality}</dd></>}
              {c.speech_style && <><dt>说话风格</dt><dd>{c.speech_style}</dd></>}
              {c.background && <><dt>背景</dt><dd>{c.background}</dd></>}
              {(c.relationships?.length ?? 0) > 0 && <><dt>关系</dt><dd>{c.relationships.map(r => `${r.name}（${r.relation}）`).join('；')}</dd></>}
              {(c.key_facts?.length ?? 0) > 0 && <><dt>关键经历</dt><dd>{c.key_facts.join('；')}</dd></>}
              {c.first_chapter != null && <><dt>出场</dt><dd>第{c.first_chapter}章 — 第{c.last_chapter}章</dd></>}
            </dl>
          </div>
        ))}
    </div>
  )
}

function CharacterForm({ novelId, initial, onDone, onCancel }: { novelId: string; initial?: Character; onDone: () => void; onCancel: () => void }) {
  const [form, setForm] = useState({
    name: initial?.name ?? '',
    aliases: (initial?.aliases ?? []).join('、'),
    role: initial?.role ?? 'other',
    personality: initial?.personality ?? '',
    speech_style: initial?.speech_style ?? '',
    background: initial?.background ?? '',
    relationships: (initial?.relationships ?? []).map(r => `${r.name}:${r.relation}`).join('；'),
    key_facts: (initial?.key_facts ?? []).join('；'),
  })
  const set = (k: string, v: string) => setForm(f => ({ ...f, [k]: v }))

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    const payload: Partial<Character> = {
      name: form.name,
      aliases: form.aliases.split(/[、,，]/).map(s => s.trim()).filter(Boolean),
      role: form.role,
      personality: form.personality,
      speech_style: form.speech_style,
      background: form.background,
      relationships: form.relationships.split(/[；;]/).map(s => s.trim()).filter(Boolean).map(s => {
        const [name, ...rest] = s.split(/[:：]/)
        return { name: name.trim(), relation: rest.join(':').trim() }
      }),
      key_facts: form.key_facts.split(/[；;]/).map(s => s.trim()).filter(Boolean),
    }
    if (initial) await api.updateCharacter(initial.id, payload)
    else await api.createCharacter(novelId, payload)
    onDone()
  }

  return (
    <form className="card" onSubmit={submit}>
      <div className="grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
        <div className="field"><label>姓名</label><input value={form.name} onChange={e => set('name', e.target.value)} required /></div>
        <div className="field"><label>别名（顿号分隔）</label><input value={form.aliases} onChange={e => set('aliases', e.target.value)} /></div>
        <div className="field"><label>定位</label>
          <select value={form.role} onChange={e => set('role', e.target.value)}>
            <option value="protagonist">主角</option><option value="supporting">配角</option><option value="other">其他</option>
          </select>
        </div>
        <div className="field"><label>性格</label><input value={form.personality} onChange={e => set('personality', e.target.value)} /></div>
        <div className="field"><label>说话风格</label><input value={form.speech_style} onChange={e => set('speech_style', e.target.value)} /></div>
        <div className="field"><label>背景</label><input value={form.background} onChange={e => set('background', e.target.value)} /></div>
        <div className="field" style={{ gridColumn: '1 / -1' }}><label>人物关系（格式：名称:关系，用；分隔）</label><input value={form.relationships} onChange={e => set('relationships', e.target.value)} /></div>
        <div className="field" style={{ gridColumn: '1 / -1' }}><label>关键经历（用；分隔）</label><input value={form.key_facts} onChange={e => set('key_facts', e.target.value)} /></div>
      </div>
      <div className="row"><button className="primary">保存</button><button type="button" onClick={onCancel}>取消</button></div>
    </form>
  )
}

function SummariesPanel({ novelId }: { novelId: string }) {
  const [sums, setSums] = useState<Summary[]>([])
  useEffect(() => { api.summaries(novelId).then(setSums).catch(() => {}) }, [novelId])
  if (sums.length === 0) return <p className="muted">暂无摘要（需完成「章节摘要」步骤）</p>
  return (
    <div className="grid">
      {sums.map(s => (
        <div className="card" key={s.chapter_no}>
          <strong>第{s.chapter_no}章 · {s.title}</strong>
          <p>{s.summary}</p>
          {(s.key_events?.length ?? 0) > 0 && <ul>{s.key_events.map((e, i) => <li key={i}>{e}</li>)}</ul>}
        </div>
      ))}
    </div>
  )
}

function ConversationsPanel({ novelId }: { novelId: string }) {
  const [convs, setConvs] = useState<Conversation[]>([])
  const [chars, setChars] = useState<Character[]>([])
  const [sel, setSel] = useState('')
  const navigate = useNavigate()

  async function load() {
    setConvs(await api.conversations(novelId))
    setChars(await api.characters(novelId))
  }
  useEffect(() => { load() }, [novelId])

  async function create() {
    if (!sel) return
    const conv = await api.createConversation(novelId, sel)
    navigate(`/conversations/${conv.id}`)
  }
  async function remove(cid: string) {
    if (confirm('删除该对话？')) { await api.deleteConversation(cid); load() }
  }

  return (
    <div className="grid">
      <div className="card row">
        <select value={sel} onChange={e => setSel(e.target.value)} style={{ maxWidth: 260, width: 'auto' }}>
          <option value="">选择角色…</option>
          {chars.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <button className="primary" disabled={!sel} onClick={create}>新建对话</button>
      </div>
      {convs.map(c => (
        <div className="card spread" key={c.id}>
          <Link to={`/conversations/${c.id}`} style={{ fontWeight: 600 }}>{c.title}</Link>
          <div className="row">
            <span className="badge">{c.character_name}</span>
            <button className="danger" onClick={() => remove(c.id)}>删除</button>
          </div>
        </div>
      ))}
      {convs.length === 0 && <p className="muted">暂无对话</p>}
    </div>
  )
}

function ExportPanel({ novelId }: { novelId: string }) {
  const formats: [string, string][] = [
    ['sharegpt', 'ShareGPT（多轮对话，推荐）'],
    ['alpaca', 'Alpaca（单轮指令）'],
    ['chatml', 'ChatML（token 序列）'],
    ['characters', '角色卡（persona）'],
  ]
  const linkStyle = { display: 'inline-block', cursor: 'pointer', border: '1px solid #d1d5db', background: '#fff', color: '#111827', borderRadius: 8, padding: '7px 14px', fontSize: 14 }
  return (
    <div className="card">
      <p>导出微调数据集（数据均来自本地对话与角色卡，格式说明见 docs/data-formats.md）：</p>
      <div className="grid">
        {formats.map(([f, l]) => (
          <div className="row" key={f}>
            <a style={linkStyle} href={exportUrl(novelId, f)} download>{l}</a>
            {f !== 'characters' && <a style={linkStyle} href={exportUrl(novelId, f, 'up')} download>仅「已赞」</a>}
          </div>
        ))}
      </div>
    </div>
  )
}
