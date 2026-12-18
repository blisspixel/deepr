import { Link } from 'react-router'
import { AlertTriangle, SearchX } from 'lucide-react'
import { describeLoadFailure } from '@/lib/load-failure'

interface LoadFailureProps {
  error: unknown
  /** Singular, lower case: "job", "result", "expert". */
  noun: string
  onRetry: () => void
  back: { to: string; label: string }
}

export function LoadFailure({ error, noun, onRetry, back }: LoadFailureProps) {
  const failure = describeLoadFailure(error, noun)
  const Icon = failure.kind === 'missing' ? SearchX : AlertTriangle
  return (
    <div role="alert" className="flex flex-col items-center justify-center min-h-[60vh] p-4 text-center">
      <Icon className="w-10 h-10 text-muted-foreground/40 mb-3" aria-hidden="true" />
      <p className="text-lg font-medium text-foreground mb-1">{failure.title}</p>
      <p className="text-sm text-muted-foreground mb-4 max-w-md">{failure.detail}</p>
      <div className="flex items-center gap-2">
        {failure.canRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="px-4 py-2 bg-primary text-primary-foreground rounded-lg text-sm font-medium hover:bg-primary-hover transition-colors"
          >
            Retry
          </button>
        )}
        <Link
          to={back.to}
          className="px-4 py-2 border rounded-lg text-sm font-medium text-foreground hover:bg-accent transition-colors"
        >
          {back.label}
        </Link>
      </div>
    </div>
  )
}
