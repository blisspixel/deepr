import type { CampaignReceipt } from '@/types'

export function CampaignReviewCard({ receipt }: { receipt: CampaignReceipt }) {
  return (
    <section aria-label="Campaign review receipt" className="rounded-xl border bg-card p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-foreground">{receipt.title}</h2>
          <p className="text-xs text-muted-foreground">
            Read-only receipt ({receipt.campaign_id}) · {receipt.declared_lanes} declared lanes · ${receipt.cost_usd.toFixed(2)} · launches workers: no
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5 text-xs">
          {Object.entries(receipt.counts_by_status).map(([status, count]) => (
            <span key={status} className="px-2 py-0.5 rounded bg-secondary text-muted-foreground">
              {status}: {count}
            </span>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b text-left text-muted-foreground">
              <th className="py-1.5 pr-3">Wave</th>
              <th className="py-1.5 pr-3">Expert</th>
              <th className="py-1.5 pr-3">Status</th>
              <th className="py-1.5 pr-3">Stage</th>
              <th className="py-1.5 pr-3">Corpus (Study/Now)</th>
              <th className="py-1.5 pr-3">Cost</th>
            </tr>
          </thead>
          <tbody>
            {receipt.lanes.map((lane) => (
              <tr key={`${lane.wave}-${lane.expert_id}`} className="border-b last:border-0">
                <td className="py-1.5 pr-3 tabular-nums">{lane.wave}</td>
                <td className="py-1.5 pr-3 font-medium text-foreground">{lane.expert_id}</td>
                <td className="py-1.5 pr-3">{lane.status}</td>
                <td className="py-1.5 pr-3">{lane.stage}</td>
                <td className="py-1.5 pr-3 tabular-nums">
                  {lane.corpus_at_study.source_count}/{lane.corpus_current.active_source_count}
                </td>
                <td className="py-1.5 pr-3 tabular-nums">${lane.cost_usd.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
