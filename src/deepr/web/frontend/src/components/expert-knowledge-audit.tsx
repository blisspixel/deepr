import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  AlertTriangle,
  BookOpen,
  CheckCircle,
  Clock,
  GitCompare,
  Info,
  Loader2,
  ShieldCheck,
} from 'lucide-react'
import { expertsApi } from '@/api/experts'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import PartialQueryError from '@/components/shared/partial-query-error'
import { cn } from '@/lib/utils'
import {
  filterPlaybooksByStatus,
  summarizeLintCounts,
  validateIsoCutoff,
  validateIsoCutoffRange,
} from '@/lib/expert-knowledge-audit'
import type { PlaybookStatus } from '@/types'

const PLAYBOOK_FILTERS: { key: PlaybookStatus | 'all'; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'reviewed', label: 'Reviewed' },
  { key: 'draft', label: 'Draft' },
  { key: 'deprecated', label: 'Deprecated' },
]

function severityStyles(severity: 'error' | 'warning' | 'info'): string {
  if (severity === 'error') return 'bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/20'
  if (severity === 'warning') return 'bg-yellow-500/10 text-yellow-700 dark:text-yellow-400 border-yellow-500/20'
  return 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20'
}

function playbookStatusStyles(status: PlaybookStatus): string {
  if (status === 'reviewed') return 'bg-green-500/10 text-green-700 dark:text-green-400'
  if (status === 'draft') return 'bg-yellow-500/10 text-yellow-700 dark:text-yellow-400'
  return 'bg-secondary text-muted-foreground'
}

export function ExpertKnowledgeAudit({ name }: { name: string }) {
  const encodedName = encodeURIComponent(name)
  const [playbookFilter, setPlaybookFilter] = useState<PlaybookStatus | 'all'>('all')
  const [asOfInput, setAsOfInput] = useState('')
  const [submittedAsOf, setSubmittedAsOf] = useState<string | null>(null)
  const [asOfError, setAsOfError] = useState<string | null>(null)

  const [fromInput, setFromInput] = useState('')
  const [toInput, setToInput] = useState('')
  const [submittedRange, setSubmittedRange] = useState<{ from: string; to: string } | null>(null)
  const [rangeError, setRangeError] = useState<string | null>(null)

  const lintQuery = useQuery({
    queryKey: ['expert-lint', name],
    queryFn: () => expertsApi.getLint(encodedName),
  })

  const playbooksQuery = useQuery({
    queryKey: ['expert-playbooks', name],
    queryFn: () => expertsApi.getPlaybooks(encodedName),
  })

  const memoryStatusQuery = useQuery({
    queryKey: ['expert-memory-status', name],
    queryFn: () => expertsApi.getMemoryStatus(encodedName),
    retry: false,
  })

  const historyPackQuery = useQuery({
    queryKey: ['expert-history-pack', name, submittedAsOf],
    queryFn: () => expertsApi.getHistoryPack(encodedName, { as_of: submittedAsOf ?? '', limit: 25 }),
    enabled: Boolean(submittedAsOf),
  })

  const historyDiffQuery = useQuery({
    queryKey: ['expert-history-diff', name, submittedRange?.from, submittedRange?.to],
    queryFn: () =>
      expertsApi.getHistoryDiff(encodedName, {
        from: submittedRange?.from ?? '',
        to: submittedRange?.to ?? '',
      }),
    enabled: Boolean(submittedRange),
  })

  const lintCounts = summarizeLintCounts(lintQuery.data)
  const allPlaybooks = playbooksQuery.data?.playbooks ?? []
  const filteredPlaybooks = filterPlaybooksByStatus(allPlaybooks, playbookFilter)

  const handlePackSubmit = (event: React.FormEvent) => {
    event.preventDefault()
    const error = validateIsoCutoff(asOfInput)
    setAsOfError(error)
    if (!error) {
      setSubmittedAsOf(asOfInput.trim())
    }
  }

  const handleDiffSubmit = (event: React.FormEvent) => {
    event.preventDefault()
    const error = validateIsoCutoffRange(fromInput, toInput)
    setRangeError(error)
    if (!error) {
      setSubmittedRange({ from: fromInput.trim(), to: toInput.trim() })
    }
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 max-w-5xl">
      <div className="rounded-lg border bg-muted/20 p-3 text-xs text-muted-foreground flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
          <ShieldCheck className="w-4 h-4 text-primary shrink-0" />
          Read-only knowledge audit ($0, zero model calls, zero canonical writes)
        </span>
        <span>Structural linting, S3 procedural playbooks, and strict S2 point-in-time replay.</span>
      </div>

      {/* Section 0: Draft Formation vs Canonical TKG Separation */}
      {memoryStatusQuery.data && (
        <section aria-labelledby="memory-separation-heading" className="rounded-lg border bg-card p-4 sm:p-5 space-y-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 id="memory-separation-heading" className="text-base font-semibold text-foreground">
                Memory Separation: Draft Evidence Graph vs Canonical TKG
              </h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                {memoryStatusQuery.data.canonical_tkg.disclosure}
              </p>
            </div>
            <span className="px-2 py-0.5 rounded bg-secondary text-[11px] font-medium text-foreground">
              Canonical TKG: {memoryStatusQuery.data.canonical_tkg.status}
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
            <div className="rounded border p-2.5">
              <p className="text-muted-foreground">Retained Corpus</p>
              <p className="font-semibold text-foreground">{memoryStatusQuery.data.retained_corpus.source_count} sources</p>
            </div>
            <div className="rounded border p-2.5">
              <p className="text-muted-foreground">Draft Evidence Graph</p>
              <p className="font-semibold text-foreground">{memoryStatusQuery.data.evidence_graph.node_count} nodes (Not TKG)</p>
            </div>
            <div className="rounded border p-2.5">
              <p className="text-muted-foreground">Canonical TKG</p>
              <p className="font-semibold text-foreground">{memoryStatusQuery.data.canonical_tkg.active_beliefs} active / {memoryStatusQuery.data.canonical_tkg.archived_beliefs} archived</p>
            </div>
            <div className="rounded border p-2.5">
              <p className="text-muted-foreground">Derived Wiki</p>
              <p className="font-semibold text-foreground">
                {memoryStatusQuery.data.derived_wiki.status}
                {memoryStatusQuery.data.derived_wiki.authored_notes_preserved ? ' (notes kept)' : ''}
              </p>
            </div>
          </div>
        </section>
      )}

      {/* Section 1: Knowledge Lint */}
      <section aria-labelledby="knowledge-lint-heading" className="rounded-lg border bg-card p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 id="knowledge-lint-heading" className="text-base font-semibold text-foreground">
              Knowledge Lint
            </h2>
            <p className="text-xs text-muted-foreground mt-0.5">
              Deterministic structural, temporal, and provenance checks over retained stores.
            </p>
          </div>
          {lintQuery.data && (
            <span
              className={cn(
                'inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium',
                lintQuery.data.ok
                  ? 'bg-green-500/10 text-green-700 dark:text-green-400'
                  : 'bg-red-500/10 text-red-700 dark:text-red-400',
              )}
            >
              {lintQuery.data.ok ? <CheckCircle className="w-3.5 h-3.5" /> : <AlertTriangle className="w-3.5 h-3.5" />}
              {lintQuery.data.ok ? 'No blocking errors' : `${lintCounts.error} blocking error(s)`}
            </span>
          )}
        </div>

        {lintQuery.isLoading ? (
          <div className="flex items-center gap-2 text-xs text-muted-foreground py-4">
            <Loader2 className="w-4 h-4 animate-spin" />
            Checking retained knowledge stores...
          </div>
        ) : lintQuery.isError ? (
          <PartialQueryError
            title="Knowledge lint unavailable"
            description="The read-only lint report could not be loaded."
            onRetry={() => void lintQuery.refetch()}
          />
        ) : lintQuery.data ? (
          <>
            <div className="grid grid-cols-3 gap-2 sm:gap-3">
              <div className="rounded-md border p-3">
                <p className="text-[11px] text-muted-foreground">Errors</p>
                <p className="text-lg font-semibold tabular-nums text-foreground">{lintCounts.error}</p>
              </div>
              <div className="rounded-md border p-3">
                <p className="text-[11px] text-muted-foreground">Warnings</p>
                <p className="text-lg font-semibold tabular-nums text-foreground">{lintCounts.warning}</p>
              </div>
              <div className="rounded-md border p-3">
                <p className="text-[11px] text-muted-foreground">Info</p>
                <p className="text-lg font-semibold tabular-nums text-foreground">{lintCounts.info}</p>
              </div>
            </div>

            {lintQuery.data.findings.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No structural, temporal, or provenance defects detected in retained stores.
              </p>
            ) : (
              <div className="space-y-2">
                {lintQuery.data.findings.map((finding, idx) => (
                  <div
                    key={`${finding.code}-${finding.target_id}-${idx}`}
                    className="rounded-md border p-3 space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={cn(
                          'px-1.5 py-0.5 rounded border text-[10px] font-semibold uppercase',
                          severityStyles(finding.severity),
                        )}
                      >
                        {finding.severity}
                      </span>
                      <code className="text-xs font-mono text-foreground">{finding.code}</code>
                      <span className="text-xs text-muted-foreground break-all">
                        {finding.target_kind}:{finding.target_id}
                      </span>
                    </div>
                    <p className="text-xs text-foreground">{finding.message}</p>
                    <p className="text-xs text-muted-foreground">
                      Review action: {finding.proposed_action}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </>
        ) : null}
      </section>

      {/* Section 2: S3 Procedural Playbooks */}
      <section aria-labelledby="playbooks-heading" className="rounded-lg border bg-card p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 id="playbooks-heading" className="text-base font-semibold text-foreground inline-flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-primary" />
              Procedural Playbooks (S3)
            </h2>
            <p className="text-xs text-muted-foreground mt-0.5">
              Non-executable investigation methods staged as drafts and promoted only via explicit operator review.
            </p>
          </div>
          <span className="px-2 py-0.5 rounded bg-secondary text-[11px] font-medium text-muted-foreground">
            Non-executable / Review-gated
          </span>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {PLAYBOOK_FILTERS.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setPlaybookFilter(item.key)}
              aria-pressed={playbookFilter === item.key}
              className={cn(
                'px-2.5 py-1 rounded-md text-xs font-medium transition-colors border',
                playbookFilter === item.key
                  ? 'bg-primary/10 text-primary border-primary/30'
                  : 'bg-background text-muted-foreground border-border hover:text-foreground',
              )}
            >
              {item.label}
            </button>
          ))}
        </div>

        {playbooksQuery.isLoading ? (
          <div className="flex items-center gap-2 text-xs text-muted-foreground py-4">
            <Loader2 className="w-4 h-4 animate-spin" />
            Loading procedural playbooks...
          </div>
        ) : playbooksQuery.isError ? (
          <PartialQueryError
            title="Playbooks unavailable"
            description="The procedural playbook store could not be loaded."
            onRetry={() => void playbooksQuery.refetch()}
          />
        ) : filteredPlaybooks.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            {allPlaybooks.length === 0
              ? 'No procedural playbooks recorded yet. Stage a draft via CLI: deepr expert playbooks propose.'
              : `No ${playbookFilter} playbooks recorded for this expert.`}
          </p>
        ) : (
          <div className="space-y-3">
            {filteredPlaybooks.map((pb) => (
              <article key={pb.playbook_id} className="rounded-md border p-4 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-medium text-foreground">{pb.title}</h3>
                    <code className="text-[11px] font-mono text-muted-foreground">{pb.playbook_id}</code>
                  </div>
                  <span className={cn('px-2 py-0.5 rounded text-[11px] font-semibold uppercase', playbookStatusStyles(pb.status))}>
                    {pb.status}
                  </span>
                </div>
                <p className="text-xs text-muted-foreground">
                  <span className="font-medium text-foreground">Applies when: </span>
                  {pb.applicability}
                </p>
                <ol className="list-decimal list-inside space-y-1 text-xs text-foreground">
                  {pb.steps.map((step, i) => (
                    <li key={`${pb.playbook_id}-step-${i}`} className="break-words">
                      {step}
                    </li>
                  ))}
                </ol>
                {pb.counterexamples.length > 0 && (
                  <div className="text-xs text-muted-foreground">
                    <span className="font-medium text-foreground">Counterexamples: </span>
                    {pb.counterexamples.join('; ')}
                  </div>
                )}
                {pb.review_note && (
                  <p className="text-xs text-muted-foreground">Review note: {pb.review_note}</p>
                )}
                {pb.deprecation_reason && (
                  <p className="text-xs text-muted-foreground">Deprecated: {pb.deprecation_reason}</p>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      {/* Section 3: Strict S2 Point-in-Time Replay & Diff */}
      <section aria-labelledby="temporal-replay-heading" className="rounded-lg border bg-card p-4 sm:p-5 space-y-5">
        <div>
          <h2 id="temporal-replay-heading" className="text-base font-semibold text-foreground inline-flex items-center gap-2">
            <Clock className="w-4 h-4 text-primary" />
            Strict S2 Point-in-Time Replay and Diff
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Reconstructs endpoint claims, pre-cutoff trust ceilings, edges, and positions strictly from retained revision
            history without leaking later writes.
          </p>
        </div>

        {/* Point-in-time cutoff form */}
        <form onSubmit={handlePackSubmit} className="space-y-2">
          <label htmlFor="audit-as-of-input" className="block text-xs font-medium text-foreground">
            Point-in-time cutoff (ISO 8601, as_of)
          </label>
          <div className="flex flex-wrap gap-2">
            <Input
              id="audit-as-of-input"
              value={asOfInput}
              onChange={(e) => setAsOfInput(e.target.value)}
              placeholder="2026-12-15T00:00:00Z"
              className="max-w-xs text-xs"
            />
            <Button type="submit" size="sm" variant="outline">
              Inspect cutoff
            </Button>
          </div>
          {asOfError && <p className="text-xs text-red-600 dark:text-red-400">{asOfError}</p>}
        </form>

        {historyPackQuery.isLoading && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <Loader2 className="w-4 h-4 animate-spin" />
            Replaying retained history...
          </div>
        )}
        {historyPackQuery.isError && (
          <PartialQueryError
            title="Historical cutoff unavailable"
            description="The strict historical packet could not be computed for that timestamp."
            onRetry={() => void historyPackQuery.refetch()}
          />
        )}
        {historyPackQuery.data && (
          <div className="rounded-md border bg-muted/20 p-3 space-y-2 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-medium text-foreground">
                As of {historyPackQuery.data.filters.observed_until}
              </span>
              <span className="text-muted-foreground">
                {historyPackQuery.data.returned_edges}/{historyPackQuery.data.total_edges} edge(s)
              </span>
            </div>
            {historyPackQuery.data.edges.length === 0 ? (
              <p className="text-muted-foreground">No temporal edges recorded at or before this cutoff.</p>
            ) : (
              <div className="space-y-1.5">
                {historyPackQuery.data.edges.map((edge, idx) => (
                  <div key={`${edge.edge_type}-${edge.source_belief_id}-${edge.target_belief_id}-${idx}`} className="rounded border bg-background p-2 space-y-0.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <code className="text-[11px] font-mono text-primary">{edge.edge_type}</code>
                      <span className="text-muted-foreground">
                        {edge.source_belief_id} -&gt; {edge.target_belief_id} ({edge.status})
                      </span>
                    </div>
                    <p className="text-foreground break-words">
                      Source: {edge.source.claim ?? `[${edge.source.history_status}]`}
                      {edge.source.effective_confidence !== null && edge.source.effective_confidence !== undefined
                        ? ` (effective ${Math.round(edge.source.effective_confidence * 100)}%)`
                        : ''}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Cutoff diff form */}
        <form onSubmit={handleDiffSubmit} className="space-y-2 pt-2 border-t">
          <p className="text-xs font-medium text-foreground inline-flex items-center gap-1.5">
            <GitCompare className="w-3.5 h-3.5 text-primary" />
            Compare two cutoffs (from -&gt; to)
          </p>
          <div className="flex flex-wrap gap-2">
            <Input
              aria-label="Start cutoff ISO 8601"
              value={fromInput}
              onChange={(e) => setFromInput(e.target.value)}
              placeholder="From: 2026-05-01T00:00:00Z"
              className="max-w-xs text-xs"
            />
            <Input
              aria-label="End cutoff ISO 8601"
              value={toInput}
              onChange={(e) => setToInput(e.target.value)}
              placeholder="To: 2026-12-15T00:00:00Z"
              className="max-w-xs text-xs"
            />
            <Button type="submit" size="sm" variant="outline">
              Compare cutoffs
            </Button>
          </div>
          {rangeError && <p className="text-xs text-red-600 dark:text-red-400">{rangeError}</p>}
        </form>

        {historyDiffQuery.isLoading && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <Loader2 className="w-4 h-4 animate-spin" />
            Computing strict historical diff...
          </div>
        )}
        {historyDiffQuery.isError && (
          <PartialQueryError
            title="Historical diff unavailable"
            description="The strict historical diff could not be computed for those cutoffs."
            onRetry={() => void historyDiffQuery.refetch()}
          />
        )}
        {historyDiffQuery.data && (
          <div className="rounded-md border bg-muted/20 p-3 space-y-2 text-xs">
            <div className="flex flex-wrap items-center gap-2 text-foreground font-medium">
              <Info className="w-3.5 h-3.5 text-primary shrink-0" />
              <span>
                {historyDiffQuery.data.from_as_of} -&gt; {historyDiffQuery.data.to_as_of}
              </span>
            </div>
            <div className="flex flex-wrap gap-3 text-muted-foreground">
              <span>Beliefs: +{historyDiffQuery.data.summary.beliefs_added} added</span>
              <span>~{historyDiffQuery.data.summary.beliefs_revised} revised</span>
              <span>-{historyDiffQuery.data.summary.beliefs_archived} archived</span>
              {historyDiffQuery.data.summary.beliefs_restored > 0 && (
                <span>{historyDiffQuery.data.summary.beliefs_restored} restored</span>
              )}
              {(historyDiffQuery.data.summary.beliefs_added_then_archived ?? 0) > 0 && (
                <span>
                  {historyDiffQuery.data.summary.beliefs_added_then_archived} added and archived inside the window
                </span>
              )}
              <span>
                Edges: +{historyDiffQuery.data.summary.edges_added}/-{historyDiffQuery.data.summary.edges_removed}
              </span>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}
