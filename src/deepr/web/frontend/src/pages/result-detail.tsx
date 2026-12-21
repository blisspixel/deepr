import { useState, useEffect, useRef } from 'react'
import { LoadFailure } from '@/components/ui/load-failure'
import { Link, useParams, useNavigate } from 'react-router'
import { useQuery, useMutation } from '@tanstack/react-query'
import { resultsApi } from '@/api/results'
import { MarkdownMessage } from '@/components/chat/markdown-message'
import { cn, formatCurrency } from '@/lib/utils'
import { toast } from 'sonner'
import {
  Activity,
  ArrowLeft,
  BookOpen,
  Check,
  ChevronDown,
  Clock,
  ClipboardCopy,
  Code2,
  DollarSign,
  Download,
  ExternalLink,
  FileText,
  Hash,
  Search,
} from 'lucide-react'
import { DetailSkeleton } from '@/components/ui/skeleton'

/** Return hostname for safe (http/https) URLs, or null for unsafe schemes. */
function safeHostname(url: string): string | null {
  try {
    const parsed = new URL(url)
    if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
      return parsed.hostname
    }
    return null
  } catch {
    return null
  }
}

/** Sanitize a URL: only allow http/https schemes. */
function safeHref(url: string): string | undefined {
  try {
    const parsed = new URL(url)
    if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
      return url
    }
    return undefined
  } catch {
    return undefined
  }
}

export default function ResultDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [showRaw, setShowRaw] = useState(false)
  const [showExport, setShowExport] = useState(false)
  const [showMobileCitations, setShowMobileCitations] = useState(false)
  const [activeCitation, setActiveCitation] = useState<number | null>(null)
  const [copied, setCopied] = useState(false)
  const exportRef = useRef<HTMLDivElement>(null)

  // Close export dropdown on click outside or Escape key
  useEffect(() => {
    if (!showExport) return
    const handleClick = (e: MouseEvent) => {
      if (exportRef.current && !exportRef.current.contains(e.target as Node)) {
        setShowExport(false)
      }
    }
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setShowExport(false)
    }
    document.addEventListener('mousedown', handleClick)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handleClick)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [showExport])

  const { data: result, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['results', 'detail', id],
    queryFn: () => resultsApi.getById(id!),
    enabled: !!id,
  })

  const exportMutation = useMutation({
    mutationFn: (format: 'markdown' | 'json') => resultsApi.export(id!, format),
    onSuccess: (blob, format) => {
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `result-${id}.${format === 'markdown' ? 'md' : format}`
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(url)
      document.body.removeChild(a)
      setShowExport(false)
      toast.success(`Exported as ${format.toUpperCase()}`)
    },
    onError: () => {
      toast.error('Export failed')
    },
  })

  if (isLoading) return <DetailSkeleton />

  if (isError) {
    return <LoadFailure error={error} noun="result" onRetry={() => refetch()} back={{ to: '/results', label: 'Back to results' }} />
  }

  if (!result) {
    return (
      <div className="flex flex-col items-center justify-center h-[60vh] text-center">
        <FileText className="w-10 h-10 text-muted-foreground/40 mb-3" />
        <p className="text-lg font-medium text-foreground mb-1">Result not found</p>
        <p className="text-sm text-muted-foreground mb-4">This result doesn't exist or was deleted.</p>
        <button onClick={() => navigate('/results')} className="px-4 py-2 bg-primary text-primary-foreground rounded-lg text-sm font-medium">
          Back to Results
        </button>
      </div>
    )
  }

  return (
    <div className="flex flex-col lg:flex-row h-full min-h-0 animate-fade-in">
      {/* Main content */}
      <div className="flex-1 min-h-0 overflow-auto p-6 space-y-6">
        {/* Header */}
        <div className="space-y-3">
          <button
            onClick={() => navigate('/results')}
            className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            Results
          </button>

          <h1 className="text-xl font-semibold text-foreground line-clamp-3 break-words" title={result.title || result.prompt}>
            {result.title || result.prompt}
          </h1>

          <div className="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
            <span className="px-2 py-0.5 bg-secondary rounded text-xs font-medium">{result.model}</span>
            <span className="inline-flex items-center gap-1">
              <DollarSign className="w-3.5 h-3.5" />
              {formatCurrency(result.cost)}
            </span>
            <span className="inline-flex items-center gap-1">
              <BookOpen className="w-3.5 h-3.5" />
              {result.citations_count} {result.citations_count === 1 ? 'link' : 'links'}
            </span>
            <span className="inline-flex items-center gap-1">
              <Clock className="w-3.5 h-3.5" />
              {new Date(result.completed_at).toLocaleDateString()}
            </span>
          </div>
        </div>

        {/* View toggle + Actions */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div role="group" aria-label="View format" className="flex gap-1 p-1 bg-secondary rounded-lg">
            <button
              type="button"
              aria-pressed={!showRaw}
              onClick={() => setShowRaw(false)}
              className={cn(
                'px-3 py-1 rounded-md text-xs font-medium transition-all inline-flex items-center gap-1.5',
                !showRaw ? 'bg-background shadow-xs text-foreground' : 'text-muted-foreground'
              )}
            >
              <BookOpen className="w-3.5 h-3.5" />
              Formatted
            </button>
            <button
              type="button"
              aria-pressed={showRaw}
              onClick={() => setShowRaw(true)}
              className={cn(
                'px-3 py-1 rounded-md text-xs font-medium transition-all inline-flex items-center gap-1.5',
                showRaw ? 'bg-background shadow-xs text-foreground' : 'text-muted-foreground'
              )}
            >
              <Code2 className="w-3.5 h-3.5" />
              Raw
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                navigator.clipboard.writeText(result.content).then(() => {
                  setCopied(true)
                  toast.success('Copied to clipboard')
                  setTimeout(() => setCopied(false), 2000)
                }).catch(() => {
                  toast.error('Failed to copy')
                })
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 border rounded-lg text-xs font-medium text-foreground hover:bg-accent transition-colors"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-success" /> : <ClipboardCopy className="w-3.5 h-3.5" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
            <div className="relative" ref={exportRef}>
              <button
                type="button"
                aria-expanded={showExport}
                aria-haspopup="menu"
                onClick={() => setShowExport(!showExport)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-primary text-primary-foreground hover:bg-primary-hover transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                Export
                <ChevronDown className="w-3 h-3" />
              </button>
              {showExport && (
                <div role="menu" className="absolute right-0 mt-1 w-40 bg-popover border rounded-lg shadow-lg z-10 py-1">
                  {(['markdown', 'json'] as const).map((format) => (
                    <button
                      key={format}
                      type="button"
                      role="menuitem"
                      onClick={() => exportMutation.mutate(format)}
                      disabled={exportMutation.isPending}
                      className="w-full px-3 py-1.5 text-left text-sm hover:bg-accent transition-colors"
                    >
                      {format.toUpperCase()}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {result.has_trace && (
              <Link
                to={`/traces/${encodeURIComponent(result.id)}`}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 border rounded-lg text-xs font-medium text-foreground hover:bg-accent transition-colors"
              >
                <Activity className="w-3.5 h-3.5" />
                View Trace
              </Link>
            )}
            <button
              onClick={() => navigate(`/research?prompt=${encodeURIComponent(`Follow-up: ${result.prompt.slice(0, 500)}`)}`)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 border rounded-lg text-xs font-medium text-foreground hover:bg-accent transition-colors"
            >
              <Search className="w-3.5 h-3.5" />
              New Research
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="rounded-lg border bg-card p-6">
          {!result.content ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <FileText className="w-8 h-8 text-muted-foreground/30 mb-2" />
              <p className="text-sm font-medium text-muted-foreground">No report content available</p>
              <p className="text-xs text-muted-foreground/70 mt-1">The report may still be processing or was not saved.</p>
            </div>
          ) : showRaw ? (
            <pre className="whitespace-pre-wrap font-mono text-sm text-foreground overflow-x-auto">
              {result.content}
            </pre>
          ) : (
            <MarkdownMessage content={result.content} />
          )}
        </div>
      </div>

      {/* Mobile citations toggle */}
      {result.citations && result.citations.length > 0 && (
        <div className="lg:hidden border-l-0 border-t">
          <button
            onClick={() => setShowMobileCitations(!showMobileCitations)}
            className="w-full px-4 py-2.5 flex items-center justify-between text-sm text-muted-foreground hover:text-foreground transition-colors"
          >
            <span className="font-medium">Citations ({result.citations.length})</span>
            <ChevronDown className={cn('w-4 h-4 transition-transform', showMobileCitations && 'rotate-180')} />
          </button>
          {showMobileCitations && (
            <div className="px-4 pb-4 space-y-2 animate-fade-in">
              {result.citations.map((citation, index) => (
                <div key={index} className="p-3 rounded-lg border text-sm">
                  <p className="font-medium text-foreground text-xs">{citation.title}</p>
                  {citation.url && safeHref(citation.url) && (
                    <a href={safeHref(citation.url)} target="_blank" rel="noopener noreferrer" className="text-[10px] text-primary hover:underline inline-flex items-center gap-0.5 mt-0.5">
                      <ExternalLink className="w-2.5 h-2.5" />
                      {safeHostname(citation.url) ?? 'link'}
                    </a>
                  )}
                  {citation.snippet && (
                    <p className="text-xs text-muted-foreground mt-1.5">{citation.snippet}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Sidebar (desktop) */}
      <div className="hidden lg:block w-80 border-l overflow-auto p-4 space-y-6">
        {/* Citations */}
        {result.citations && result.citations.length > 0 && (
          <div className="space-y-3">
            <h3 className="text-sm font-semibold text-foreground uppercase tracking-wider">
              Citations ({result.citations.length})
            </h3>
            <div className="space-y-2">
              {result.citations.map((citation, index) => (
                <div
                  key={index}
                  className={cn(
                    'p-3 rounded-lg border text-sm transition-colors',
                    activeCitation === index ? 'border-primary bg-primary/5' : 'hover:bg-accent/50'
                  )}
                >
                  <button
                    type="button"
                    aria-expanded={activeCitation === index}
                    onClick={() => setActiveCitation(activeCitation === index ? null : index)}
                    className="w-full text-left flex items-start gap-2 focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring rounded"
                  >
                    <span className="shrink-0 w-5 h-5 bg-primary/10 text-primary rounded text-[10px] font-semibold flex items-center justify-center">
                      {index + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="font-medium text-foreground text-xs line-clamp-2">{citation.title}</p>
                    </div>
                  </button>
                  <div className="pl-7">
                    {citation.url && safeHref(citation.url) && (
                      <a
                        href={safeHref(citation.url)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[10px] text-primary hover:underline inline-flex items-center gap-0.5 mt-0.5"
                      >
                        <ExternalLink className="w-2.5 h-2.5" />
                        {safeHostname(citation.url) ?? 'link'}
                      </a>
                    )}
                    {activeCitation === index && citation.snippet && (
                      <p className="text-xs text-muted-foreground mt-2">{citation.snippet}</p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Metadata */}
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-foreground uppercase tracking-wider">Metadata</h3>
          <div className="space-y-2">
            {[
              { label: 'Job ID', value: result.id.slice(0, 12) + '...', icon: Hash },
              { label: 'Model', value: result.model, icon: FileText },
              { label: 'Cost', value: formatCurrency(result.cost), icon: DollarSign },
              { label: 'Completed', value: new Date(result.completed_at).toLocaleString(), icon: Clock },
              { label: 'Content', value: `${(result.content.length / 1000).toFixed(1)}k chars`, icon: BookOpen },
              { label: 'Web Search', value: result.enable_web_search ? 'Enabled' : 'Disabled', icon: Search },
            ].map((item) => (
              <div key={item.label} className="flex items-center justify-between text-xs">
                <span className="inline-flex items-center gap-1.5 text-muted-foreground">
                  <item.icon className="w-3 h-3" />
                  {item.label}
                </span>
                <span className="text-foreground font-medium">{item.value}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Tags */}
        {result.tags && result.tags.length > 0 && (
          <div className="space-y-3">
            <h3 className="text-sm font-semibold text-foreground uppercase tracking-wider">Tags</h3>
            <div className="flex flex-wrap gap-1">
              {result.tags.map((tag) => (
                <span key={tag} className="px-2 py-0.5 bg-secondary rounded text-xs text-muted-foreground">
                  {tag}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
