import React, { useState } from 'react'
import { CheckCircle2, Clock, Lock, ShieldAlert, XCircle } from 'lucide-react'
import type { VVMatrixData } from '../types'

interface Props {
  matrix: VVMatrixData
}

const STATUS_STYLE: Record<string, string> = {
  PASS: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  FAIL: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
  STALE: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
  NOT_RUN: 'bg-slate-700/40 text-slate-400 border-slate-600',
  ERROR: 'bg-red-600/20 text-red-300 border-red-500/40',
}

export const VVMatrix: React.FC<Props> = ({ matrix }) => {
  const [filterReq, setFilterReq] = useState<string>('ALL')
  const [filterStatus, setFilterStatus] = useState<string>('ALL')

  const filtered = matrix.tests.filter((t) => {
    if (filterReq !== 'ALL' && t.parent_req_id !== filterReq) return false
    if (filterStatus !== 'ALL' && t.status !== filterStatus) return false
    return true
  })

  return (
    <div className="space-y-5">
      {/* 5 Top-Level Requirements Rollup Cards */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
        {matrix.requirements.map((req) => {
          const active = filterReq === req.id
          return (
            <button
              key={req.id}
              onClick={() => setFilterReq(active ? 'ALL' : req.id)}
              className={`text-left rounded-xl p-3.5 border transition ${
                active
                  ? 'bg-sky-950/60 border-sky-400'
                  : 'bg-slate-900/60 border-slate-800 hover:border-slate-700'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="font-mono text-[11px] font-bold text-sky-400">{req.id}</span>
                <span
                  className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${
                    req.status === 'PASS'
                      ? 'bg-emerald-500/20 text-emerald-300'
                      : 'bg-rose-500/20 text-rose-300'
                  }`}
                >
                  {req.passed}/{req.total}
                </span>
              </div>
              <div className="text-xs font-semibold text-slate-100 line-clamp-2">{req.title}</div>
            </button>
          )
        })}
      </div>

      {/* Anti-Stale CAD Hash Banner + Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/70 px-4 py-3">
        <div className="flex items-center gap-2 text-xs text-slate-300">
          <Lock className="w-4 h-4 text-emerald-400" />
          <span>Anti-Stale V&amp;V Contract Lock:</span>
          <code className="px-2 py-0.5 rounded bg-slate-950 border border-slate-700 text-sky-300 font-mono">
            cad_hash = {matrix.cad_hash}
          </code>
          <span className="text-slate-400 hidden sm:inline">
            (Outdated CAD tests auto-invalidated as STALE)
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          {['ALL', 'PASS', 'FAIL', 'STALE', 'NOT_RUN'].map((st) => (
            <button
              key={st}
              onClick={() => setFilterStatus(st)}
              className={`px-2.5 py-1 rounded-md text-xs font-mono border transition ${
                filterStatus === st
                  ? 'bg-sky-500/20 border-sky-400 text-sky-200'
                  : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {/* 32-Item Verification Table */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-slate-900 text-left text-slate-400 border-b border-slate-800">
                <th className="py-2.5 px-3">Test ID</th>
                <th className="py-2.5 px-3">Requirement</th>
                <th className="py-2.5 px-3">Owner</th>
                <th className="py-2.5 px-3">Gate</th>
                <th className="py-2.5 px-3">Measured</th>
                <th className="py-2.5 px-3">Contract Threshold</th>
                <th className="py-2.5 px-3">Margin</th>
                <th className="py-2.5 px-3">CAD Hash</th>
                <th className="py-2.5 px-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {filtered.map((t) => {
                const hashMatch = t.recorded_cad_hash === t.current_cad_hash && t.recorded_cad_hash !== ''
                return (
                  <tr key={t.test_id} className="hover:bg-slate-800/30">
                    <td className="py-2 px-3 font-mono font-semibold text-sky-300">{t.test_id}</td>
                    <td className="py-2 px-3">
                      <div className="font-medium text-slate-100">{t.title}</div>
                      {t.notes && <div className="text-[11px] text-slate-400 mt-0.5 line-clamp-1">{t.notes}</div>}
                    </td>
                    <td className="py-2 px-3 font-mono uppercase text-[11px] text-slate-300">{t.owner_role}</td>
                    <td className="py-2 px-3 font-mono text-[11px] text-slate-400">{t.required_for_gate}</td>
                    <td className="py-2 px-3 font-mono text-slate-100">
                      {t.measured_value !== null
                        ? t.threshold === 'true' || t.threshold === 'false'
                          ? t.measured_value >= 0.5
                            ? 'TRUE'
                            : 'FALSE'
                          : `${t.measured_value} ${t.units}`
                        : '—'}
                    </td>
                    <td className="py-2 px-3 font-mono text-slate-400">{t.threshold}</td>
                    <td className="py-2 px-3 font-mono">
                      {t.margin_pct !== null ? (
                        <span className={t.margin_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                          {t.margin_pct >= 0 ? `+${t.margin_pct}%` : `${t.margin_pct}%`}
                        </span>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="py-2 px-3 font-mono text-[11px]">
                      <span className={hashMatch ? 'text-emerald-400' : 'text-amber-400'}>
                        {t.recorded_cad_hash ? t.recorded_cad_hash.slice(0, 8) : 'none'}
                      </span>
                    </td>
                    <td className="py-2 px-3">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border text-[11px] font-bold ${
                          STATUS_STYLE[t.status]
                        }`}
                      >
                        {t.status === 'PASS' && <CheckCircle2 className="w-3 h-3" />}
                        {t.status === 'FAIL' && <XCircle className="w-3 h-3" />}
                        {t.status === 'STALE' && <ShieldAlert className="w-3 h-3" />}
                        {t.status === 'NOT_RUN' && <Clock className="w-3 h-3" />}
                        {t.status}
                      </span>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
