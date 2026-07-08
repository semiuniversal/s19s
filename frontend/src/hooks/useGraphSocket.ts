import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import type { Edge, GraphData, Thought } from '../api/client'

function getWsUrl(): string {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${window.location.host}/ws/graph`
}

export function useGraphSocket() {
  const [graph, setGraph] = useState<GraphData>({ nodes: [], edges: [] })
  const [connected, setConnected] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)
  const reconnectRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return

    const ws = new WebSocket(getWsUrl())
    wsRef.current = ws

    ws.onopen = () => setConnected(true)
    ws.onclose = () => {
      setConnected(false)
      reconnectRef.current = setTimeout(connect, 2000)
    }
    ws.onerror = () => ws.close()

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data)
      if (data.type === 'snapshot') {
        setGraph(data.payload as GraphData)
      } else if (data.type === 'node_added') {
        const node = data.payload as Thought
        setGraph((prev) => ({
          ...prev,
          nodes: prev.nodes.some((n) => n.id === node.id)
            ? prev.nodes
            : [...prev.nodes, node],
        }))
      } else if (data.type === 'edge_added') {
        const edge = data.payload as Edge
        setGraph((prev) => ({
          ...prev,
          edges: prev.edges.some((e) => e.id === edge.id)
            ? prev.edges
            : [...prev.edges, edge],
        }))
      } else if (data.type === 'graph_cleared') {
        setGraph({ nodes: [], edges: [] })
      }
    }
  }, [])

  useEffect(() => {
    api.getGraph().then(setGraph).catch(console.error)
    connect()
    return () => {
      if (reconnectRef.current) clearTimeout(reconnectRef.current)
      wsRef.current?.close()
    }
  }, [connect])

  return { graph, connected }
}
