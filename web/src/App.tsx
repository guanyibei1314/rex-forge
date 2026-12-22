import React, { useEffect, useState } from 'react'
import { Box, CheckCircle2, Cpu, Flame, GitBranch, Layers, ShieldCheck } from 'lucide-react'
import { api } from './api/client'
import { CadViewer3D } from './components/CadViewer3D'
import { DecisionTree } from './components/DecisionTree'
import { SimLab } from './components/SimLab'
import { VVMatrix } from './components/VVMatrix'
import type { DecisionTreeData, IterationDetail } from './types'

type TabKey = 'cad' | 'vv' | 'tree' | 'sim'

export default function App() {
  const [tree, setTree] = useState<DecisionTreeData | null>(null)
  const [selectedIterId, setSelectedIterId] = useState<number>(1)
  const [detail, setDetail] = useState<IterationDetail | null>(null)
  const [tab, setTab] = useState<TabKey>('cad')
  const [error, setError] = useState<string>('')

  useEffect(() => {
    api
      .getDecisionTree()
      .then((data) => {
        setTree(data)
        if (data.nodes.length > 0) {
          setSelectedIterId(data.nodes[data.nodes.length - 1].id)
        }
      })
      .catch((e) => setError(String(e)))
  }, [])

  useEffect(() => {
    if (!tree || tree.nodes.length === 0) return
    api
      .getIterationDetail(selectedIterId)
      .then((d) => setDetail(d))
      .catch((e) => setError(String(e)))
  }, [selectedIterId, tree])

  const thrustN = detail?.cfd_nozzle?.thrust_cfd_n ?? detail?.propulsion_1d?.performance_1d?.thrust_1d_n
  const machDiamonds = detail?.cfd_nozzle?.mach_diamond_count
  const minFos = detail?.fea
    ? Math.min(
        detail.fea.structural.housing_fos,
        detail.fea.structural.injector_plate_fos,
        detail.fea.structural.bolted_flange_fos,
      )
    : null
  const throatTemp = detail?.fea?.thermal_12s?.peak_throat_temp_k
  const bomUsd = detail?.dfm?.total_bom_cost_usd

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Mission Control Header */}
      <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-slate-950/90 backdrop-blur">
        <div className="max-w-[1440px] mx-auto px-5 py-3.5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-sky-500 to-blue-700 flex items-center justify-center shadow-lg shadow-sky-500/20">
              <Flame className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-white">RexForge</h1>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-sky-500/15 border border-sky-500/30 text-sky-300">
                  REX 5kN ETHANOL / N₂O
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Autonomous 5-Agent Hardware Engineering &amp; V&amp;V Platform (build123d + OpenFOAM + CalculiX)
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {tree && tree.nodes.length > 0 && (
              <div className="flex items-center gap-2 bg-slate-900 px-3 py-1.5 rounded-lg border border-slate-800">
                <span className="text-xs text-slate-400">Iteration:</span>
                <select
                  value={selectedIterId}
                  onChange={(e) => setSelectedIterId(Number(e.target.value))}
                  className="bg-slate-950 text-sky-300 font-mono text-xs px-2 py-1 rounded border border-slate-700 outline-none"
                >
                  {tree.nodes.map((n) => (
                    <option key={n.id} value={n.id}>
                      Iter #{n.id} — {n.gate_stage} ({n.pass_pct}%)
                    </option>
                  ))}
                </select>
              </div>
            )}

            {detail && (
              <div
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-mono font-bold ${
                  detail.matrix.all_passed
                    ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                    : 'bg-amber-500/15 border-amber-500/40 text-amber-300'
                }`}
              >
                <CheckCircle2 className="w-4 h-4" />
                <span>
                  {detail.matrix.gate_stage} | {detail.matrix.counts.PASS ?? 0}/{detail.matrix.total_tests} PASS
                </span>
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-[1440px] mx-auto px-5 py-6 space-y-6">
        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
            {error}
          </div>
        )}

        {/* Telemetry KPI Strip */}
        {detail && (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <KpiCard label="CFD Sea-Level Thrust" value={thrustN ? `${thrustN.toFixed(0)} N` : '—'} sub="Target 5000 ± 250 N" />
            <KpiCard
              label="Mach Shock Diamonds"
              value={machDiamonds !== undefined ? `${machDiamonds} cells` : '—'}
              sub="OpenFOAM rhoCentralFoam"
            />
            <KpiCard
              label="Min Structural FoS"
              value={minFos !== null ? `${minFos.toFixed(2)}x` : '—'}
              sub="CalculiX 1.25x MEOP"
            />
            <KpiCard
              label="12s Throat Peak Temp"
              value={throatTemp ? `${throatTemp.toFixed(0)} K` : '—'}
              sub="Limit <= 920 K (Cu)"
            />
            <KpiCard
              label="Dry Assembly Mass"
              value={detail.cad_manifest ? `${detail.cad_manifest.total_mass_kg} kg` : '—'}
              sub="Limit <= 24 kg"
            />
            <KpiCard
              label="3-Axis CNC BOM Cost"
              value={bomUsd ? `$${bomUsd.toFixed(0)}` : '—'}
              sub="Budget <= $2,500"
            />
          </div>
        )}

        {/* Navigation Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-3">
          {(
            [
              { key: 'cad', label: '3D CAD Assembly & Exploded View', icon: Box },
              { key: 'sim', label: 'CFD / FEA / DFM Simulation Lab', icon: Cpu },
              { key: 'vv', label: 'Requirements & V&V Contract (32 Tests)', icon: ShieldCheck },
              { key: 'tree', label: 'Multi-Agent Decision Tree', icon: GitBranch },
            ] as const
          ).map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              onClick={() => setTab(key)}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold transition border ${
                tab === key
                  ? 'bg-sky-500/20 border-sky-400 text-sky-200'
                  : 'bg-slate-900/60 border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700'
              }`}
            >
              <Icon className="w-4 h-4" />
              {label}
            </button>
          ))}
        </div>

        {/* Active View */}
        {!detail ? (
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-12 text-center text-slate-400 text-sm">
            <Layers className="w-8 h-8 mx-auto mb-3 text-sky-400 animate-pulse" />
            Loading engineering ledger...
          </div>
        ) : (
          <>
            {tab === 'cad' && detail.cad_manifest && (
              <div className="space-y-5">
                <CadViewer3D
                  iterId={detail.iteration.id}
                  parts={detail.cad_manifest.parts}
                  streamlines={detail.cfd_injector?.streamlines_3d}
                />
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                    <div className="text-slate-400 mb-1">Iteration Summary</div>
                    <div className="text-slate-100 leading-relaxed">{detail.iteration.summary}</div>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 font-mono">
                    <div className="text-slate-400 font-sans mb-1">Key Envelope Dimensions</div>
                    <div>Length: {detail.cad_manifest.total_length_mm} mm</div>
                    <div>Flange Span: {detail.cad_manifest.max_diameter_mm} mm</div>
                    <div>Boolean Interference: {detail.cad_manifest.total_interference_mm3} mm³</div>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 font-mono">
                    <div className="text-slate-400 font-sans mb-1">Propulsion Operating Point</div>
                    <div>Pc: {detail.iteration.params.pc_mpa} MPa | O/F: {detail.iteration.params.of_ratio}</div>
                    <div>Throat Ø: {detail.iteration.params.throat_diameter_mm} mm | ε: {detail.iteration.params.expansion_ratio}</div>
                    <div>Liner: {detail.iteration.params.liner_material} ({detail.iteration.params.liner_chamber_wall_mm} mm)</div>
                  </div>
                </div>
              </div>
            )}

            {tab === 'sim' && <SimLab detail={detail} />}
            {tab === 'vv' && <VVMatrix matrix={detail.matrix} />}
            {tab === 'tree' && tree && (
              <DecisionTree tree={tree} selectedIterId={selectedIterId} onSelectIter={setSelectedIterId} />
            )}
          </>
        )}
      </main>
    </div>
  )
}

function KpiCard({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/65 px-3.5 py-3">
      <div className="text-[11px] text-slate-400">{label}</div>
      <div className="text-lg font-mono font-bold text-white mt-0.5">{value}</div>
      <div className="text-[10px] text-slate-500 mt-0.5">{sub}</div>
    </div>
  )
}
