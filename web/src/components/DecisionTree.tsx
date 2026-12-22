import React from 'react'
import { ArrowRight, CheckCircle2, GitBranch, TrendingDown, TrendingUp } from 'lucide-react'
import type { DecisionTreeData, DecisionTreeNode } from '../types'

interface Props {
  tree: DecisionTreeData
  selectedIterId: number
  onSelectIter: (id: number) => void
}

const ROLE_COLORS: Record<string, string> = {
  clara: 'bg-purple-500/20 text-purple-300 border-purple-500/40',
  andie: 'bg-sky-500/20 text-sky-300 border-sky-500/40',
  dave: 'bg-blue-500/20 text-blue-300 border-blue-500/40',
  vera: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  forge: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  system: 'bg-slate-700/40 text-slate-300 border-slate-600',
}

export const DecisionTree: React.FC<Props> = ({ tree, selectedIterId, onSelectIter }) => {
  const activeNode: DecisionTreeNode | undefined =
    tree.nodes.find((n) => n.id === selectedIterId) || tree.nodes[tree.nodes.length - 1]

  return (
    <div className="space-y-6">
      {/* Horizontal Decision Tree Graph */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <div className="flex items-center gap-2 mb-4">
          <GitBranch className="w-4 h-4 text-sky-400" />
          <h3 className="text-sm font-semibold text-slate-100">
            Autonomous Iteration Decision Tree (Fresh Context per Iteration)
          </h3>
        </div>
        <div className="flex items-stretch gap-3 overflow-x-auto pb-2">
          {tree.nodes.map((node, idx) => {
            const selected = node.id === selectedIterId
            return (
              <React.Fragment key={node.id}>
                <button
                  onClick={() => onSelectIter(node.id)}
                  className={`min-w-[235px] text-left rounded-xl p-4 border transition flex flex-col justify-between ${
                    selected
                      ? 'bg-sky-950/50 border-sky-400 ring-1 ring-sky-400/50'
                      : 'bg-slate-950/70 border-slate-800 hover:border-slate-700'
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="font-mono text-xs font-bold text-sky-300">ITER #{node.id}</span>
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          node.all_passed
                            ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                            : 'bg-amber-500/15 text-amber-300 border border-amber-500/30'
                        }`}
                      >
                        {node.gate_stage}
                      </span>
                    </div>
                    <p className="text-xs text-slate-300 line-clamp-2 mb-3">{node.summary}</p>
                  </div>

                  <div className="space-y-2">
                    <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                      <div
                        className={`h-full ${node.all_passed ? 'bg-emerald-400' : 'bg-sky-400'}`}
                        style={{ width: `${node.pass_pct}%` }}
                      />
                    </div>
                    <div className="flex items-center justify-between text-[11px] font-mono">
                      <span className="text-emerald-400">{node.counts.PASS ?? 0} PASS</span>
                      <span className="text-rose-400">{node.counts.FAIL ?? 0} FAIL</span>
                      <span className="text-slate-400">{node.pass_pct}%</span>
                    </div>
                    <div className="flex flex-wrap gap-1 pt-1">
                      {node.newly_passed.length > 0 && (
                        <span className="inline-flex items-center gap-0.5 text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300">
                          <TrendingUp className="w-3 h-3" /> +{node.newly_passed.length} fixed
                        </span>
                      )}
                      {node.regressed.length > 0 && (
                        <span className="inline-flex items-center gap-0.5 text-[10px] px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-300">
                          <TrendingDown className="w-3 h-3" /> -{node.regressed.length} regressed
                        </span>
                      )}
                    </div>
                  </div>
                </button>
                {idx < tree.nodes.length - 1 && (
                  <div className="flex items-center text-slate-600 shrink-0">
                    <ArrowRight className="w-5 h-5" />
                  </div>
                )}
              </React.Fragment>
            )
          })}
        </div>
      </div>

      {/* Selected Iteration Parameter Diff & 5-Agent Log */}
      {activeNode && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
            <h4 className="text-sm font-semibold text-slate-100 mb-3">
              Parameter Diff — Iteration #{activeNode.id}{' '}
              <span className="text-xs font-mono text-slate-400">({activeNode.cad_hash})</span>
            </h4>
            {Object.keys(activeNode.param_diff).length === 0 ? (
              <p className="text-xs text-slate-400">Initial V1 baseline design (no parent diff).</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-slate-400 border-b border-slate-800">
                      <th className="py-2 pr-3">Parameter</th>
                      <th className="py-2 px-2">Previous</th>
                      <th className="py-2 px-2">Updated</th>
                      <th className="py-2 pl-2 text-right">Delta</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70 font-mono">
                    {Object.entries(activeNode.param_diff).map(([k, d]) => (
                      <tr key={k}>
                        <td className="py-1.5 pr-3 text-slate-200">{k}</td>
                        <td className="py-1.5 px-2 text-slate-400">{String(d.old)}</td>
                        <td className="py-1.5 px-2 text-sky-300 font-semibold">{String(d.new)}</td>
                        <td className="py-1.5 pl-2 text-right text-amber-300">
                          {d.delta !== null ? (d.delta > 0 ? `+${d.delta}` : String(d.delta)) : 'changed'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
            <h4 className="text-sm font-semibold text-slate-100 mb-3">
              5-Agent Decision & Verification Log (Iter #{activeNode.id})
            </h4>
            <div className="space-y-2.5 max-h-[360px] overflow-y-auto pr-1">
              {activeNode.events.map((ev) => (
                <div key={ev.id} className="rounded-lg bg-slate-950/80 border border-slate-800/80 p-3">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <div className="flex items-center gap-2">
                      <span
                        className={`uppercase text-[10px] font-bold px-2 py-0.5 rounded border ${
                          ROLE_COLORS[ev.agent_role] || ROLE_COLORS.system
                        }`}
                      >
                        {ev.agent_role}
                      </span>
                      <span className="text-[11px] font-mono text-slate-400">{ev.event_type}</span>
                    </div>
                    {ev.event_type === 'GATE_TRANSITION' && <CheckCircle2 className="w-4 h-4 text-emerald-400" />}
                  </div>
                  <p className="text-xs text-slate-200 leading-relaxed">{ev.summary}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
