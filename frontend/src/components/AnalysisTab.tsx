import { useEffect, useMemo, useRef, useState } from 'react'
import { Badge, Group, Paper, Stack, Table, Text, Title, useMantineColorScheme, useMantineTheme } from '@mantine/core'
import { BarChart } from '@mantine/charts'
import ForceGraph2D from 'react-force-graph-2d'
import type { ForceGraphMethods, NodeObject } from 'react-force-graph-2d'
import { api } from '../api/client'
import type { GraphData, MetaTheme, ThemeSummary } from '../api/client'
import { buildHierarchicalGraph, type HierarchicalLink, type LinkKind } from '../lib/hierarchicalGraph'

interface AnalysisTabProps {
  graph: GraphData
  connected: boolean
}

interface GraphNode extends NodeObject {
  id: string
  name: string
  themes: string[]
  layer?: 'meta' | 'thought'
  metaId?: string
}

interface GraphLink extends HierarchicalLink {}

const THEME_COLORS = [
  '#4c6ef5', '#12b886', '#be4bdb', '#fd7e14',
  '#22b8cf', '#e64980', '#82c91e', '#7950f2',
]

const GRAPH_HEIGHT = 480

function truncate(text: string, max: number): string {
  return text.length <= max ? text : `${text.slice(0, max - 1)}…`
}

function graphStructureKey(graph: GraphData, metaThemes: MetaTheme[]): string {
  const nodeIds = graph.nodes.map((n) => n.id).sort().join(',')
  const edgeIds = graph.edges.map((e) => e.id).sort().join(',')
  const metaNames = metaThemes.map((m) => m.name).sort().join(',')
  return `${nodeIds}|${edgeIds}|${metaNames}`
}

export function AnalysisTab({ graph, connected }: AnalysisTabProps) {
  const [themes, setThemes] = useState<ThemeSummary[]>([])
  const [metaThemes, setMetaThemes] = useState<MetaTheme[]>([])
  const [dimensions, setDimensions] = useState({ width: 800, height: GRAPH_HEIGHT })
  const containerRef = useRef<HTMLDivElement>(null)
  const fgRef = useRef<ForceGraphMethods<GraphNode, GraphLink> | undefined>(undefined)
  const themeCountMapRef = useRef<Map<string, number>>(new Map())
  const structureKeyRef = useRef('')
  const needsZoomRef = useRef(true)
  const { colorScheme } = useMantineColorScheme()
  const mantineTheme = useMantineTheme()

  useEffect(() => {
    const refresh = () => {
      api.getThemeSummary().then(setThemes).catch(console.error)
      api.getMetaThemes().then(setMetaThemes).catch(console.error)
    }
    refresh()
    const interval = setInterval(refresh, 5000)
    return () => clearInterval(interval)
  }, [graph.nodes.length, graph.edges.length])

  useEffect(() => {
    const element = containerRef.current
    if (!element) return

    const updateSize = () => {
      const width = element.clientWidth
      setDimensions((prev) =>
        Math.abs(prev.width - width) > 1 ? { width, height: GRAPH_HEIGHT } : prev,
      )
    }

    updateSize()
    const observer = new ResizeObserver(updateSize)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const themeCountMap = useMemo(
    () => new Map(themes.map((entry) => [entry.theme, entry.count])),
    [themes],
  )

  const themeToMetaMap = useMemo(() => {
    const map = new Map<string, MetaTheme>()
    metaThemes.forEach((meta) => {
      meta.member_themes.forEach((theme) => map.set(theme, meta))
    })
    return map
  }, [metaThemes])

  const metaColorMap = useMemo(() => {
    const map = new Map<string, string>()
    metaThemes.forEach((meta, index) => {
      map.set(meta.name, THEME_COLORS[index % THEME_COLORS.length])
    })
    return map
  }, [metaThemes])

  themeCountMapRef.current = themeCountMap

  const { graphData, hasMetaLayer } = useMemo(() => {
    const built = buildHierarchicalGraph(
      graph,
      metaThemes,
      dimensions.width,
      dimensions.height,
    )
    return {
      graphData: {
        nodes: built.nodes as GraphNode[],
        links: built.links as GraphLink[],
      },
      hasMetaLayer: built.hasMetaLayer,
    }
  }, [graph, metaThemes, dimensions.width, dimensions.height])

  const structureKey = useMemo(
    () => graphStructureKey(graph, metaThemes),
    [graph, metaThemes],
  )

  const refreshGraph = (fg: ForceGraphMethods<GraphNode, GraphLink>) => {
    const extended = fg as ForceGraphMethods<GraphNode, GraphLink> & { refresh?: () => void }
    extended.refresh?.()
  }

  useEffect(() => {
    const fg = fgRef.current
    if (!fg || graphData.nodes.length === 0) return

    if (hasMetaLayer) {
      if (structureKey !== structureKeyRef.current) {
        structureKeyRef.current = structureKey
        needsZoomRef.current = true
      }
      fg.d3Force('charge')?.strength(0)
      fg.d3Force('center')?.strength(0)
      refreshGraph(fg)
      const timer = window.setTimeout(() => {
        fg.zoomToFit(300, 56)
        needsZoomRef.current = false
        fg.pauseAnimation()
      }, 120)
      return () => window.clearTimeout(timer)
    }

    if (structureKey !== structureKeyRef.current) {
      structureKeyRef.current = structureKey
      needsZoomRef.current = true
      graphData.nodes.forEach((node) => {
        node.fx = undefined
        node.fy = undefined
      })
      fg.d3Force('charge')?.strength(graphData.links.length > 0 ? -140 : -50)
      fg.d3Force('center')?.strength(0.08)
      fg.resumeAnimation()
      fg.d3ReheatSimulation()
      return
    }

    refreshGraph(fg)
  }, [structureKey, graphData, hasMetaLayer])

  useEffect(() => {
    const fg = fgRef.current
    if (!fg || graphData.nodes.length === 0) return
    refreshGraph(fg)
  }, [themes, metaThemes, graphData.nodes.length])

  useEffect(() => {
    const fg = fgRef.current
    if (!fg || graphData.nodes.length === 0 || hasMetaLayer) return
    if (!needsZoomRef.current) {
      const timer = window.setTimeout(() => {
        fg.zoomToFit(300, 48)
      }, 50)
      return () => window.clearTimeout(timer)
    }
  }, [dimensions.width, hasMetaLayer])

  const nodeThemeCount = (node: GraphNode) => {
    if (node.layer === 'meta') {
      const meta = metaThemes.find((entry) => entry.name === node.name)
      return Math.max((meta?.thought_count ?? 2) * 2, 6)
    }
    const count = node.themes.reduce(
      (sum, theme) => sum + (themeCountMapRef.current.get(theme) ?? 1),
      0,
    )
    return Math.max(count, 1)
  }

  const nodeThemeColor = (node: GraphNode) => {
    if (node.layer === 'meta') {
      return metaColorMap.get(node.name) ?? THEME_COLORS[0]
    }
    for (const theme of node.themes) {
      const meta = themeToMetaMap.get(theme)
      if (meta) return metaColorMap.get(meta.name) ?? THEME_COLORS[0]
    }
    return THEME_COLORS[0]
  }

  const linkStyle = (kind: LinkKind) => {
    if (kind === 'hierarchy') {
      return {
        color: colorScheme === 'dark' ? mantineTheme.colors.gray[4] : mantineTheme.colors.gray[6],
        width: 2.5,
        dash: undefined as number[] | undefined,
      }
    }
    if (kind === 'theme') {
      return {
        color: colorScheme === 'dark' ? mantineTheme.colors.dark[1] : mantineTheme.colors.gray[5],
        width: 1.5,
        dash: [5, 4] as number[],
      }
    }
    return {
      color: colorScheme === 'dark' ? mantineTheme.colors.blue[4] : mantineTheme.colors.blue[6],
      width: 2,
      dash: undefined as number[] | undefined,
    }
  }

  const metaChartData = metaThemes.map((meta, index) => ({
    pattern: truncate(meta.name, 32),
    thoughts: meta.thought_count,
    color: THEME_COLORS[index % THEME_COLORS.length],
  }))

  const graphBg =
    colorScheme === 'dark' ? mantineTheme.colors.dark[6] : mantineTheme.colors.gray[0]
  const labelColor =
    colorScheme === 'dark' ? mantineTheme.colors.gray[3] : mantineTheme.colors.dark[6]
  const metaLabelColor =
    colorScheme === 'dark' ? mantineTheme.white : mantineTheme.colors.dark[7]

  const handleEngineStop = () => {
    if (hasMetaLayer) return
    const fg = fgRef.current
    if (!fg) return
    graphData.nodes.forEach((node) => {
      if (node.x !== undefined && node.y !== undefined) {
        node.fx = node.x
        node.fy = node.y
      }
    })
    if (needsZoomRef.current) {
      fg.zoomToFit(300, 48)
      needsZoomRef.current = false
    }
    fg.pauseAnimation()
  }

  const handleNodeDragEnd = (node: GraphNode) => {
    node.fx = node.x
    node.fy = node.y
  }

  const themeMentions = themes.reduce((sum, item) => sum + item.count, 0)
  const hierarchyLinks = graphData.links.filter((link) => link.kind === 'hierarchy').length
  const thoughtLinks = graphData.links.filter((link) => link.kind !== 'hierarchy').length

  return (
    <Stack gap="md">
      <Group justify="space-between">
        <div>
          <Title order={3}>Analysis</Title>
          <Text size="sm" c="dimmed">
            {graph.nodes.length} thoughts · {hierarchyLinks} hierarchy link
            {hierarchyLinks === 1 ? '' : 's'} · {thoughtLinks} thought link
            {thoughtLinks === 1 ? '' : 's'} · {themes.length} theme
            {themes.length === 1 ? '' : 's'} · {themeMentions} tag
            {themeMentions === 1 ? '' : 's'}
          </Text>
        </div>
        <Badge color={connected ? 'green' : 'gray'} variant="light">
          {connected ? 'Live' : 'Reconnecting...'}
        </Badge>
      </Group>

      <div
        ref={containerRef}
        style={{
          height: GRAPH_HEIGHT,
          width: '100%',
          overflow: 'hidden',
          border: `1px solid ${colorScheme === 'dark' ? mantineTheme.colors.dark[4] : mantineTheme.colors.gray[3]}`,
          borderRadius: 8,
          background: graphBg,
        }}
      >
        {graphData.nodes.length > 0 && dimensions.width > 0 ? (
          <ForceGraph2D
            ref={fgRef}
            width={dimensions.width}
            height={dimensions.height}
            graphData={graphData}
            backgroundColor={graphBg}
            nodeLabel={(node) => {
              const n = node as GraphNode
              if (n.layer === 'meta') {
                return `${n.name}\n${n.themes.join(' · ')}`
              }
              return `${n.name}\n${n.themes.join(', ')}`
            }}
            nodeVal={(node) => nodeThemeCount(node as GraphNode)}
            nodeRelSize={5}
            nodeColor={(node) => nodeThemeColor(node as GraphNode)}
            nodeCanvasObjectMode={() => 'after'}
            nodeCanvasObject={(node, ctx, globalScale) => {
              const n = node as GraphNode
              if (n.x === undefined || n.y === undefined) return
              const isMeta = n.layer === 'meta'
              const fontSize = Math.max((isMeta ? 11 : 10) / globalScale, 3)
              ctx.font = `${isMeta ? '600 ' : ''}${fontSize}px sans-serif`
              ctx.textAlign = 'center'
              ctx.textBaseline = 'top'
              ctx.fillStyle = isMeta ? metaLabelColor : labelColor
              ctx.fillText(
                truncate(n.name, isMeta ? 36 : 28),
                n.x,
                n.y + (isMeta ? 10 : 6) / globalScale,
              )
            }}
            linkLabel={(link) => (link as GraphLink).relationship}
            linkColor={(link) => {
              const l = link as GraphLink
              if (l.kind === 'hierarchy') {
                return metaColorMap.get(l.relationship) ?? linkStyle('hierarchy').color
              }
              return linkStyle(l.kind).color
            }}
            linkWidth={(link) => linkStyle((link as GraphLink).kind).width}
            linkLineDash={(link) => linkStyle((link as GraphLink).kind).dash ?? null}
            linkDirectionalArrowLength={(link) =>
              (link as GraphLink).kind === 'hierarchy' ? 5 : 4
            }
            linkDirectionalArrowRelPos={1}
            d3AlphaDecay={hasMetaLayer ? 1 : 0.06}
            d3VelocityDecay={hasMetaLayer ? 0.9 : 0.55}
            cooldownTicks={hasMetaLayer ? 0 : 80}
            warmupTicks={hasMetaLayer ? 0 : 40}
            onEngineStop={handleEngineStop}
            onNodeDragEnd={handleNodeDragEnd}
          />
        ) : (
          <Text c="dimmed" ta="center" mt="xl">
            Submit thoughts to see the graph grow.
          </Text>
        )}
      </div>

      <Text size="xs" c="dimmed">
        {hasMetaLayer
          ? 'Meta-patterns sit on the top layer; thoughts connect upward. Dashed links are shared themes; solid blue links are semantic connections.'
          : 'Run meta-analysis (2+ themes) for a two-layer hierarchy. Hover nodes and links for details.'}
      </Text>

      {metaThemes.length > 0 && (
        <>
          <Title order={4}>Meta-patterns</Title>
          <Text size="sm" c="dimmed" mb="xs">
            Umbrella dynamics that group related themes across your thoughts.
          </Text>
          <BarChart
            h={200}
            data={metaChartData}
            dataKey="pattern"
            series={[{ name: 'thoughts', color: 'blue.6' }]}
            tickLine="y"
          />
          <Stack gap="sm">
            {metaThemes.map((meta) => (
              <Paper key={meta.name} p="sm" withBorder>
                <Text fw={600}>{meta.name}</Text>
                <Text size="sm" c="dimmed" mb={4}>
                  {meta.description}
                </Text>
                <Text size="xs" c="dimmed">
                  {meta.thought_count} thoughts · {meta.member_themes.join(' · ')}
                </Text>
              </Paper>
            ))}
          </Stack>
        </>
      )}

      <Title order={4}>Canonical themes</Title>
      <Text size="xs" c="dimmed" mb="xs">
        Each row is a theme label, not a thought. One thought can add 1–2 rows worth of
        counts; every dot on the graph is one thought.
      </Text>
      <Table striped highlightOnHover>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Theme</Table.Th>
            <Table.Th>Count</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {themes.map((t) => (
            <Table.Tr key={t.theme}>
              <Table.Td>{t.theme}</Table.Td>
              <Table.Td>{t.count}</Table.Td>
            </Table.Tr>
          ))}
          {themes.length === 0 && (
            <Table.Tr>
              <Table.Td colSpan={2}>
                <Text c="dimmed" size="sm">No themes yet.</Text>
              </Table.Td>
            </Table.Tr>
          )}
        </Table.Tbody>
      </Table>
    </Stack>
  )
}
