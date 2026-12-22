export interface VVTestRow {
  test_id: string
  parent_req_id: string
  title: string
  domain: string
  owner_role: string
  required_for_gate: string
  threshold: string
  units: string
  status: 'PASS' | 'FAIL' | 'STALE' | 'NOT_RUN' | 'ERROR'
  raw_status: string
  measured_value: number | null
  margin_pct: number | null
  recorded_cad_hash: string
  current_cad_hash: string
  recorded_iteration_id: number | null
  recorded_by: string
  evidence_path: string
  notes: string
}

export interface RequirementRollup {
  id: string
  title: string
  description: string
  status: string
  total: number
  passed: number
  failed: number
  stale: number
  not_run: number
}

export interface VVMatrixData {
  iteration_id: number
  gate_stage: string
  cad_hash: string
  total_tests: number
  counts: Record<string, number>
  pass_pct: number
  all_passed: boolean
  requirements: RequirementRollup[]
  tests: VVTestRow[]
}

export interface AgentEvent {
  id: number
  iteration_id: number
  agent_role: string
  event_type: string
  summary: string
  details: Record<string, unknown>
  created_at: string
}

export interface DecisionTreeNode {
  id: number
  parent_id: number | null
  gate_stage: string
  cad_hash: string
  summary: string
  created_at: string
  params: Record<string, number | string>
  param_diff: Record<string, { old: number | string; new: number | string; delta: number | null }>
  counts: Record<string, number>
  pass_pct: number
  all_passed: boolean
  newly_passed: string[]
  regressed: string[]
  still_failing: string[]
  kpis: {
    thrust_cfd_n: number | null
    mach_diamonds: number | null
    min_fos: number | null
    throat_temp_k: number | null
    bom_cost_usd: number | null
  }
  events: AgentEvent[]
}

export interface DecisionTreeData {
  nodes: DecisionTreeNode[]
  edges: Array<{
    from: number
    to: number
    changed_params: string[]
    newly_passed_count: number
    regressed_count: number
  }>
}

export interface CadPartManifest {
  name: string
  display_name: string
  material: string
  valid: boolean
  volume_mm3: number
  mass_kg: number
  color: string
  explode_x_mm: number
  bbox_mm: number[][]
}

export interface IterationDetail {
  iteration: {
    id: number
    parent_iteration_id: number | null
    gate_stage: string
    cad_hash: string
    params: Record<string, number | string>
    param_diff: Record<string, { old: number | string; new: number | string; delta: number | null }>
    summary: string
    created_at: string
  }
  matrix: VVMatrixData
  events: AgentEvent[]
  cad_manifest: {
    cad_hash: string
    all_solids_valid: boolean
    total_mass_kg: number
    total_length_mm: number
    max_diameter_mm: number
    total_interference_mm3: number
    parts: CadPartManifest[]
  } | null
  propulsion_1d: Record<string, any> | null
  cfd_nozzle: {
    solver: string
    cell_count: number
    thrust_cfd_n: number
    exit_mach_cfd: number
    pe_pa_cfd: number
    mach_diamond_count: number
    mass_error_pct: number
    centerline_profile: {
      x_mm: number[]
      mach: number[]
      p_kpa: number[]
      x_exit_mm: number
      diamond_x_mm: number[]
      diamond_mach: number[]
    }
  } | null
  cfd_injector: {
    solver: string
    cell_count: number
    dp_cfd_mpa: number
    dp_pct_pc: number
    maldistribution_pct: number
    element_flows: Array<{ element: string; mdot_kg_s: number }>
    streamlines_3d: Array<{ points_mm: number[][]; speed_m_s: number[] }>
  } | null
  fea: {
    solver: string
    node_count: number
    element_count: number
    structural: Record<string, any>
    thermal_12s: {
      burn_time_s: number
      liner_material: string
      peak_throat_temp_k: number
      peak_housing_temp_k: number
      peak_oring_temp_k: number
      time_history: {
        time_s: number[]
        throat_k: number[]
        housing_k: number[]
        oring_k: number[]
      }
    }
  } | null
  dfm: {
    all_dfm_passed: boolean
    passed_count: number
    total_checks: number
    total_bom_cost_usd: number
    checks: Array<{
      code: string
      name: string
      passed: boolean
      value: string
      requirement: string
      recommendation: string
    }>
    bom: Array<{
      part: string
      material: string
      finished_mass_kg: number
      billet_mass_kg: number
      material_cost_usd: number
      machining_hours: number
      machining_cost_usd: number
      subtotal_usd: number
    }>
  } | null
  images: Record<string, string>
}
