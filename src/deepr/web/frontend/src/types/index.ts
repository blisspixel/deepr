export interface Job {
  id: string
  prompt: string
  model: string
  status: 'queued' | 'processing' | 'completed' | 'failed' | 'cancelled'
  priority: number
  enable_web_search?: boolean
  file_ids?: string[]
  cost: number
  tokens_used: number
  submitted_at: string
  started_at?: string
  completed_at?: string
  provider_job_id?: string
  last_error?: string
  metadata?: Record<string, unknown>
  result?: string
  has_trace?: boolean
}

export interface Result {
  id: string
  job_id: string
  prompt: string
  model: string
  title?: string
  content: string
  citations?: Citation[]
  citations_count: number
  metadata?: Record<string, any>
  completed_at: string
  created_at: string
  cost: number
  enable_web_search: boolean
  tags?: string[]
  has_trace?: boolean
}

export interface Citation {
  url?: string
  title: string
  snippet?: string
  start_index?: number
  end_index?: number
}

export interface CostEstimate {
  expected_cost: number
  min_cost: number
  max_cost: number
}

export interface CostSummary {
  settled: {
    daily: number
    weekly: number
    monthly: number
    total: number
  }
  active_holds: number
  unresolved_holds: number
  unresolved_exposure: number
  exposure: {
    daily: number
    weekly: number
    monthly: number
  }
  effective_caps: {
    per_job: number
    daily: number
    weekly: number
    monthly: number
  }
  calendar_cap_periods: Array<'daily' | 'weekly' | 'monthly'>
  remaining: {
    daily: number
    weekly: number
    monthly: number
  }
  daily: number
  weekly: number
  daily_limit: number
  weekly_limit: number
  monthly: number
  monthly_limit: number
  daily_exposure: number
  weekly_exposure: number
  monthly_exposure: number
  budget_monthly_limit: number
  authority_mode: 'spend_wallet' | 'provider_verified'
  spend_wallet_id: string
  spend_wallet_authorized: number
  spend_wallet_spent: number
  spend_wallet_reserved: number
  spend_wallet_available: number
  spend_wallet_protection: 'local_only' | 'provider_verified'
  provider_hard_boundary_verified: boolean
  provider_prepaid_verified: boolean
  effective_per_job_limit: number
  effective_daily_limit: number
  effective_weekly_limit: number
  effective_monthly_limit: number
  paid_api_frozen: boolean
  freeze_reason: string
  over_budget: boolean
  authority_exhausted: boolean
  total: number
  per_job_limit: number
  avg_cost_per_job: number
  completed_jobs: number
  total_jobs: number
}

export interface CostIntegrity {
  days: number
  matched_spend: number
  orphaned_spend: number
  matched_events: number
  orphaned_events: number
}

export interface CostTrend {
  date: string
  cost: number
  cumulative: number
}

export interface Config {
  provider: string
  default_model: string
  default_priority: number
  enable_web_search: boolean
  storage: string
  queue: string
  has_api_key: boolean
  daily_limit: number
  monthly_limit: number
  demo_mode_enabled?: boolean
  provider_keys?: Record<string, boolean>
}

export interface SystemStatus {
  healthy: boolean
  version: string
  provider: string
  queue: {
    type: string
    stats: {
      pending: number
      in_progress: number
      completed: number
      failed: number
    }
  }
  spending: CostSummary
}

export interface JobSubmitRequest {
  prompt: string
  allow_metered_api: boolean
  confirm_metered_cost: boolean
  model?: string
  mode?: string
  priority?: number
  enable_web_search?: boolean
  file_ids?: string[]
  config?: Record<string, any>
}

export interface ApiError {
  error: string
  message?: string
}

export type ResearchMode = 'research' | 'check' | 'learn' | 'team' | 'docs'

export interface Expert {
  name: string
  description: string
  domain?: string
  document_count: number
  finding_count: number
  gap_count: number
  total_cost: number
  last_active: string
  created_at: string
  portrait_url?: string | null
  roster_tier?: 'standard' | 'flagship'
  roster_ready?: boolean
  roster_missing?: string[]
  /**
   * The expert's own account of itself, from `self.json`.
   *
   * Optional because most of the fleet has never been profiled, and a roster
   * has to render an expert that has not yet decided what it thinks. The
   * counters above describe any document store; these are what let a reader
   * tell one expert from another.
   */
  chosen_name?: string
  standpoint?: string
  glad_to_be_asked_about?: string[]
  preferred_lens?: string
  position_count?: number
  falsifiable_count?: number
  mind_changes?: number
  studied_findings?: number
  grounded_findings?: number
  source_count?: number
}

export type ExpertLoopRunStatus = 'pending' | 'running' | 'waiting' | 'completed' | 'failed' | 'cancelled'

export interface ExpertLoopRun {
  schema_version: number
  run_id: string
  expert_name: string
  loop_type: string
  goal: string
  trigger: string
  status: ExpertLoopRunStatus
  started_at: string
  updated_at: string
  finished_at?: string | null
  iteration_count: number
  max_iterations?: number | null
  state_artifact_path: string
  budget_limit?: number | null
  budget_spent: number
  capacity_source: string
  backend_profile_id: string
  trace_id: string
  queue_id: string
  job_id: string
  approval_id: string
  input_refs: string[]
  output_refs: string[]
  knowledge_change_refs: string[]
  verifier_id: string
  verifier_version: string
  verifier_outcome: string
  verifier_score?: number | null
  verifier_threshold?: number | null
  verifier_evidence_refs: string[]
  accepted_changes: number
  rejected_changes: number
  acceptance_rate: number
  cost_per_accepted_change: number
  stop_reason?: string | null
  failure_reason: string
  next_action: Record<string, unknown>
}

export interface ExpertDashboardTelemetry {
  freshness: {
    is_stale: boolean
    status: string
    age_days?: number | null
    threshold_days?: number | null
    days_until_stale?: number | null
    domain_velocity: string
    urgency: string
    urgency_score: number
    estimated_refresh_cost: number
    last_refresh?: string | null
    knowledge_cutoff?: string | null
    message?: string | null
    action_required?: string | null
    refresh_command?: string | null
  }
  gaps: {
    total: number
    open: number
    closed: number
    opened_last_7_days: number
    closed_last_7_days: number
    opened_last_30_days: number
    closed_last_30_days: number
    net_open_delta_30_days: number
    top_open: {
      id: string
      topic: string
      priority: number
      ev_cost_ratio: number
      times_asked: number
      identified_at?: string | null
    }[]
  }
  contested_claims: {
    open_count: number
    manifest_claim_count: number
    belief_count: number
    contradiction_edge_count: number
    sample: {
      id: string
      domain: string
      updated_at?: string | null
      contradiction_count: number
    }[]
  }
}

export interface ExpertLoopAdmissionContract {
  loop_type: string
  status: 'admitted' | 'supervised'
  admitted: boolean
  repeat_demand: boolean
  automated_verification: boolean
  explicit_budget_capacity: boolean
  failure_diagnosis_state: boolean
  missing_requirements: string[]
  verifier: string
  notes: string
}

export interface ExpertLoopStatusRollup {
  expert_name: string
  count: number
  window: { limit: number; summarized_runs: number }
  latest_run: ExpertLoopRun | null
  last_sync_result: ExpertLoopRun | null
  last_failure: ExpertLoopRun | null
  next_scheduled_action: ExpertLoopRun | null
  latest_capacity_source: string
  status_counts: Record<ExpertLoopRunStatus, number>
  loop_type_counts: Record<string, number>
  stop_reason_counts: Record<string, number>
  capacity_source_counts: Record<string, number>
  budget_spent_total: number
  accepted_changes_total: number
  rejected_changes_total: number
  acceptance_rate: number
  cost_per_accepted_change: number
  verifier_failure_count: number
  admission_contracts: Record<string, ExpertLoopAdmissionContract>
  expert_state: ExpertDashboardTelemetry
  runs: ExpertLoopRun[]
}

export interface ExpertChat {
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  id?: string
  session_id?: string
  cost?: number
  tool_calls?: { tool: string; query: string }[]
  follow_ups?: string[]
  confidence?: number
  error?: boolean
}

export interface ConversationSummary {
  session_id: string
  started_at: string
  message_count: number
  preview: string
  cost: number
}

export interface KnowledgeGap {
  id: string
  topic: string
  description: string
  priority: 'high' | 'medium' | 'low'
  created_at: string
}

export interface TraceSpan {
  id: string
  name: string
  parent_id?: string
  start_time: number
  end_time: number
  duration_ms: number
  status: 'completed' | 'failed' | 'running'
  cost: number
  tokens: number
  model?: string
  metadata?: Record<string, unknown>
  children?: TraceSpan[]
}

export interface TraceData {
  job_id: string
  root_span: TraceSpan
  total_duration_ms: number
  total_cost: number
  total_tokens: number
}

export interface TemporalFinding {
  timestamp: number
  type: 'fact' | 'hypothesis' | 'contradiction'
  content: string
  confidence: number
  confidence_change?: 'up' | 'down'
}

export interface ActivityItem {
  id: string
  type: 'job_completed' | 'job_started' | 'job_failed' | 'cost_warning' | 'expert_learned'
  message: string
  timestamp: string
  metadata?: Record<string, unknown>
}

export interface CostBreakdown {
  model: string
  cost: number
  count: number
  tokens: number
  avg_cost: number
}

export interface CostAnomaly {
  date: string
  amount: number
  expected: number
  deviation: number
  message: string
}

// Benchmark types

export interface BenchmarkFile {
  filename: string
  timestamp: string
  tier_count: number
  model_count: number
  total_cost: number
}

export interface BenchmarkRanking {
  model_key: string
  avg_quality: number
  avg_latency_ms: number
  total_cost: number
  cost_per_quality: number
  scores_by_type: Record<string, number>
  num_evals: number
  errors: number
  tier: string
}

export interface BenchmarkResultEntry {
  model: string
  tier: string
  task_type: string
  difficulty: string
  quality: number
  judge_score: number
  reference_score: number
  citation_score: number
  citation_count: number
  report_length: number
  latency_ms: number
  error: string
}

export interface BenchmarkResult {
  timestamp: string
  total_cost: number
  rankings: BenchmarkRanking[]
  results: BenchmarkResultEntry[]
}

export interface RoutingPreferences {
  generated_at: string
  model_count: number
  task_preferences: Record<string, {
    best_quality: string
    best_quality_score: number
    best_value: string
    best_value_score: number
  }>
  overall_ranking: string[]
}

export interface RegistryModel {
  model_key: string
  provider: string
  model: string
  cost_per_query: number
  input_cost_per_1m: number
  output_cost_per_1m: number
  latency_ms: number
  context_window: number
  specializations: string[]
  strengths: string[]
  weaknesses: string[]
  deprecated: boolean
  selection_blocked?: boolean
  access_state?: 'unrestricted' | 'legacy_access_only'
  access_note?: string
  successor?: string | null
}

// Contract types (canonical expert system types)

export type TrustClass = 'primary' | 'secondary' | 'tertiary' | 'self_generated'

export type SupportClass = 'supported' | 'partially_supported' | 'unsupported' | 'uncertain'

export interface Source {
  id: string
  url?: string
  title: string
  trust_class: TrustClass
  content_hash: string
  extraction_method: string
  retrieved_at: string
  support_class?: SupportClass
}

export interface Claim {
  id: string
  statement: string
  domain: string
  confidence: number
  sources: Source[]
  created_at: string
  updated_at: string
  contradicts: string[]
  supersedes?: string
  tags: string[]
}

export type DecisionType =
  | 'routing'
  | 'stop'
  | 'pivot'
  | 'budget'
  | 'belief_revision'
  | 'gap_fill'
  | 'conflict_resolution'
  | 'source_selection'

export interface DecisionRecord {
  id: string
  decision_type: DecisionType
  title: string
  rationale: string
  confidence: number
  alternatives: string[]
  evidence_refs: string[]
  cost_impact: number
  timestamp: string
  context: Record<string, unknown>
}

export interface ScoredGap {
  id: string
  topic: string
  questions: string[]
  priority: number
  estimated_cost: number
  expected_value: number
  ev_cost_ratio: number
  times_asked: number
  identified_at: string
  filled: boolean
  filled_at?: string
  filled_by_job?: string
}

export interface ExpertHistoryEvent {
  id: string
  type: string
  description: string
  timestamp: string
  cost?: number
}

export interface ExpertManifest {
  expert_name: string
  domain: string
  claims: Claim[]
  gaps: ScoredGap[]
  decisions: DecisionRecord[]
  policies: Record<string, unknown>
  generated_at: string
  claim_count: number
  open_gap_count: number
  avg_confidence: number
}

export interface SourceValidation {
  source_id: string
  claim_id: string
  support_class: SupportClass
  explanation: string
  validated_at: string
}

export interface ConsensusResult {
  query: string
  provider_responses: { provider: string; model: string; answer: string; cost: number }[]
  agreement_score: number
  consensus_answer: string
  confidence: number
  total_cost: number
  decision_record?: DecisionRecord
}

export interface Skill {
  name: string
  description: string
  version: string
  tools: number
  tier: 'built-in' | 'global' | 'expert-local'
  domains: string[]
  installed: boolean
}

// Agentic chat types

export type ChatMode = 'ask' | 'research' | 'advise' | 'focus'

export interface ChatCommandDef {
  name: string
  aliases: string[]
  description: string
  category: 'Mode' | 'Session' | 'Reasoning' | 'Control' | 'Management' | 'Utility'
  args: string
}

export interface CommandResult {
  success: boolean
  output: string
  clear_chat?: boolean
  end_session?: boolean
  mode?: ChatMode
  export_content?: string
  data?: Record<string, unknown>
}

export interface ThoughtItem {
  type: string
  text: string
  confidence: number | null
  phase: string | null
  timestamp: string
}

export interface PlanStep {
  id: number
  title: string
  query?: string
  depends_on?: number[]
  status: 'pending' | 'running' | 'done' | 'failed'
  result?: string
}

export interface ConfirmRequest {
  request_id: string
  tool_name: string
  query: string
  estimated_cost: number
  budget_remaining: number
}

export interface MemoryContext {
  conversations: number
  domains: { name: string; confidence: number }[]
  gaps: number
}

export interface CouncilResult {
  query: string
  perspectives: ExpertPerspective[]
  synthesis: string
  agreements: string[]
  disagreements: string[]
  total_cost: number
}

export interface ExpertPerspective {
  expert_name: string
  domain: string
  response: string
  confidence: number
  cost: number
}

export interface ExpertLintFinding {
  code: string
  severity: 'error' | 'warning' | 'info'
  target_kind: string
  target_id: string
  message: string
  proposed_action: string
  details?: Record<string, unknown>
}

export interface ExpertLintDiffItem {
  code: string
  target_kind: string
  target_id: string
  proposed_action: string
  requires_review: boolean
}

export interface ExpertLintReport {
  schema_version: string
  kind: string
  expert_name: string
  ok: boolean
  cost_usd: number
  writes_canonical_state: boolean
  summary: Record<string, number>
  counts_by_code: Record<string, number>
  counts_by_severity: { error: number; warning: number; info: number }
  findings: ExpertLintFinding[]
  proposed_diff_pack: ExpertLintDiffItem[]
}

export type PlaybookStatus = 'draft' | 'reviewed' | 'deprecated'

export interface PlaybookRevisionEvent {
  event_type: string
  at: string
  from_status: string | null
  to_status: string
  note: string
}

export interface ProceduralPlaybook {
  playbook_id: string
  title: string
  applicability: string
  required_inputs: string[]
  steps: string[]
  counterexamples: string[]
  source_refs: string[]
  status: PlaybookStatus
  created_at: string
  updated_at: string
  review_note: string
  deprecation_reason: string
  revision_history: PlaybookRevisionEvent[]
}

export interface ExpertPlaybooksResponse {
  schema_version: string
  kind: string
  expert_name: string
  contract: {
    executes_code: boolean
    self_modifying: boolean
    review_gated: boolean
    cost_usd: number
  }
  counts: { draft: number; reviewed: number; deprecated: number }
  playbooks: ProceduralPlaybook[]
}

export interface HistoricalEndpointState {
  belief_id: string
  claim: string | null
  confidence: number | null
  effective_confidence?: number | null
  trust_class?: string | null
  trust_ceiling?: number | null
  independent_source_count?: number
  status: string
  history_status: string
  last_observed_at: string | null
  evidence_refs: string[]
  disclosure?: string
}

export interface HistoricalEdgeRow {
  edge_type: string
  source_belief_id: string
  target_belief_id: string
  status: string
  source: HistoricalEndpointState
  target: HistoricalEndpointState
  provenance: string[]
  temporal_contexts: Record<string, string>[]
}

export interface ExpertHistoryPackResponse {
  packet_boundary: string
  expert_name: string
  cost_usd: number
  writes_canonical_state: boolean
  window_truncated: boolean
  filters: {
    observed_until: string
    valid_at: string
    observed_since: string
    edge_type: string
    belief_ref: string
    limit: number
  }
  total_edges: number
  returned_edges: number
  edges: HistoricalEdgeRow[]
  positions?: Record<string, unknown>[]
}

export interface ExpertHistoryDiffResponse {
  schema_version: string
  kind: string
  packet_boundary: string
  expert_name: string
  from_as_of: string
  to_as_of: string
  cost_usd: number
  writes_canonical_state: boolean
  window_truncated: boolean
  beliefs: {
    added: HistoricalEndpointState[]
    revised: {
      belief_id: string
      before: HistoricalEndpointState
      after: HistoricalEndpointState
      claim_changed: boolean
      confidence_delta: number | null
      added_evidence_refs: string[]
    }[]
    archived: { belief_id: string; before: HistoricalEndpointState; after: HistoricalEndpointState }[]
    restored: { belief_id: string; before: HistoricalEndpointState; after: HistoricalEndpointState }[]
    unchanged_count: number
  }
  edges: {
    added: HistoricalEdgeRow[]
    removed: HistoricalEdgeRow[]
    unchanged_count: number
  }
  summary: {
    beliefs_added: number
    beliefs_revised: number
    beliefs_archived: number
    beliefs_restored: number
    /** Created and withdrawn inside the window; absent from older servers. */
    beliefs_added_then_archived?: number
    beliefs_unchanged: number
    edges_added: number
    edges_removed: number
    edges_unchanged: number
    positions_added?: number
    positions_revised?: number
    positions_removed?: number
  }
}

export interface CampaignLaneReceipt {
  expert_id: string
  wave: number
  role: string
  status: string
  stage: string
  publication_eligible: boolean
  independently_reviewed: boolean
  corpus_at_study: { source_count: number; cited_source_count: number }
  corpus_current: { active_source_count: number; distinct_origins: number; drifted_since_study: boolean }
  coverage: { findings: number; grounded_findings: number; cross_source_findings: number; failed_anchors: number }
  advisory_citation_check: {
    checked_pairs: number
    supported_count: number
    unsupported_count: number
    unverified_count: number
  }
  cost_usd: number
  updated_at: string
  authored_notes_preserved: boolean
  artifact_refs: string[]
  state_errors: string[]
  diagnostic_note: string
}

export interface CampaignReceipt {
  schema_version: string
  campaign_id: string
  title: string
  read_only: boolean
  launches_workers: boolean
  cost_usd: number
  declared_lanes: number
  returned_lanes: number
  counts_by_status: Record<string, number>
  waves: Record<string, { declared: number; completed: number; incomplete_or_missing: number; stale: number }>
  lanes: CampaignLaneReceipt[]
}

export interface ExpertIdentityStage {
  schema_version: string
  expert_name: string
  filed_id: string
  domain: string
  read_only: boolean
  status: string
  research_foundation_ready: boolean
  chosen_name: string
  appearance: string
  voice: string
  standpoint: string
  limitations: string[]
  tkg_status: string
  tkg_belief_count: number
  portrait_brief_status: string
  portrait_status: string
  milestone_eligible: boolean
  milestone_state: string
  milestone_reason: string
  milestone_id: string
  reflection_count: number
  cost_preview: {
    estimated_usd: number
    model_calls: number
    scope: string
    local_only: boolean
  }
  note: string
  next_commands: string[]
}

export interface ExpertPortraitReadiness {
  schema_version: string
  expert_name: string
  read_only: boolean
  cost_usd: number
  generation_executed: boolean
  card_status: string
  current_card_hash: string
  appearance: string
  portrait_brief: Record<string, unknown> | null
  backend: string
  backend_status: string
  cost_scope: string
  model_id: string
  manifest_sha256: string
  blocked_reason: string
  image_status: string
  image: {
    sha256: string
    bytes: number
    width: number
    height: number
  }
  bound_card_hash: string
  card_updated_since_render: boolean
  receipt: Record<string, unknown> | null
  next_commands: string[]
}

export interface ExpertMemoryLifecycleStatus {
  schema_version: string
  kind: string
  expert_name: string
  read_only: boolean
  cost_usd: number
  writes_canonical_state: boolean
  retained_corpus: {
    status: string
    source_count: number
    verified_bytes: number
    missing_hashes: string[]
    duplicate_origins: number
  }
  study_coverage: {
    status: string
    finding_count: number
    grounded_finding_count: number
    study_started_at: string
  }
  draft_brief: {
    status: string
    position_count: number
    study_binding: string
  }
  evidence_graph: {
    is_canonical_tkg: boolean
    status: string
    node_count: number
    edge_count: number
    note: string
  }
  position_history: {
    status: string
    version_count: number
  }
  canonical_tkg: {
    is_canonical_tkg: boolean
    status: string
    populated: boolean
    active_beliefs: number
    archived_beliefs: number
    typed_edges: number
    event_count: number
    mutation_audit_count: number
    disclosure: string
  }
  unresolved_gaps_and_dissent: {
    open_gap_count: number
    dissenting_position_count: number
  }
  derived_wiki: {
    is_canonical_authority: boolean
    status: string
    index_path: string
    authored_notes_preserved: boolean
    authored_notes_sha256: string
  }
}
