import {
  Background,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { motion } from 'framer-motion'
import { BookOpen, Brain, CheckCircle2, Database, RotateCcw, Sparkles, Wrench, XCircle } from 'lucide-react'
import { useMemo } from 'react'
import type { NodeId } from '@/lib/api'
import { NODE_DOCS, NO_MEMORY_MODES } from '@/lib/graph'
import { cn } from '@/lib/utils'

export type NodeState = 'idle' | 'active' | 'visited' | 'dim'

const ICONS: Record<NodeId, typeof Brain> = {
  verify: CheckCircle2,
  diagnose: Brain,
  act: Sparkles,
  tools: Wrench,
  reflect: RotateCcw,
  learn: BookOpen,
  memory: Database,
}

const POS: Record<NodeId, { x: number; y: number }> = {
  reflect: { x: 130, y: 0 },
  verify: { x: 0, y: 150 },
  diagnose: { x: 260, y: 150 },
  act: { x: 520, y: 150 },
  learn: { x: 0, y: 300 },
  memory: { x: 260, y: 300 },
  tools: { x: 520, y: 300 },
}

type AgentNodeData = {
  id: NodeId
  state: NodeState
  verdict?: 'pass' | 'fail' | null
  count?: number
  selected?: boolean
  compact?: boolean
}

function AgentNode({ data }: NodeProps<Node<AgentNodeData>>) {
  const Icon = data.id === 'verify' && data.verdict === 'fail' ? XCircle : ICONS[data.id]
  const doc = NODE_DOCS[data.id]
  const active = data.state === 'active'
  const tone =
    data.verdict === 'pass'
      ? 'border-[var(--status-good)] text-[var(--status-good-text)]'
      : data.verdict === 'fail'
        ? 'border-[var(--status-critical)] text-[var(--status-critical)]'
        : active
          ? 'border-[var(--node-glow)] text-foreground'
          : 'border-border text-foreground'
  const handle = '!h-1.5 !w-1.5 !min-h-0 !min-w-0 !border-0 !bg-transparent'
  return (
    <motion.div
      animate={{ scale: active ? 1.06 : 1, opacity: data.state === 'dim' ? 0.35 : 1 }}
      transition={{ type: 'spring', stiffness: 400, damping: 26 }}
      className={cn(
        'relative w-[180px] rounded-xl border-2 bg-card px-3 py-2.5 shadow-sm transition-colors',
        tone,
        data.state === 'visited' && 'bg-muted/60',
        data.selected && 'ring-2 ring-[var(--node-glow)] ring-offset-2 ring-offset-background',
      )}
    >
      {active && (
        <motion.span
          className="pointer-events-none absolute inset-0 rounded-xl"
          initial={{ boxShadow: '0 0 0 0 var(--node-glow)' }}
          animate={{ boxShadow: ['0 0 0 0 var(--node-glow)', '0 0 0 10px transparent'] }}
          transition={{ duration: 1.2, repeat: Infinity }}
        />
      )}
      <div className="flex items-center gap-2">
        <Icon className="size-4 shrink-0" aria-hidden />
        <span className="font-medium text-sm">{doc.title}</span>
        {!!data.count && (
          <span className="ml-auto rounded-full bg-muted px-1.5 text-[11px] tabular text-muted-foreground">×{data.count}</span>
        )}
      </div>
      {!data.compact && <p className="mt-0.5 text-[11px] leading-snug text-muted-foreground">{doc.short}</p>}
      {(['t1', 't2'] as const).map((id, k) => (
        <Handle key={id} id={id} type={k ? 'target' : 'source'} position={Position.Top} className={handle} style={{ left: k ? '70%' : '30%' }} />
      ))}
      {(['t1', 't2'] as const).map((id, k) => (
        <Handle key={`${id}x`} id={`${id}x`} type={k ? 'source' : 'target'} position={Position.Top} className={handle} style={{ left: k ? '70%' : '30%' }} />
      ))}
      {(['b1', 'b2'] as const).map((id, k) => (
        <Handle key={id} id={id} type={k ? 'target' : 'source'} position={Position.Bottom} className={handle} style={{ left: k ? '70%' : '30%' }} />
      ))}
      {(['b1', 'b2'] as const).map((id, k) => (
        <Handle key={`${id}x`} id={`${id}x`} type={k ? 'source' : 'target'} position={Position.Bottom} className={handle} style={{ left: k ? '70%' : '30%' }} />
      ))}
      <Handle id="l" type="target" position={Position.Left} className={handle} />
      <Handle id="lx" type="source" position={Position.Left} className={handle} />
      <Handle id="r" type="source" position={Position.Right} className={handle} />
      <Handle id="rx" type="target" position={Position.Right} className={handle} />
    </motion.div>
  )
}

const nodeTypes = { agent: AgentNode }

// [id, source, sourceHandle, target, targetHandle, label, dashed]
const EDGES: [string, NodeId, string, NodeId, string, string, boolean?][] = [
  ['verify-diagnose', 'verify', 'r', 'diagnose', 'l', 'fail'],
  ['diagnose-act', 'diagnose', 'r', 'act', 'l', ''],
  ['act-tools', 'act', 'b1', 'tools', 't1x', 'call'],
  ['tools-act', 'tools', 't2x', 'act', 'b2', 'result'],
  ['act-verify', 'act', 't1', 'verify', 't2', 'check'],
  ['verify-reflect', 'verify', 't1', 'reflect', 'l', 'reflexion'],
  ['reflect-diagnose', 'reflect', 'r', 'diagnose', 't2', ''],
  ['verify-learn', 'verify', 'b1', 'learn', 't1x', 'pass / give up'],
  ['learn-memory', 'learn', 'r', 'memory', 'l', 'store', true],
  ['memory-diagnose', 'memory', 't2x', 'diagnose', 'b2', 'retrieve', true],
]

export interface AgentGraphProps {
  mode?: string
  active?: NodeId | null
  previous?: NodeId | null
  visited?: Partial<Record<NodeId, number>>
  verdict?: 'pass' | 'fail' | null
  memoryActive?: boolean
  selected?: NodeId | null
  onSelect?: (id: NodeId) => void
  compact?: boolean
  className?: string
  /** Hide the Reflect node (used only by the reflexion baseline) and its edges. */
  hideReflect?: boolean
}

export function AgentGraph({
  mode,
  active,
  previous,
  visited = {},
  verdict,
  memoryActive,
  selected,
  onSelect,
  compact,
  className,
  hideReflect,
}: AgentGraphProps) {
  const noMemory = mode ? NO_MEMORY_MODES.has(mode) : false
  const nodes = useMemo<Node<AgentNodeData>[]>(
    () =>
      (Object.keys(POS) as NodeId[]).filter((id) => !(hideReflect && id === 'reflect')).map((id) => {
        const dim = (id === 'reflect' && mode && mode !== 'reflexion') || (id === 'memory' && noMemory)
        const isActive = active === id || (id === 'memory' && memoryActive)
        return {
          id,
          type: 'agent',
          position: POS[id],
          draggable: false,
          data: {
            id,
            state: dim ? 'dim' : isActive ? 'active' : visited[id] ? 'visited' : 'idle',
            verdict: id === 'verify' && (active === 'verify' || previous === 'verify') ? verdict : null,
            count: visited[id],
            selected: selected === id,
            compact,
          },
        }
      }),
    [mode, active, previous, visited, verdict, memoryActive, selected, compact, noMemory, hideReflect],
  )
  const edges = useMemo<Edge[]>(
    () =>
      EDGES.filter(([, s, , t]) => !(hideReflect && (s === 'reflect' || t === 'reflect'))).map(([id, s, sh, t, th, label, dashed]) => {
        const hot = previous === s && active === t
        const hotMem = memoryActive && (id === 'memory-diagnose' || id === 'learn-memory') && (active === t || active === s)
        const dim = (noMemory && (s === 'memory' || t === 'memory')) || (mode && mode !== 'reflexion' && (s === 'reflect' || t === 'reflect'))
        const color = hot || hotMem ? 'var(--node-glow)' : 'var(--viz-axis)'
        return {
          id,
          source: s,
          sourceHandle: sh,
          target: t,
          targetHandle: th,
          type: 'smoothstep',
          animated: hot || !!hotMem,
          label: compact ? undefined : label || undefined,
          labelStyle: { fontSize: 10, fill: 'var(--viz-muted)' },
          labelBgStyle: { fill: 'var(--background)' },
          style: {
            stroke: color,
            strokeWidth: hot || hotMem ? 2.5 : 1.5,
            strokeDasharray: dashed ? '5 4' : undefined,
            opacity: dim ? 0.25 : 1,
          },
          markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 },
        }
      }),
    [active, previous, memoryActive, noMemory, mode, compact, hideReflect],
  )
  return (
    // On phones the graph keeps a readable minimum width and scrolls sideways inside its own box.
    <div className="w-full overflow-x-auto">
    <div className={cn('h-[400px] w-full min-w-[540px]', className)}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.08 }}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={!!onSelect}
        panOnDrag={false}
        zoomOnScroll={false}
        zoomOnPinch={false}
        zoomOnDoubleClick={false}
        preventScrolling={false}
        onNodeClick={(_, n) => onSelect?.(n.id as NodeId)}
        proOptions={{ hideAttribution: true }}
      >
        <Background gap={20} size={1} color="var(--viz-grid)" />
      </ReactFlow>
    </div>
    </div>
  )
}
