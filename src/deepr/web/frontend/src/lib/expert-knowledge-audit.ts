import type { ExpertLintReport, PlaybookStatus, ProceduralPlaybook } from '../types'

export function summarizeLintCounts(report: ExpertLintReport | null | undefined): {
  error: number
  warning: number
  info: number
  total: number
} {
  if (!report) {
    return { error: 0, warning: 0, info: 0, total: 0 }
  }
  const error = Number(report.counts_by_severity?.error ?? 0)
  const warning = Number(report.counts_by_severity?.warning ?? 0)
  const info = Number(report.counts_by_severity?.info ?? 0)
  return { error, warning, info, total: error + warning + info }
}

export function filterPlaybooksByStatus(
  playbooks: readonly ProceduralPlaybook[],
  status: PlaybookStatus | 'all',
): ProceduralPlaybook[] {
  if (status === 'all') {
    return [...playbooks]
  }
  return playbooks.filter((item) => item.status === status)
}

export function validateIsoCutoff(value: string): string | null {
  const trimmed = value.trim()
  if (!trimmed) {
    return 'Enter an ISO 8601 timestamp (for example 2026-12-15T00:00:00Z).'
  }
  const parsed = Date.parse(trimmed)
  if (Number.isNaN(parsed)) {
    return 'Cutoff must be a valid ISO 8601 timestamp.'
  }
  return null
}

export function validateIsoCutoffRange(fromValue: string, toValue: string): string | null {
  const fromErr = validateIsoCutoff(fromValue)
  if (fromErr) return `Start cutoff: ${fromErr}`
  const toErr = validateIsoCutoff(toValue)
  if (toErr) return `End cutoff: ${toErr}`
  if (Date.parse(fromValue.trim()) >= Date.parse(toValue.trim())) {
    return 'Start cutoff must be strictly earlier than end cutoff.'
  }
  return null
}
