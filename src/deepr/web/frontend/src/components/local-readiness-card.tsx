export interface LocalReadinessBackendRow {
  backend: string
  supported: boolean
  state: string
  cloud_admission: string
  selected_model: string
  fit?: {
    status: string
    reason?: string
    explanation?: string
    context_tokens?: number
  }
  smoke?: {
    tested: boolean
    stale: boolean
    outcome: string
    timestamp?: string
  }
  actionable_refusal?: string
}

export interface LocalReadinessReport {
  schema_version: string
  read_only: boolean
  cost_usd: number
  generation_executed: boolean
  text_readiness_does_not_imply_image_readiness: boolean
  hardware: {
    gpu: string
    vram_total_bytes: number
    vram_free_bytes: number
    occupancy?: { state: string; detail: string }
  }
  text: {
    modality: 'text'
    primary_backend: string
    state: string
    backends: LocalReadinessBackendRow[]
  }
  image: {
    modality: 'image'
    backend: string
    supported: boolean
    state: string
    attestation: string
    model: string
    smoke?: {
      tested: boolean
      stale: boolean
      outcome: string
      timestamp?: string
    }
    actionable_refusal?: string
  }
}

export function LocalReadinessCard({ readiness }: { readiness: LocalReadinessReport }) {
  return (
    <section aria-label="Local text and image readiness" className="rounded-lg border bg-card p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-foreground">Local Text &amp; Image Readiness ($0)</h2>
          <p className="text-xs text-muted-foreground">
            Hardware: {readiness.hardware.gpu} · Read-only detection (generation executed: no)
          </p>
        </div>
        <span className="text-xs px-2 py-0.5 rounded bg-muted text-muted-foreground">
          Text does not imply image capability
        </span>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div className="rounded-lg bg-muted/50 p-3 space-y-1">
          <div className="flex items-center justify-between">
            <span className="font-medium text-foreground">Text Generation ({readiness.text.primary_backend})</span>
            <span className="px-1.5 py-0.5 rounded bg-secondary text-foreground">{readiness.text.state}</span>
          </div>
          {readiness.text.backends.map((b) => (
            <p key={b.backend} className="text-muted-foreground">
              {b.backend}: {b.state} · fit: {b.fit?.status || 'unknown'} · smoke: {b.smoke?.outcome || 'not_tested'}
            </p>
          ))}
        </div>
        <div className="rounded-lg bg-muted/50 p-3 space-y-1">
          <div className="flex items-center justify-between">
            <span className="font-medium text-foreground">Text-to-Image ({readiness.image.backend})</span>
            <span className="px-1.5 py-0.5 rounded bg-secondary text-foreground">{readiness.image.state}</span>
          </div>
          <p className="text-muted-foreground">
            Attestation: {readiness.image.attestation} · smoke: {readiness.image.smoke?.outcome || 'not_tested'}
          </p>
          {readiness.image.actionable_refusal && (
            <p className="text-muted-foreground">{readiness.image.actionable_refusal}</p>
          )}
        </div>
      </div>
      <p className="text-[11px] text-muted-foreground">
        Verify explicitly at $0 with <code>deepr capacity smoke-text --confirm</code> or{' '}
        <code>deepr capacity smoke-image --confirm</code>.
      </p>
    </section>
  )
}
