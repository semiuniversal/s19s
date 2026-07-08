export interface Thought {
  id: string
  text: string
  created_at: string
  source: 'voice' | 'bulk_import'
  themes: string[]
}

export interface Edge {
  id: string
  source_id: string
  target_id: string
  relationship: string
  similarity: number
  created_at: string
}

export interface GraphData {
  nodes: Thought[]
  edges: Edge[]
  thought_count?: number
  unique_theme_count?: number
  theme_mention_count?: number
}

export interface MetaTheme {
  name: string
  description: string
  member_themes: string[]
  thought_count: number
}

export interface ThemeSummary {
  theme: string
  count: number
}

export interface Settings {
  model: string
  similarity_threshold: number
  top_k_candidates: number
}

export interface WSEvent {
  type: 'snapshot' | 'node_added' | 'edge_added' | 'graph_cleared'
  payload: GraphData | Thought | Edge | Record<string, never>
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...init?.headers },
    ...init,
  })
  if (!response.ok) {
    const detail = await response.text()
    throw new Error(detail || `Request failed: ${response.status}`)
  }
  return response.json() as Promise<T>
}

export const api = {
  getGraph: () => request<GraphData>('/api/graph'),
  getThemeSummary: () => request<ThemeSummary[]>('/api/themes/summary'),
  getMetaThemes: () => request<MetaTheme[]>('/api/themes/meta'),
  getSettings: () => request<Settings>('/api/settings'),
  updateSettings: (settings: Partial<Settings>) =>
    request<Settings>('/api/settings', {
      method: 'POST',
      body: JSON.stringify(settings),
    }),
  getModels: () => request<{ data: { id: string }[] }>('/api/models'),
  submitThought: (text: string, source: 'voice' | 'bulk_import' = 'voice') =>
    request<{ status: string }>('/api/thoughts', {
      method: 'POST',
      body: JSON.stringify({ text, source }),
    }),
  submitBulk: (text: string) =>
    request<{ status: string; count: number }>('/api/thoughts/bulk', {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),
  clearSession: () =>
    request<{ status: string }>('/api/settings/clear', { method: 'POST' }),
}
