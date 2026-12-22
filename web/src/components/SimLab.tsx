import React from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CheckCircle2, Flame, Gauge, Shield, Wrench, XCircle } from 'lucide-react'
import type { IterationDetail } from '../types'

interface Props {
  detail: IterationDetail
}

export const SimLab: React.FC<Props> = ({ detail }) => {
  const { cfd_nozzle, cfd_injector, fea, dfm, images } = detail

  const machChartData =
    cfd_nozzle?.centerline_profile.x_mm.map((x, i) => ({
      x_mm: x,
      mach: cfd_nozzle.centerline_profile.mach[i],
    })) || []

  const thermalChartData =
    fea?.thermal_12s.time_history.time_s.map((t, i) => ({
      time_s: t,
      throat_k: fea.thermal_12s.time_history.throat_k[i],
      oring_k: fea.thermal_12s.time_history.oring_k[i],
      housing_k: fea.thermal_12s.time_history.housing_k[i],
    })) || []

  return (
    <div className="space-y-6">
      {/* Row 1: OpenFOAM Supersonic Nozzle & Mach Diamonds */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Flame className="w-4 h-4 text-orange-400" />
            <h3 className="text-sm font-semibold text-slate-100">
              OpenFOAM rhoCentralFoam — Supersonic Nozzle Plume &amp; Mach Diamonds
            </h3>
          </div>
          {cfd_nozzle && (
            <div className="flex flex-wrap gap-3 text-xs font-mono">
              <span className="text-sky-300">F_CFD: {cfd_nozzle.thrust_cfd_n} N</span>
              <span className="text-amber-300">Exit Mach: {cfd_nozzle.exit_mach_cfd}</span>
              <span className="text-emerald-300">Pe/Pa: {cfd_nozzle.pe_pa_cfd}</span>
              <span className="text-rose-300 font-bold">Shock Diamonds: {cfd_nozzle.mach_diamond_count}</span>
            </div>
          )}
        </div>

        {images.mach_diamonds && (
          <img
            src={images.mach_diamonds}
            alt="OpenFOAM Mach Diamonds"
            className="w-full rounded-lg border border-slate-800"
          />
        )}

        {machChartData.length > 0 && (
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={machChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="x_mm" stroke="#94a3b8" fontSize={11} unit="mm" />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <ReferenceLine
                  x={cfd_nozzle?.centerline_profile.x_exit_mm}
                  stroke="#f59e0b"
                  strokeDasharray="4 4"
                  label={{ value: 'Nozzle Exit', fill: '#f59e0b', fontSize: 10 }}
                />
                <Line type="monotone" dataKey="mach" stroke="#38bdf8" dot={false} strokeWidth={2} name="Centerline Mach" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Row 2: OpenFOAM 3D Injector + CalculiX Structural FEA */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Gauge className="w-4 h-4 text-sky-400" />
              <h3 className="text-sm font-semibold text-slate-100">OpenFOAM simpleFoam — 7-Element Coaxial Injector</h3>
            </div>
            {cfd_injector && (
              <span className="text-xs font-mono text-sky-300">
                dP={cfd_injector.dp_pct_pc}% Pc | Maldist={cfd_injector.maldistribution_pct}%
              </span>
            )}
          </div>
          {images.injector_streamlines && (
            <img
              src={images.injector_streamlines}
              alt="Injector 3D Streamlines"
              className="w-full rounded-lg border border-slate-800"
            />
          )}
          {cfd_injector && (
            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={cfd_injector.element_flows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="element" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Bar dataKey="mdot_kg_s" fill="#38bdf8" radius={[4, 4, 0, 0]} name="Mass Flow (kg/s)" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Shield className="w-4 h-4 text-emerald-400" />
              <h3 className="text-sm font-semibold text-slate-100">CalculiX ccx — MEOP Structural FEA (1.25x Pc)</h3>
            </div>
            {fea && (
              <span className="text-xs font-mono text-emerald-300">
                Housing FoS {fea.structural.housing_fos} | Flange {fea.structural.bolted_flange_fos}
              </span>
            )}
          </div>
          {images.fea_stress_cutaway && (
            <img
              src={images.fea_stress_cutaway}
              alt="CalculiX Structural Stress Cutaway"
              className="w-full rounded-lg border border-slate-800"
            />
          )}
          {fea && (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs">
              <div className="rounded-lg bg-slate-950 p-2.5 border border-slate-800">
                <div className="text-slate-400">Housing Peak VM</div>
                <div className="font-mono text-sm text-slate-100">{fea.structural.peak_housing_vm_mpa} MPa</div>
                <div className="font-mono text-[11px] text-emerald-400">FoS = {fea.structural.housing_fos}</div>
              </div>
              <div className="rounded-lg bg-slate-950 p-2.5 border border-slate-800">
                <div className="text-slate-400">Injector Plate</div>
                <div className="font-mono text-sm text-slate-100">{fea.structural.injector_plate_vm_mpa} MPa</div>
                <div className="font-mono text-[11px] text-emerald-400">FoS = {fea.structural.injector_plate_fos}</div>
              </div>
              <div className="rounded-lg bg-slate-950 p-2.5 border border-slate-800">
                <div className="text-slate-400">Seal Deflection</div>
                <div className="font-mono text-sm text-slate-100">{fea.structural.max_seal_deflection_mm} mm</div>
                <div className="font-mono text-[11px] text-sky-400">Preload {fea.structural.bolt_preload_margin}x</div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Row 3: CalculiX 12s Transient Thermal FEA */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Flame className="w-4 h-4 text-rose-400" />
            <h3 className="text-sm font-semibold text-slate-100">
              CalculiX ccx — 12-Second Transient Heat-Sink Thermal FEA (Bartz Convective Flux)
            </h3>
          </div>
          {fea && (
            <div className="flex flex-wrap gap-3 text-xs font-mono">
              <span className="text-orange-300">Throat: {fea.thermal_12s.peak_throat_temp_k} K</span>
              <span className="text-amber-300">O-Ring: {fea.thermal_12s.peak_oring_temp_k} K</span>
              <span className="text-sky-300">Housing: {fea.thermal_12s.peak_housing_temp_k} K</span>
            </div>
          )}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 items-center">
          {images.fea_thermal_12s && (
            <img
              src={images.fea_thermal_12s}
              alt="12s Transient Thermal FEA"
              className="w-full rounded-lg border border-slate-800"
            />
          )}
          {thermalChartData.length > 0 && (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={thermalChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="time_s" stroke="#94a3b8" fontSize={11} unit="s" />
                  <YAxis stroke="#94a3b8" fontSize={11} unit="K" />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <ReferenceLine y={920} stroke="#ef4444" strokeDasharray="3 3" />
                  <ReferenceLine y={430} stroke="#60a5fa" strokeDasharray="3 3" />
                  <Line type="monotone" dataKey="throat_k" stroke="#f97316" strokeWidth={2} dot={false} name="Throat Wall (K)" />
                  <Line type="monotone" dataKey="oring_k" stroke="#eab308" strokeWidth={2} dot={false} name="O-Ring Groove (K)" />
                  <Line type="monotone" dataKey="housing_k" stroke="#38bdf8" strokeWidth={2} dot={false} name="Outer Housing (K)" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Row 4: Forge (5th Agent) Visual Inspection Studio Renders + 3-Axis CNC DFM & BOM */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Wrench className="w-4 h-4 text-emerald-400" />
            <h3 className="text-sm font-semibold text-slate-100">
              Forge (5th Agent) — Visual Inspection Renders, 3-Axis CNC DFM &amp; Prototype BOM
            </h3>
          </div>
          {dfm && (
            <span className="text-xs font-mono text-emerald-300">
              DFM {dfm.passed_count}/{dfm.total_checks} | Total Prototype BOM: ${dfm.total_bom_cost_usd.toFixed(2)}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {(['render_isometric', 'render_exploded', 'render_cutaway', 'render_injector_closeup'] as const).map(
            (key) =>
              images[key] && (
                <div key={key} className="rounded-lg border border-slate-800 overflow-hidden bg-slate-950">
                  <img src={images[key]} alt={key} className="w-full h-40 object-cover" />
                  <div className="px-2.5 py-1.5 text-[11px] font-mono text-slate-300">{key.replace('render_', '')}</div>
                </div>
              ),
          )}
        </div>

        {dfm && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="space-y-1.5">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                3-Axis CNC / Lathe DFM Rules
              </h4>
              {dfm.checks.map((c) => (
                <div
                  key={c.code}
                  className="flex items-start justify-between gap-2 rounded-lg bg-slate-950/70 border border-slate-800/80 px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-mono text-sky-400 mr-2">{c.code}</span>
                    <span className="text-slate-200">{c.name}</span>
                    <div className="text-[11px] text-slate-400 font-mono mt-0.5">{c.value}</div>
                  </div>
                  {c.passed ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                  ) : (
                    <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  )}
                </div>
              ))}
            </div>

            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                Itemized Prototype BOM &amp; CNC Shop Estimate
              </h4>
              <div className="overflow-x-auto rounded-lg border border-slate-800">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="bg-slate-950 text-left text-slate-400 border-b border-slate-800">
                      <th className="py-2 px-2.5">Component</th>
                      <th className="py-2 px-2">Mass</th>
                      <th className="py-2 px-2">CNC Hrs</th>
                      <th className="py-2 px-2.5 text-right">Subtotal</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70 font-mono">
                    {dfm.bom.map((b) => (
                      <tr key={b.part}>
                        <td className="py-1.5 px-2.5 font-sans text-slate-200">
                          <div>{b.part}</div>
                          <div className="text-[10px] text-slate-400">{b.material}</div>
                        </td>
                        <td className="py-1.5 px-2 text-slate-300">{b.finished_mass_kg} kg</td>
                        <td className="py-1.5 px-2 text-slate-300">{b.machining_hours} h</td>
                        <td className="py-1.5 px-2.5 text-right text-emerald-300">${b.subtotal_usd.toFixed(0)}</td>
                      </tr>
                    ))}
                    <tr className="bg-slate-950 font-bold">
                      <td colSpan={3} className="py-2 px-2.5 font-sans text-slate-100">
                        Total Prototype Cost (Budget &le; $2,500)
                      </td>
                      <td className="py-2 px-2.5 text-right text-sky-300">${dfm.total_bom_cost_usd.toFixed(2)}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
