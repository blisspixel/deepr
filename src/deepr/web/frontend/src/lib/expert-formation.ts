export type ExpertFormation = {
  status: 'running' | 'research_complete' | 'incomplete' | 'interrupted'
  stage: string
  progress: string
  updated_at: string
  model_calls: number
  limitations: string[]
  failure_category?: string
  prior_brief_intact?: boolean
  coverage?: {
    retained_sources: number
    selected_sources: number
    studied_sources: number
    cited_sources: number
    cross_source_findings_count: number
    zero_cross_source_note?: string
  }
  resume_plan?: {
    eligible: boolean
    reusable_chunks: number
    missing_chunks: string[]
    reason_if_ineligible: string
  }
}

export function parseExpertFormation(value: unknown): ExpertFormation {
  if (!value || typeof value !== 'object') throw new Error('Invalid formation record.')
  const record = value as Record<string, unknown>
  const statuses = ['running', 'research_complete', 'incomplete', 'interrupted']
  if (record.schema_version !== 'deepr-formation-v1' || !statuses.includes(String(record.status)) ||
      typeof record.stage !== 'string' || typeof record.progress !== 'string' || typeof record.updated_at !== 'string' ||
      typeof record.model_calls !== 'number' || !Number.isInteger(record.model_calls) || record.model_calls < 0) {
    throw new Error('Invalid formation record.')
  }
  const limitations = record.limitations ?? []
  if (!Array.isArray(limitations) || limitations.some(item => typeof item !== 'string')) throw new Error('Invalid formation limitations.')
  return {
    status: record.status as ExpertFormation['status'],
    stage: record.stage,
    progress: record.progress,
    updated_at: record.updated_at,
    model_calls: record.model_calls,
    limitations,
    ...(typeof record.failure_category === 'string' && { failure_category: record.failure_category }),
    ...(typeof record.prior_brief_intact === 'boolean' && { prior_brief_intact: record.prior_brief_intact }),
    ...(record.coverage && typeof record.coverage === 'object'
      ? { coverage: record.coverage as ExpertFormation['coverage'] }
      : {}),
    ...(record.resume_plan && typeof record.resume_plan === 'object'
      ? { resume_plan: record.resume_plan as ExpertFormation['resume_plan'] }
      : {}),
  }
}
