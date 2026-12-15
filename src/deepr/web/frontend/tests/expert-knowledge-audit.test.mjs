import assert from 'node:assert/strict'
import test from 'node:test'
import {
  filterPlaybooksByStatus,
  summarizeLintCounts,
  validateIsoCutoff,
  validateIsoCutoffRange,
} from '../src/lib/expert-knowledge-audit.ts'

test('summarizeLintCounts aggregates severities safely', () => {
  assert.deepEqual(summarizeLintCounts(null), { error: 0, warning: 0, info: 0, total: 0 })
  assert.deepEqual(
    summarizeLintCounts({
      schema_version: 'deepr-knowledge-lint-v1',
      kind: 'deepr.expert.knowledge_lint',
      expert_name: 'Test',
      ok: false,
      cost_usd: 0,
      writes_canonical_state: false,
      summary: {},
      counts_by_code: {},
      counts_by_severity: { error: 2, warning: 3, info: 1 },
      findings: [],
      proposed_diff_pack: [],
    }),
    { error: 2, warning: 3, info: 1, total: 6 },
  )
})

test('filterPlaybooksByStatus preserves order and filters by review status', () => {
  const sample = [
    { playbook_id: 'pb_1', status: 'reviewed' },
    { playbook_id: 'pb_2', status: 'draft' },
    { playbook_id: 'pb_3', status: 'deprecated' },
  ]
  assert.equal(filterPlaybooksByStatus(sample, 'all').length, 3)
  assert.deepEqual(
    filterPlaybooksByStatus(sample, 'reviewed').map((p) => p.playbook_id),
    ['pb_1'],
  )
  assert.deepEqual(
    filterPlaybooksByStatus(sample, 'draft').map((p) => p.playbook_id),
    ['pb_2'],
  )
})

test('ISO cutoff validators reject blank, unparseable, and inverted ranges', () => {
  assert.ok(validateIsoCutoff(''))
  assert.ok(validateIsoCutoff('not-a-date'))
  assert.equal(validateIsoCutoff('2026-12-15T00:00:00Z'), null)

  assert.equal(validateIsoCutoffRange('2026-05-01T00:00:00Z', '2026-06-01T00:00:00Z'), null)
  assert.match(
    validateIsoCutoffRange('2026-06-01T00:00:00Z', '2026-05-01T00:00:00Z') ?? '',
    /strictly earlier/,
  )
  assert.match(
    validateIsoCutoffRange('2026-06-01T00:00:00Z', '2026-06-01T00:00:00Z') ?? '',
    /strictly earlier/,
  )
})
