export interface Novel {
  id: string
  title: string
  file_format: string
  status: string
  status_message: string
  chapter_count?: number
  chunk_count?: number
  character_count?: number
  created_at: string
  updated_at: string
}

export interface Task {
  id: number
  kind: string
  status: string
  progress: number
  message: string
  error: string
}

export interface Character {
  id: string
  name: string
  aliases: string[]
  role: string
  personality: string
  speech_style: string
  background: string
  relationships: { name: string; relation: string }[]
  key_facts: string[]
  first_chapter: number | null
  last_chapter: number | null
  is_approved: boolean
  source: string
  persona_text: string
}

export interface Conversation {
  id: string
  novel: string
  character: string
  character_name: string
  title: string
  created_at: string
  updated_at: string
}

export interface Source {
  id: string
  chapter_no: number
  char_index?: number
  text: string
  score: number
}

export interface Message {
  id: number
  role: 'user' | 'assistant'
  content: string
  sources: Source[]
  rating: string | null
  created_at: string
}

export interface Chapter {
  no: number
  title: string
  char_count: number
}

export interface Summary {
  chapter_no: number
  title: string
  summary: string
  key_events: string[]
}
