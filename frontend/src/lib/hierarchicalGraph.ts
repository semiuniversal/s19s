import type { Edge, GraphData, MetaTheme, Thought } from '../api/client'

export type GraphLayer = 'meta' | 'thought'
export type LinkKind = 'hierarchy' | 'theme' | 'semantic'

export interface HierarchicalNode {
  id: string
  name: string
  themes: string[]
  layer: GraphLayer
  metaId?: string
  fx?: number
  fy?: number
}

export interface HierarchicalLink {
  source: string
  target: string
  relationship: string
  similarity: number
  kind: LinkKind
}

function truncate(text: string, max: number): string {
  return text.length <= max ? text : `${text.slice(0, max - 1)}…`
}

function linkKind(relationship: string): LinkKind {
  if (relationship.startsWith('shared theme:')) return 'theme'
  return 'semantic'
}

function resolveMetaIndex(themes: string[], metaThemes: MetaTheme[]): number {
  for (const theme of themes) {
    const index = metaThemes.findIndex((meta) => meta.member_themes.includes(theme))
    if (index >= 0) return index
  }
  return -1
}

export function buildHierarchicalGraph(
  graph: GraphData,
  metaThemes: MetaTheme[],
  width: number,
  height: number,
): { nodes: HierarchicalNode[]; links: HierarchicalLink[]; hasMetaLayer: boolean } {
  const thoughtNodes: HierarchicalNode[] = graph.nodes.map((thought: Thought) => ({
    id: thought.id,
    name: thought.themes[0] || truncate(thought.text, 40),
    themes: thought.themes,
    layer: 'thought' as const,
  }))

  const links: HierarchicalLink[] = graph.edges.map((edge: Edge) => ({
    source: edge.source_id,
    target: edge.target_id,
    relationship: edge.relationship,
    similarity: edge.similarity,
    kind: linkKind(edge.relationship),
  }))

  if (metaThemes.length === 0 || width <= 0) {
    return { nodes: thoughtNodes, links, hasMetaLayer: false }
  }

  const metaY = height * 0.16
  const thoughtY = height * 0.78
  const metaSpacing = width / (metaThemes.length + 1)

  const metaNodes: HierarchicalNode[] = metaThemes.map((meta, index) => ({
    id: `meta-${index}`,
    name: meta.name,
    themes: meta.member_themes,
    layer: 'meta',
    fx: metaSpacing * (index + 1),
    fy: metaY,
  }))

  const grouped = new Map<string, HierarchicalNode[]>()
  const uncategorized: HierarchicalNode[] = []

  for (const node of thoughtNodes) {
    const metaIndex = resolveMetaIndex(node.themes, metaThemes)
    if (metaIndex < 0) {
      uncategorized.push(node)
      continue
    }
    const metaId = `meta-${metaIndex}`
    node.metaId = metaId
    if (!grouped.has(metaId)) grouped.set(metaId, [])
    grouped.get(metaId)!.push(node)
    links.push({
      source: metaId,
      target: node.id,
      relationship: metaThemes[metaIndex].name,
      similarity: 1,
      kind: 'hierarchy',
    })
  }

  for (const [metaId, nodes] of grouped) {
    const metaNode = metaNodes.find((node) => node.id === metaId)
    const centerX = metaNode?.fx ?? width / 2
    const spread = Math.min(88, width / Math.max(nodes.length, 1))
    nodes.forEach((node, index) => {
      node.fx = centerX + (index - (nodes.length - 1) / 2) * spread
      node.fy = thoughtY
    })
  }

  uncategorized.forEach((node, index) => {
    node.fx = width * 0.12 + (index % 6) * 72
    node.fy = thoughtY + 36
  })

  return {
    nodes: [...metaNodes, ...Array.from(grouped.values()).flat(), ...uncategorized],
    links,
    hasMetaLayer: true,
  }
}
