import type { DecisionTreeData, IterationDetail } from '../types'

async function fetchJson<T>(url: string): Promise<T> {
  const res = await fetch(url)
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} fetching ${url}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  getDecisionTree: () => fetchJson<DecisionTreeData>('/api/decision-tree'),
  getIterationDetail: (iterId: number) => fetchJson<IterationDetail>(`/api/iterations/${iterId}/detail`),
}
