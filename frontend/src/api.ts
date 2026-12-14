import type { Chapter, Character, Conversation, Message, Novel, Summary, Task } from './types'

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, options)
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText)
    throw new Error(text || res.statusText)
  }
  return res.json() as Promise<T>
}

function json(method: string, body: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

export const api = {
  health: () => request<any>('/api/health/'),
  listNovels: () => request<Novel[]>('/api/novels/'),
  getNovel: (id: string) => request<Novel>(`/api/novels/${id}/`),
  uploadNovel: (file: File, title?: string) => {
    const fd = new FormData()
    fd.append('file', file)
    if (title) fd.append('title', title)
    return request<Novel>('/api/novels/', { method: 'POST', body: fd })
  },
  deleteNovel: (id: string) => request<null>(`/api/novels/${id}/`, { method: 'DELETE' }),
  processNovel: (id: string) => request<Task>(`/api/novels/${id}/process/`, { method: 'POST' }),
  tasks: (id: string) => request<Task[]>(`/api/novels/${id}/tasks/`),

  chapters: (id: string) => request<Chapter[]>(`/api/novels/${id}/chapters/`),
  summaries: (id: string) => request<Summary[]>(`/api/novels/${id}/summaries/`),

  characters: (id: string) => request<Character[]>(`/api/novels/${id}/characters/`),
  createCharacter: (id: string, data: Partial<Character>) =>
    request<Character>(`/api/novels/${id}/characters/`, json('POST', data)),
  updateCharacter: (cid: string, data: Partial<Character>) =>
    request<Character>(`/api/characters/${cid}/`, json('PATCH', data)),
  deleteCharacter: (cid: string) => request<null>(`/api/characters/${cid}/`, { method: 'DELETE' }),

  conversations: (id: string) => request<Conversation[]>(`/api/novels/${id}/conversations/`),
  createConversation: (id: string, character: string) =>
    request<Conversation>(`/api/novels/${id}/conversations/`, json('POST', { character })),
  deleteConversation: (cid: string) => request<null>(`/api/conversations/${cid}/`, { method: 'DELETE' }),

  messages: (cid: string) => request<Message[]>(`/api/conversations/${cid}/messages/`),
  rateMessage: (mid: number, rating: string) =>
    request<Message>(`/api/messages/${mid}/rate/`, json('POST', { rating })),
}

export const exportUrl = (id: string, format: string, quality = 'all') =>
  `/api/novels/${id}/export/?fmt=${format}&quality=${quality}`
