import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'
import react from '@vitejs/plugin-react'
import { chromium } from 'playwright'

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const output = resolve(frontend, process.env.QA_OUTPUT || 'screenshots/local-ui')
const base = 'http://127.0.0.1:4188'
const expertName = 'Evidence 100% Laboratory'
const expert = {
  name: expertName, description: 'Synthetic fixture for local interface validation.',
  domain: 'Evidence inspection', document_count: 3, finding_count: 2, studied_findings: 2,
  gap_count: 1, total_cost: 0, created_at: '2026-09-01T10:00:00Z',
  last_active: '2026-09-05T10:00:00Z', roster_tier: 'flagship', roster_ready: true,
  standpoint: 'Prefer retained, dated evidence.', position_count: 1, source_count: 3,
}
const createdExpert = { ...expert, name: 'New Evidence Expert', roster_tier: 'general', roster_ready: false }
const summary = {
  settled: { daily: 0, weekly: 0, monthly: 0, total: 0 },
  exposure: { daily: 0, weekly: 0, monthly: 0 },
  effective_caps: { per_job: 0, daily: 0, weekly: 0, monthly: 0 },
  remaining: { daily: 0, weekly: 0, monthly: 0 }, calendar_cap_periods: ['monthly'],
  active_holds: 0, unresolved_holds: 0, unresolved_exposure: 0,
  authority_mode: 'spend_wallet', spend_wallet_spent: 0, spend_wallet_reserved: 0,
  spend_wallet_authorized: 0, spend_wallet_available: 0, spend_wallet_protection: 'local_only',
  effective_monthly_limit: 0, monthly_limit: 0, monthly: 0, total: 0, daily: 0, weekly: 0,
  paid_api_frozen: true, freeze_reason: 'Synthetic fixture with no paid authority.',
  over_budget: false, avg_cost_per_job: 0, completed_jobs: 0, total_jobs: 0,
}
const results = []
const errors = []
const requests = []
const server = await createServer({
  configFile: false, root: frontend, plugins: [react()],
  cacheDir: resolve(frontend, 'node_modules/.vite-ui-validation'),
  resolve: { alias: { '@': resolve(frontend, 'src') } },
  server: { host: '127.0.0.1', port: 4188, strictPort: true, proxy: {} },
  logLevel: 'error',
})
await mkdir(output, { recursive: true })
await server.listen()
let browser

async function fixture(width, theme) {
  const context = await browser.newContext({ viewport: { width, height: 900 }, colorScheme: theme })
  const state = { mode: 'populated', unknownMoney: false, funded: false, hasKey: false, created: false, formation: null, buildRequested: false, pendingBuildReads: 0 }
  await context.routeWebSocket('**/*', (socket) => socket.close({ code: 1000, reason: 'Isolated interface fixture' }))
  await context.route('**/*', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    if (url.origin !== base) return route.abort()
    if (url.pathname.startsWith('/socket.io')) return route.fulfill({ status: 503, body: 'Offline fixture' })
    if (!url.pathname.startsWith('/api/')) return route.continue()
    requests.push({ method: request.method(), path: url.pathname })
    const json = (payload, status = 200) => route.fulfill({ status, json: payload })
    if (request.method() !== 'GET') {
      if (request.method() === 'POST' && url.pathname === '/api/experts') {
        assert.equal(request.postDataJSON().name, createdExpert.name)
        assert.equal(request.postDataJSON().profile_only, false)
        state.created = true
        return json({ expert: createdExpert }, 201)
      }
      if (request.method() === 'POST' && url.pathname.endsWith('/build')) {
        state.buildRequested = true
        state.pendingBuildReads = 0
        return json({ started: true }, 202)
      }
      if (url.pathname === '/api/cost/estimate') {
        return json({ allowed: true, estimate: { min_cost: 0.01, max_cost: 0.03, expected_cost: 0.02 } })
      }
      errors.push(`Unexpected mutation: ${request.method()} ${url.pathname}`)
      return json({ error: 'Fixture refuses mutations' }, 405)
    }
    if (url.pathname === '/api/cost/limits') return json({ limits: { per_job: 0, daily: 0, monthly: 0, expert_chat_max: 0, mutable_fields: [] } })
    if (url.pathname === '/api/cost/summary') {
      if (state.unknownMoney) return json({ error: 'Synthetic accounting failure' }, 500)
      return json({ summary: state.funded ? { ...summary, paid_api_frozen: false, spend_wallet_authorized: 5, effective_monthly_limit: 5 } : summary })
    }
    if (url.pathname === '/api/cost/trends') return json({ trends: { daily: [], cumulative: 0 } })
    if (url.pathname === '/api/cost/integrity') return json({ integrity: { days: 45, matched_spend: 0, orphaned_spend: 0, matched_events: 0, orphaned_events: 0 } })
    if (url.pathname === '/api/cost/breakdown') return json({ breakdown: [] })
    if (url.pathname === '/api/jobs/stats') return json({ stats: { queued: 0, processing: 0, completed: 0, failed: 0, total: 0 } })
    if (url.pathname === '/api/jobs') return state.mode === 'error' ? json({ error: 'Synthetic activity failure' }, 500) : json({ jobs: [], total: 0 })
    if (url.pathname === '/api/experts') return state.mode === 'error' ? json({ error: 'Synthetic expert failure' }, 500) : json({ experts: state.mode === 'empty' ? [] : state.created ? [expert, createdExpert] : [expert] })
    if (url.pathname.endsWith('/claims')) return state.mode === 'claims-error' ? json({ error: 'Synthetic claim failure' }, 500) : json({ claims: state.mode === 'claims-empty' ? [] : [{ id: 'claim-1', statement: 'This is a retained synthetic claim.', confidence: 0.8, domain: 'Evidence inspection', sources: [{ id: 'source-1' }] }] })
    if (url.pathname.endsWith('/conversations')) return json({ conversations: [{ session_id: 'saved-1', preview: 'A retained conversation', message_count: 1, cost: 0 }] })
    if (url.pathname.endsWith('/conversations/saved-1')) return json({ session_id: 'saved-1', messages: [{ role: 'assistant', content: 'Retained conversation evidence.' }] })
    if (url.pathname.endsWith('/gaps')) return json({ gaps: [] })
    if (url.pathname.endsWith('/hold')) {
      if (state.mode === 'perspective-error') return json({ error: 'Synthetic perspective failure' }, 500)
      if (state.mode === 'perspective-empty') return json({ error: 'No briefing' }, 404)
      return json({ hold: {
        orientation: 'A retained synthetic perspective for interface testing.',
        positions: [{ question: 'What supports this view?', stance: 'A bounded synthetic position.',
          reasoning: 'A mechanism explains why the condition matters.', supported_by: ['mechanism-123'],
          would_change_my_mind: 'A contrary measurement.', unresolved_dissent: 'One alternative remains unmeasured.' }],
        state: { unknown: ['An unresolved question.'] }, anticipated_questions: [],
      } })
    }
    if (url.pathname.endsWith('/noticed')) return state.mode === 'study-error'
      ? json({ error: 'Synthetic study failure' }, 500)
      : json({ noticed: { started_at: '2026-09-05T10:00:00Z', outcomes: [{ findings: [{ finding_id: 'mechanism-123', title: 'Retained mechanism', anchors: ['A retained source passage.', 'An unmatched excerpt.'], corpus_shas: ['source-1'], is_grounded: true, ungrounded_anchor_count: 1 }] }] } })
    if (url.pathname.endsWith('/corpus')) return json({ corpus: { sources: [{ sha256: 'source-1', title: 'Synthetic reference', url: 'https://example.com/reference' }] } })
    if (url.pathname.endsWith('/lint')) {
      return json({
        schema_version: 'deepr-knowledge-lint-v1',
        kind: 'deepr.expert.knowledge_lint',
        expert_name: expertName,
        ok: true,
        cost_usd: 0,
        writes_canonical_state: false,
        summary: { belief_count: 1, edge_count: 0, corpus_entries: 1, study_findings: 1, brief_positions: 1, playbooks: 1, total_lint_findings: 1 },
        counts_by_code: { reviewed_playbook_missing_counterexamples: 1 },
        counts_by_severity: { error: 0, warning: 0, info: 1 },
        findings: [{
          code: 'reviewed_playbook_missing_counterexamples',
          severity: 'info',
          target_kind: 'playbook',
          target_id: 'pb_1234567890ab',
          message: 'Reviewed playbook records no counterexamples.',
          proposed_action: 'Document boundary cases where this procedure does not apply.',
        }],
        proposed_diff_pack: [{
          code: 'reviewed_playbook_missing_counterexamples',
          target_kind: 'playbook',
          target_id: 'pb_1234567890ab',
          proposed_action: 'Document boundary cases where this procedure does not apply.',
          requires_review: true,
        }],
      })
    }
    if (url.pathname.endsWith('/playbooks')) {
      return json({
        schema_version: 'deepr-expert-playbooks-v1',
        kind: 'deepr.expert.playbooks',
        expert_name: expertName,
        contract: { executes_code: false, self_modifying: false, review_gated: true, cost_usd: 0 },
        counts: { draft: 0, reviewed: 1, deprecated: 0 },
        playbooks: [{
          playbook_id: 'pb_1234567890ab',
          title: 'Synthetic source verification checklist',
          applicability: 'Before trusting a newly retained source.',
          required_inputs: ['source SHA-256'],
          steps: ['Check source observation date.', 'Verify literal anchor quotes against retained bytes.'],
          counterexamples: [],
          source_refs: ['source-1'],
          status: 'reviewed',
          created_at: '2026-09-05T10:00:00Z',
          updated_at: '2026-09-05T10:00:00Z',
          review_note: 'Reviewed in fixture.',
          deprecation_reason: '',
          revision_history: [],
        }],
      })
    }
    if (url.pathname.endsWith('/history-pack')) {
      return json({
        packet_boundary: 'strict_historical',
        expert_name: expertName,
        cost_usd: 0,
        writes_canonical_state: false,
        window_truncated: false,
        filters: { observed_until: url.searchParams.get('as_of') || '2026-09-05T10:00:00Z', valid_at: '', observed_since: '', edge_type: '', belief_ref: '', limit: 25 },
        total_edges: 0,
        returned_edges: 0,
        edges: [],
      })
    }
    if (url.pathname.endsWith('/history-diff')) {
      return json({
        schema_version: 'deepr-historical-diff-v1',
        kind: 'deepr.expert.historical_diff',
        packet_boundary: 'strict_historical_diff',
        expert_name: expertName,
        from_as_of: url.searchParams.get('from') || '2026-09-01T00:00:00Z',
        to_as_of: url.searchParams.get('to') || '2026-09-05T00:00:00Z',
        cost_usd: 0,
        writes_canonical_state: false,
        window_truncated: false,
        beliefs: { added: [], revised: [], archived: [], restored: [], unchanged_count: 1 },
        edges: { added: [], removed: [], unchanged_count: 0 },
        summary: { beliefs_added: 0, beliefs_revised: 0, beliefs_archived: 0, beliefs_restored: 0, beliefs_unchanged: 1, edges_added: 0, edges_removed: 0, edges_unchanged: 0 },
      })
    }
    if (url.pathname.endsWith('/identity-stage')) {
      return state.mode === 'error' ? json({ error: 'Synthetic identity failure' }, 500) : json({
        identity_stage: {
          schema_version: 'deepr-identity-stage-v1',
          expert_name: expertName,
          filed_id: expertName,
          domain: 'Systems engineering evaluation',
          read_only: true,
          status: state.mode === 'populated' ? 'completed' : 'absent',
          research_foundation_ready: state.mode === 'populated',
          chosen_name: state.mode === 'populated' ? 'Keel' : '',
          appearance: '',
          voice: '',
          standpoint: state.mode === 'populated' ? 'Synthetic standpoint grounded in retained research.' : '',
          limitations: [],
          tkg_status: 'empty',
          tkg_belief_count: 0,
          portrait_brief_status: 'absent',
          portrait_status: 'absent',
          milestone_eligible: state.mode === 'populated',
          milestone_state: state.mode === 'populated' ? 'eligible' : 'ineligible_incomplete_research',
          milestone_reason: 'Synthetic local QA fixture.',
          milestone_id: '',
          reflection_count: 0,
          cost_preview: { estimated_usd: 0, model_calls: 1, scope: 'single_specialist_local_profile', local_only: true },
          note: 'Persona and display name never confer factual authority, evidence grade, or agency.',
          next_commands: [],
        },
      })
    }
    if (url.pathname.endsWith('/portrait-readiness')) {
      return state.mode === 'error' ? json({ error: 'Synthetic portrait failure' }, 500) : json({
        portrait_readiness: {
          schema_version: 'deepr-portrait-readiness-v1',
          expert_name: expertName,
          read_only: true,
          cost_usd: 0,
          generation_executed: false,
          card_status: 'absent',
          current_card_hash: '',
          appearance: '',
          portrait_brief: null,
          backend: 'none',
          backend_status: 'none',
          cost_scope: 'blocked',
          model_id: '',
          manifest_sha256: '',
          blocked_reason: 'No local image backend configured in QA.',
          image_status: 'absent',
          image: { sha256: '', bytes: 0, width: 0, height: 0 },
          bound_card_hash: '',
          card_updated_since_render: false,
          receipt: null,
          next_commands: [],
        },
      })
    }
    if (url.pathname.endsWith('/memory-status')) {
      return state.mode === 'error' ? json({ error: 'Synthetic memory failure' }, 500) : json({
        memory_status: {
          schema_version: 'deepr-memory-lifecycle-v1',
          kind: 'deepr.expert.memory_lifecycle',
          expert_name: expertName,
          read_only: true,
          cost_usd: 0,
          writes_canonical_state: false,
          retained_corpus: { status: 'present', source_count: 1, verified_bytes: 120, missing_hashes: [], duplicate_origins: 0 },
          study_coverage: { status: 'present', finding_count: 1, grounded_finding_count: 1, study_started_at: '2026-09-05T10:00:00Z' },
          draft_brief: { status: 'present', position_count: 1, study_binding: 'matched' },
          evidence_graph: { is_canonical_tkg: false, status: 'present', node_count: 3, edge_count: 2, note: 'Draft graph.' },
          position_history: { status: 'present', version_count: 1 },
          canonical_tkg: { is_canonical_tkg: true, status: 'empty', populated: false, active_beliefs: 0, archived_beliefs: 0, typed_edges: 0, event_count: 0, mutation_audit_count: 0, disclosure: 'Canonical temporal belief store is unpopulated.' },
          unresolved_gaps_and_dissent: { open_gap_count: 0, dissenting_position_count: 0 },
          derived_wiki: { is_canonical_authority: false, status: 'present', index_path: 'knowledge/INDEX.md', authored_notes_preserved: false, authored_notes_sha256: '' },
        },
      })
    }
    if (url.pathname.endsWith('/formation')) {
      if (state.buildRequested && ++state.pendingBuildReads > 1) {
        state.buildRequested = false
        state.formation = { ...state.formation, status: 'running', progress: 'Studying retained sources' }
      }
      return json({ formation: state.formation })
    }
    if (url.pathname.startsWith('/api/experts/')) return state.mode === 'error' ? json({ error: 'Synthetic profile failure' }, 500) : json({ expert })
    if (url.pathname === '/api/results') {
      if (state.mode === 'error') return json({ error: 'Synthetic results failure' }, 500)
      const reports = state.mode === 'populated' && !url.searchParams.get('search')
        ? [{ id: 'fixture-report', prompt: 'A synthetic retained report', content: 'A saved report used only for interface validation.', model: 'local-fixture', cost: 0, citations_count: 1, completed_at: '2026-09-05T10:00:00Z', has_trace: true }]
        : []
      return json({ results: reports, total: reports.length })
    }
    if (url.pathname === '/api/results/fixture-report') {
      return json({
        result: {
          id: 'fixture-report',
          job_id: 'fixture-report',
          prompt: 'A synthetic retained report',
          content: 'A saved report used only for interface validation.',
          model: 'local-fixture',
          cost: 0,
          citations_count: 1,
          completed_at: '2026-09-05T10:00:00Z',
          created_at: '2026-09-05T09:59:00Z',
          enable_web_search: false,
          citations: [],
          tags: [],
          has_trace: true,
        },
      })
    }
    if (url.pathname === '/api/traces/fixture-report') {
      return json({
        trace: {
          job_id: 'fixture-report',
          trace_id: 'trace-fixture',
          spans: [
            { id: 'span-1', name: 'research', start_ms: 0, end_ms: 1500, duration_ms: 1500, status: 'completed', cost: 0, tokens: 120, model: 'local-fixture' },
            { id: 'span-2', name: 'synthesis', parent_id: 'span-1', start_ms: 500, end_ms: 1500, duration_ms: 1000, status: 'completed', cost: 0, tokens: 80, model: 'local-fixture' },
          ],
          total_duration_ms: 1500,
          total_cost: 0,
          total_tokens: 200,
          prompt: 'A synthetic retained report',
          model: 'local-fixture',
        },
      })
    }
    if (url.pathname === '/api/traces/fixture-report/temporal') {
      return json({ findings: [] })
    }
    if (url.pathname === '/api/config') return json({ config: { has_api_key: state.hasKey, default_model: 'gpt-6.2-sol', monthly_limit: 5 } })
    if (url.pathname === '/api/capacity/local-readiness') return json({
      readiness: {
        schema_version: 'deepr-local-readiness-v1',
        read_only: true,
        cost_usd: 0,
        generation_executed: false,
        text_readiness_does_not_imply_image_readiness: true,
        hardware: { gpu: 'Synthetic GPU', vram_total_bytes: 0, vram_free_bytes: 0 },
        text: {
          modality: 'text',
          primary_backend: 'ollama',
          state: 'unconfigured',
          backends: [{ backend: 'ollama', supported: true, state: 'unconfigured', cloud_admission: 'unverified', selected_model: '', fit: { status: 'unknown' }, smoke: { tested: false, stale: false, outcome: 'not_tested' } }],
        },
        image: {
          modality: 'image',
          backend: 'none',
          supported: false,
          state: 'unconfigured',
          attestation: 'none',
          model: '',
          smoke: { tested: false, stale: false, outcome: 'not_tested' },
        },
      },
    })
    if (url.pathname === '/api/benchmarks') return json({ benchmarks: [] })
    if (url.pathname === '/api/benchmarks/latest') return json({ result: null })
    if (url.pathname === '/api/benchmarks/status') return json({ status: 'idle' })
    if (url.pathname === '/api/benchmarks/routing-preferences') return json({ preferences: null })
    if (url.pathname === '/api/models/registry') return json({ models: [false, true].map((restricted) => ({
      model_key: `gemini/${restricted ? 'prior-user-fixture' : 'available-fixture'}`,
      provider: 'gemini', model: restricted ? 'prior-user-fixture' : 'available-fixture',
      cost_per_query: 0.01, input_cost_per_1m: 1, output_cost_per_1m: 2,
      latency_ms: 1000, context_window: 32000, specializations: ['research'],
      strengths: [], weaknesses: [], deprecated: false,
      selection_blocked: restricted, access_state: restricted ? 'legacy_access_only' : 'unrestricted',
    })) })
    if (url.pathname === '/api/health') return json({ healthy: true, version: 'synthetic-fixture' })
    errors.push(`Unexpected read: ${url.pathname}`)
    return json({ error: 'No fixture defined' }, 404)
  })
  const page = await context.newPage()
  page.on('pageerror', (error) => errors.push(error.message))
  const checkLayout = async (label) => {
    await page.locator('footer[aria-label="Workspace status"]').waitFor()
    await page.evaluate(() => document.fonts.ready)
    const metrics = await page.evaluate(() => {
      const footer = document.querySelector('footer[aria-label="Workspace status"]')
      const main = document.querySelector('main')
      return { viewport: innerWidth, document: document.documentElement.scrollWidth, main: main.scrollWidth, mainWidth: main.clientWidth, footer: footer.scrollWidth, footerWidth: footer.clientWidth }
    })
    assert.ok(metrics.document <= width + 1, `${label}: document overflow ${JSON.stringify(metrics)}`)
    assert.ok(metrics.main <= metrics.mainWidth + 1, `${label}: main overflow ${JSON.stringify(metrics)}`)
    assert.ok(metrics.footer <= metrics.footerWidth + 1, `${label}: footer overflow ${JSON.stringify(metrics)}`)
    assert.ok(await page.getByRole('link', { name: /^Open cost accounting/ }).isVisible())
    results.push({ label, width, theme, metrics })
  }
  await page.goto(`${base}/models`)
  await page.getByRole('button', { name: 'Available', exact: true }).click()
  await page.getByText('available-fixture', { exact: true }).waitFor()
  assert.equal(await page.getByText('prior-user-fixture', { exact: true }).count(), 0)
  results.push({ label: 'prior-user-model-excluded', width, theme })
  await page.screenshot({ path: resolve(output, `synthetic-model-access-${theme}-${width}.png`), animations: 'disabled' })
  await page.goto(`${base}/experts`)
  const card = page.getByRole('link', { name: new RegExp(expertName) })
  await card.waitFor()
  await checkLayout('populated-experts')
  await card.focus()
  assert.ok(await card.evaluate((element) => element.matches(':focus-visible')))
  assert.notEqual(await card.evaluate((element) => getComputedStyle(element).boxShadow), 'none')
  await page.keyboard.press('Enter')
  await page.getByText('A retained synthetic perspective for interface testing.').waitFor()
  assert.equal(await page.getByRole('tab', { name: 'Perspective', exact: true }).getAttribute('aria-selected'), 'true')
  await page.getByText(/Optional identity stage/).waitFor()
  await page.getByText(/No local image backend configured in QA\./).waitFor()
  const reasoning = page.locator('dl').filter({ has: page.getByText('Why', { exact: true }) })
  await reasoning.locator('dd').getByText('A mechanism explains why the condition matters.').waitFor()
  assert.equal(await reasoning.evaluate((element) => getComputedStyle(element).borderLeftWidth), '0px')
  await page.screenshot({ path: resolve(output, `synthetic-perspective-${theme}-${width}.png`), animations: 'disabled' })
  await page.getByText('Evidence and conditions for revision', { exact: true }).click()
  await page.getByText('A retained source passage.', { exact: true }).waitFor()
  await page.getByText('Some recorded excerpts were not found in the retained text. Check their wording and relevance in the source.', { exact: true }).waitFor()
  assert.equal(await page.getByRole('link', { name: 'Synthetic reference', exact: true }).first().getAttribute('href'), 'https://example.com/reference')
  await checkLayout('perspective-and-evidence')
  await page.getByRole('tab', { name: 'Knowledge Audit', exact: true }).click()
  await page.getByText('Memory Separation: Draft Evidence Graph vs Canonical TKG', { exact: true }).waitFor()
  await page.getByText('No blocking errors', { exact: true }).waitFor()
  await page.getByText('Synthetic source verification checklist', { exact: true }).waitFor()
  await checkLayout('knowledge-audit')
  await page.getByRole('tab', { name: 'Claims', exact: true }).click()
  await page.getByText('This is a retained synthetic claim.').waitFor()
  assert.equal(await page.getByRole('tab', { name: 'Claims', exact: true }).getAttribute('aria-selected'), 'true')
  assert.equal(await page.getByRole('tab', { name: 'Chat (unavailable)', exact: true }).getAttribute('aria-selected'), 'false')
  await page.getByText('Consult locally with the CLI', { exact: true }).click()
  assert.match(await page.locator('details code').innerText(), /--expert='Evidence 100% Laboratory' --local/)
  await checkLayout('claims-and-local-handoff')
  await page.screenshot({ path: resolve(output, `synthetic-profile-${theme}-${width}.png`), animations: 'disabled' })
  await page.getByRole('tab', { name: 'Chat (unavailable)', exact: true }).click()
  await page.getByText('Browser chat is unavailable in this release.').waitFor()
  assert.ok(await page.getByRole('button', { name: 'Send message', exact: true }).isDisabled())
  if (width < 768) await page.getByRole('combobox', { name: 'Saved conversation' }).selectOption('saved-1')
  else await page.getByRole('button', { name: 'A retained conversation', exact: true }).click()
  await page.getByText('Retained conversation evidence.').waitFor()
  await checkLayout('saved-chat')
  await page.goBack()
  assert.equal(await page.getByRole('tab', { name: 'Claims', exact: true }).getAttribute('aria-selected'), 'true')
  state.mode = 'claims-error'
  await page.goto(`${base}/experts/${encodeURIComponent(expertName)}?tab=claims`)
  await page.getByText('Claims unavailable', { exact: true }).waitFor()
  assert.equal(await page.getByText('No claims yet', { exact: true }).count(), 0)
  state.mode = 'claims-empty'
  await page.reload()
  await page.getByText('No claims yet', { exact: true }).waitFor()
  state.mode = 'perspective-error'
  await page.goto(`${base}/experts/${encodeURIComponent(expertName)}`)
  await page.getByText('Perspective unavailable', { exact: true }).waitFor()
  assert.equal(await page.getByText('No perspective recorded yet', { exact: true }).count(), 0)
  state.mode = 'perspective-empty'
  await page.reload()
  await page.getByText('No perspective recorded yet', { exact: true }).waitFor()
  state.formation = { schema_version: 'deepr-formation-v1', status: 'incomplete', stage: 'study', progress: 'Local runtime unavailable', model_calls: 2, updated_at: '2026-09-20T20:00:00Z', limitations: ['A retained source was unavailable.'] }
  await page.reload()
  await page.getByText('Local runtime unavailable', { exact: true }).waitFor()
  await checkLayout('formation-incomplete')
  await page.getByRole('button', { name: 'Retry local build', exact: true }).click()
  await page.getByText('Developing knowledge', { exact: true }).waitFor()
  assert.equal(await page.getByRole('button', { name: 'Retry local build', exact: true }).count(), 0)
  await checkLayout('formation-running')
  state.formation = { ...state.formation, status: 'research_complete', progress: 'Research foundation ready for review' }
  state.mode = 'populated'
  await page.reload()
  await page.getByText('Research foundation built', { exact: true }).waitFor()
  await checkLayout('formation-complete')
  state.formation = null
  state.mode = 'study-error'
  await page.reload()
  await page.getByText('Study unavailable', { exact: true }).waitFor()
  await page.getByText('A mechanism explains why the condition matters.').waitFor()
  await checkLayout('perspective-partial-failure')
  state.mode = 'populated'
  await page.goto(`${base}/experts`)
  await page.getByRole('textbox').fill('unmatched synthetic filter')
  await page.getByText('No matches', { exact: true }).waitFor()
  await page.getByRole('button', { name: 'Show all experts' }).click()
  await card.waitFor()
  if (width < 768) await page.getByRole('button', { name: 'Open navigation menu' }).click()
  assert.equal(await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Experts', exact: true }).getAttribute('aria-current'), 'page')
  if (width < 768) await page.keyboard.press('Escape')
  await page.getByRole('combobox', { name: 'Roster view' }).click()
  await page.getByRole('option', { name: 'Flagship roster', exact: true }).click()
  await page.getByRole('textbox', { name: 'Search experts' }).fill(expertName)
  await page.getByRole('button', { name: 'Create Expert', exact: true }).click()
  await page.getByRole('textbox', { name: 'Name *', exact: true }).fill(createdExpert.name)
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await page.getByRole('link', { name: new RegExp(createdExpert.name) }).waitFor()
  assert.equal(await page.getByRole('textbox', { name: 'Search experts' }).inputValue(), '')
  await checkLayout('created-expert-visible')
  await page.goto(`${base}/results`)
  await page.getByRole('link', { name: /A synthetic retained report/ }).waitFor()
  await checkLayout('populated-results')
  await page.getByRole('link', { name: /A synthetic retained report/ }).click()
  await page.getByRole('link', { name: 'View Trace', exact: true }).waitFor()
  await checkLayout('result-detail-with-trace')
  await page.getByRole('link', { name: 'View Trace', exact: true }).click()
  await page.getByRole('heading', { name: 'Trace Explorer', exact: true }).waitFor()
  await page.getByText('Waterfall', { exact: true }).waitFor()
  await checkLayout('trace-explorer')
  state.mode = 'empty'
  await page.goto(`${base}/experts`)
  await page.getByText('No experts yet', { exact: true }).waitFor()
  await page.goto(`${base}/results`)
  await page.getByText('No saved reports yet', { exact: true }).waitFor()
  await page.getByRole('textbox', { name: 'Search research results' }).fill('unmatched')
  await page.getByText('No matching results', { exact: true }).waitFor()
  assert.ok(await page.getByRole('textbox', { name: 'Search research results' }).evaluate((element) => element === document.activeElement), 'Searching must preserve keyboard focus when the query loads')
  await page.getByRole('button', { name: 'Clear search' }).click()
  await page.getByText('No saved reports yet', { exact: true }).waitFor()
  await page.goto(base)
  await page.getByText('Start with a local expert', { exact: true }).waitFor()
  await page.getByText(/Plan quota is read-only/).waitFor()
  await checkLayout('empty-overview')
  await page.screenshot({ path: resolve(output, `synthetic-overview-${theme}-${width}.png`), animations: 'disabled' })
  await page.getByRole('link', { name: /^Open cost accounting/ }).click()
  await page.getByRole('heading', { name: 'Cost Intelligence', exact: true }).waitFor()
  assert.equal(new URL(page.url()).pathname, '/costs')
  await page.getByText(/Plan quota is read-only/).waitFor()
  state.mode = 'error'
  for (const [path, text] of [['/experts', 'Unable to load experts'], ['/results', 'Unable to load results'], ['/', 'Activity is unavailable']]) {
    await page.goto(`${base}${path}`)
    await page.getByText(text, { exact: true }).waitFor()
    assert.equal(await page.getByText('Start with a local expert', { exact: true }).count(), 0)
    await checkLayout(`error-${path}`)
  }
  state.mode = 'empty'
  state.unknownMoney = true
  await page.goto(`${base}/experts`)
  await page.getByRole('link', { name: /^Open cost accounting.*UNKNOWN/ }).waitFor()
  await checkLayout('unknown-accounting')
  assert.match(await page.getByRole('link', { name: /^Open cost accounting/ }).getAttribute('aria-label'), /UNKNOWN \/ UNKNOWN/)
  for (const scenario of [
    { label: 'frozen-missing-key', funded: false, hasKey: false, unknownMoney: false },
    { label: 'frozen-present-key', funded: false, hasKey: true, unknownMoney: false },
    { label: 'funded-missing-key', funded: true, hasKey: false, unknownMoney: false },
    { label: 'unknown-money-missing-key', funded: false, hasKey: false, unknownMoney: true },
  ]) {
    Object.assign(state, scenario)
    await page.goto(`${base}/research`)
    await page.getByText('Research preview', { exact: true }).waitFor()
    const prompt = `Retain this synthetic draft with ${scenario.label}.`
    await page.getByRole('textbox', { name: 'What do you want to research?' }).fill(prompt)
    await page.getByText(/^Draft saved in this tab\./).waitFor()
    await page.getByRole('checkbox', { name: /Approve metered OpenAI API use/ }).check()
    assert.ok(await page.getByRole('button', { name: 'Submit', exact: true }).isDisabled())
    assert.equal(await page.getByText(/Add the key and restart Deepr before submitting/).count(), 0)
    assert.equal(await page.getByText('OPENAI_API_KEY', { exact: true }).count(), 0)
    assert.equal(await page.evaluate(() => JSON.parse(sessionStorage.getItem('deepr.research-draft.v1')).prompt), prompt)
    assert.equal(requests.filter((request) => request.method === 'POST' && request.path === '/api/jobs').length, 0)
    await checkLayout(`research-preview-${scenario.label}`)
  }
  state.unknownMoney = false
  state.funded = true
  state.hasKey = true
  await page.goto(`${base}/research`)
  await page.getByText('Research preview', { exact: true }).waitFor()
  await page.getByRole('button', { name: 'Submit', exact: true }).waitFor()
  await page.getByRole('textbox').first().fill('A synthetic request that must remain a preview even with funded accounting.')
  await page.getByRole('checkbox', { name: /Approve metered OpenAI API use/ }).check()
  assert.ok(await page.getByRole('button', { name: 'Submit', exact: true }).isDisabled())
  await checkLayout('research-preview-funded')
  await page.getByText('GPT-6 Luna is the cost-sensitive tier. GPT-6.2 Sol is the research default.').waitFor()
  await page.getByRole('button', { name: 'Configuration' }).click()
  const currentResearchModels = ['gpt-6.2-sol', 'gpt-6.1-terra', 'gpt-6-luna', 'gpt-6.3-astra']
  const researchValues = await page.locator('#research-configuration select').first().locator('option').evaluateAll((options) => options.map((option) => option.value))
  assert.deepEqual(researchValues, currentResearchModels)
  await page.locator('#research-configuration').getByRole('combobox').first().click()
  await page.getByRole('listbox').getByText('GPT-6.3 Astra (Explicit flagship)').waitFor()
  await page.keyboard.press('Escape')
  await page.goto(`${base}/settings`)
  await page.getByRole('heading', { name: 'Settings', exact: true }).waitFor()
  await page.getByText('Local Text & Image Readiness ($0)', { exact: true }).waitFor()
  await page.getByText('Text does not imply image capability', { exact: true }).waitFor()
  await page.getByText('Default Model').waitFor()
  await page.getByRole('combobox').filter({ hasText: 'GPT-6.2 Sol (current default)' }).click()
  await page.getByRole('listbox').getByText('GPT-6.3 Astra', { exact: true }).waitFor()
  const settingsOptions = await page.getByRole('listbox').getByRole('option').allTextContents()
  assert.deepEqual(settingsOptions, [
    'GPT-6.2 Sol (current default)',
    'GPT-6.1 Terra',
    'GPT-6 Luna',
    'GPT-6.3 Astra',
  ])
  await page.keyboard.press('Escape')
  await page.goto(`${base}/help`)
  await page.getByText('grok-4.7').waitFor()
  await page.getByText('claude-opus-5-5').waitFor()
  await page.getByText('gemini-4-carbon').waitFor()
  assert.equal(await page.getByText('gpt-5.6-sol').count(), 0)
  assert.equal(await page.getByText('o3-deep-research').count(), 0)
  await context.close()
}

try {
  browser = await chromium.launch({ headless: true })
  for (const theme of ['light', 'dark']) {
    for (const width of [320, 390, 1440]) {
      await fixture(width, theme)
      console.log(`Validated ${theme} at ${width}px`)
    }
  }
  assert.deepEqual(errors, [])
  await writeFile(resolve(output, 'validation.json'), JSON.stringify({ results, requests, errors }, null, 2))
  console.log(`Passed ${results.length} layout/state checks. No backend or provider was contacted.`)
} finally {
  await browser?.close()
  await server.close()
}
