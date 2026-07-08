import { useEffect, useMemo, useRef, useState } from 'react'
import { Badge, Group, Stack, Table, Text, Title } from '@mantine/core'
import { PieChart } from '@mantine/charts'
import ForceGraph2D from 'react-force-graph-2d'
import type { ForceGraphMethods } from 'react-force-graph-2d'
import { api } from '../api/client'
import type { Edge, GraphData, ThemeSummary } from '../api/client'

interface AnalysisTabProps {
  graph: GraphData
  connected: boolean
}

interface GraphNode {
  id: string
  name: string
  themes: string[]
}

interface GraphLink {
  source: string
  target: string
  relationship: string
}

export function AnalysisTab({ graph, connected }: AnalysisTabProps) {
  const [themes, setThemes] = useState<ThemeSummary[]>([])
  const fgRef = useRef<ForceGraphMethods | undefined>(undefined)

  useEffect(() => {
    api.getThemeSummary().then(setThemes).catch(console.error)
    const interval = setInterval(() => {
      api.getThemeSummary().then(setThemes).catch(console.error)
    }, 3000)
    return () => clearInterval(interval)
  }, [graph.nodes.length, graph.edges.length])

  const graphData = useMemo(() => {
    const nodes: GraphNode[] = graph.nodes.map((n) => ({
      id: n.id,
      name: n.themes[0] || n.text.slice(0, 40),
      themes: n.themes,
    }))
    const links: GraphLink[] = graph.edges.map((e: Edge) => ({
      source: e.source_id,
      target: e.target_id,
      relationship: e.relationship,
    }))
    return { nodes, links }
  }, [graph])

  const pieColors = [
    'blue.6', 'teal.6', 'grape.6', 'orange.6',
    'cyan.6', 'pink.6', 'lime.6', 'violet.6',
  ]
  const pieData = themes.slice(0, 8).map((t, i) => ({
    name: t.theme,
    value: t.count,
    color: pieColors[i % pieColors.length],
  }))

  return (
    <Stack gap="md">
      <Group justify="space-between">
        <Title order={3}>Analysis</Title>
        <Badge color={connected ? 'green' : 'gray'} variant="light">
          {connected ? 'Live' : 'Reconnecting...'}
        </Badge>
      </Group>

      <div style={{ height: 400, border: '1px solid var(--mantine-color-gray-3)', borderRadius: 8 }}>
        {graphData.nodes.length > 0 ? (
          <ForceGraph2D
            ref={fgRef}
            graphData={graphData}
            nodeLabel={(node) => {
              const n = node as GraphNode
              return `${n.name}\n${n.themes.join(', ')}`
            }}
            linkLabel={(link) => (link as GraphLink).relationship}
            nodeAutoColorBy="name"
            linkDirectionalArrowLength={3}
            linkDirectionalArrowRelPos={1}
            width={undefined}
            height={400}
          />
        ) : (
          <Text c="dimmed" ta="center" mt="xl">
            Submit thoughts to see the graph grow.
          </Text>
        )}
      </div>

      <Title order={4}>Theme frequency</Title>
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

      {pieData.length > 0 && (
        <>
          <Title order={4}>Top themes</Title>
          <PieChart
            data={pieData}
            withLabels
            labelsType="percent"
            size={200}
          />
        </>
      )}
    </Stack>
  )
}
