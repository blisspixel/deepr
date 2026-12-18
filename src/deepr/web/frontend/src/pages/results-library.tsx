import { useState, useEffect } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { resultsApi } from '@/api/results'
import { cn, formatCurrency, formatRelativeTime, truncateText } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  FileText,
  Grid3X3,
  List,
  Users,
  Search,
} from 'lucide-react'
import { CardGridSkeleton } from '@/components/ui/skeleton'

type ViewMode = 'grid' | 'list'

function previewText(content: string, maxLength: number): string {
  const cleaned = (content || '')
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/https?:\/\/\S+/g, '')
    .replace(/[#*`>_~]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
  return truncateText(cleaned, maxLength)
}

export default function ResultsLibrary() {
  const [viewMode, setViewMode] = useState<ViewMode>('grid')
  const [searchQuery, setSearchQuery] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [sortBy, setSortBy] = useState('date')
  const [page, setPage] = useState(0)
  const pageSize = 12

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchQuery)
      setPage(0)
    }, 300)
    return () => clearTimeout(timer)
  }, [searchQuery])

  const { data: resultsData, isLoading, isError, refetch } = useQuery({
    queryKey: ['results', 'list', debouncedSearch, sortBy, page],
    queryFn: () => resultsApi.list({
      search: debouncedSearch || undefined,
      sort_by: sortBy,
      limit: pageSize,
      offset: page * pageSize,
    }),
    // Keep the current page on screen while the next one loads.
    placeholderData: keepPreviousData,
    refetchInterval: 10000,
  })

  const results = resultsData?.results || []
  const total = resultsData?.total ?? results.length
  const totalPages = Math.ceil(total / pageSize)

  // Results can be removed while a later page is open. Step back to the last
  // page that exists instead of showing an empty list with no way out.
  useEffect(() => {
    if (resultsData && totalPages > 0 && page > totalPages - 1) setPage(totalPages - 1)
  }, [resultsData, totalPages, page])

  if (isError) {
    return (
      <div role="alert" className="flex flex-col items-center justify-center min-h-[60vh] p-4 text-center">
        <AlertTriangle className="w-10 h-10 text-muted-foreground/40 mb-3" />
        <p className="text-lg font-medium text-foreground mb-1">Unable to load results</p>
        <p className="text-sm text-muted-foreground mb-4">
          The server could not return the result library. This does not mean there are no saved reports.
        </p>
        <button
          onClick={() => refetch()}
          className="px-4 py-2 bg-primary text-primary-foreground rounded-lg text-sm font-medium hover:bg-primary-hover transition-colors"
        >
          Retry
        </button>
      </div>
    )
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-foreground">Results</h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            {isLoading ? 'Loading results...' : `${total} result${total !== 1 ? 's' : ''}`}
          </p>
        </div>
        <Button asChild variant="outline"><Link to="/experts"><Users className="w-4 h-4" />Explore Experts</Link></Button>
      </div>

      {/* Toolbar */}
      <div className="flex flex-col sm:flex-row gap-3">
        {/* Search */}
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <Input
            type="text"
            placeholder="Search results..."
            aria-label="Search research results"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-9"
          />
        </div>

        {/* Sort */}
        <Select value={sortBy} onValueChange={(v) => { setSortBy(v); setPage(0) }}>
          <SelectTrigger aria-label="Sort results" className="w-full sm:w-[160px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="date">Newest First</SelectItem>
            <SelectItem value="cost">Highest Cost</SelectItem>
            <SelectItem value="model">Model</SelectItem>
          </SelectContent>
        </Select>

        {/* View Toggle */}
        <div role="group" aria-label="Results view" className="flex w-fit gap-1 rounded-lg bg-secondary p-1">
          <button
            type="button"
            onClick={() => setViewMode('grid')}
            aria-label="Grid view"
            aria-pressed={viewMode === 'grid'}
            className={cn(
              'inline-flex h-11 w-11 items-center justify-center rounded-md transition-all focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring',
              viewMode === 'grid' ? 'bg-background shadow-xs text-foreground' : 'text-muted-foreground'
            )}
          >
            <Grid3X3 className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => setViewMode('list')}
            aria-label="List view"
            aria-pressed={viewMode === 'list'}
            className={cn(
              'inline-flex h-11 w-11 items-center justify-center rounded-md transition-all focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring',
              viewMode === 'list' ? 'bg-background shadow-xs text-foreground' : 'text-muted-foreground'
            )}
          >
            <List className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Content */}
      {isLoading ? (
        <div role="status" aria-label="Loading results"><CardGridSkeleton /></div>
      ) : results.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <FileText className="w-10 h-10 text-muted-foreground/40 mb-3" />
          <h2 className="text-base font-medium text-foreground mb-1">{debouncedSearch ? 'No matching results' : 'No saved reports yet'}</h2>
          <p className="max-w-md text-sm text-muted-foreground mb-4">
            {debouncedSearch ? `No reports match "${debouncedSearch}". Try another search or clear the filter.` : 'Completed research reports appear here. You can start by inspecting your local experts and their evidence.'}
          </p>
          {debouncedSearch ? (
            <Button variant="outline" onClick={() => { setSearchQuery(''); setDebouncedSearch(''); setPage(0) }}>Clear search</Button>
          ) : (
            <Button asChild><Link to="/experts">Explore Experts</Link></Button>
          )}
        </div>
      ) : viewMode === 'grid' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {results.map((result) => (
            <Link
              key={result.id}
              to={`/results/${result.id}`}
              className="rounded-lg border bg-card hover:border-primary/20 hover:shadow-md transition-all group focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring"
            >
              <div className="p-4 space-y-3">
                <p className="text-sm font-medium text-foreground line-clamp-2 group-hover:text-primary transition-colors">
                  {result.prompt}
                </p>
                <p className="text-xs text-muted-foreground line-clamp-2">
                  {previewText(result.content, 150)}
                </p>
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground pt-2 border-t">
                  <span className="px-1.5 py-0.5 bg-secondary rounded text-[10px] font-medium">{result.model}</span>
                  <span>{formatCurrency(result.cost)}</span>
                  {result.citations_count > 0 && (
                    <span>{result.citations_count} {result.citations_count === 1 ? 'link' : 'links'}</span>
                  )}
                  {result.completed_at && <span className="ml-auto">{formatRelativeTime(result.completed_at)}</span>}
                </div>
              </div>
            </Link>
          ))}
        </div>
      ) : (
        <div className="rounded-lg border bg-card divide-y">
          {results.map((result) => (
            <Link
              key={result.id}
              to={`/results/${result.id}`}
              className="p-4 flex items-start gap-4 hover:bg-accent/50 transition-colors focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
            >
              <div className="flex-1 min-w-0 space-y-1">
                <p className="text-sm font-medium text-foreground line-clamp-2 break-words">{result.prompt}</p>
                <p className="text-xs text-muted-foreground line-clamp-1">
                  {previewText(result.content, 200)}
                </p>
                <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                  <span className="px-1.5 py-0.5 bg-secondary rounded text-[10px] font-medium">{result.model}</span>
                  <span>{formatCurrency(result.cost)}</span>
                  {result.citations_count > 0 && <span>{result.citations_count} {result.citations_count === 1 ? 'link' : 'links'}</span>}
                  {result.completed_at && <span>{formatRelativeTime(result.completed_at)}</span>}
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between">
          <p className="text-xs text-muted-foreground">
            Showing {page * pageSize + 1}-{Math.min((page + 1) * pageSize, total)} of {total}
          </p>
          <div className="flex items-center gap-1">
            <Button
              variant="outline"
              size="icon"
              className="h-10 w-10"
              aria-label="Previous results page"
              disabled={page === 0}
              onClick={() => setPage(p => p - 1)}
            >
              <ChevronLeft className="w-4 h-4" />
            </Button>
            {Array.from({ length: Math.min(totalPages, 5) }, (_, i) => {
              const start = Math.max(0, Math.min(page - 2, totalPages - 5))
              const pageNum = start + i
              return (
                <Button
                  key={pageNum}
                  variant={pageNum === page ? 'default' : 'outline'}
                  size="icon"
                  className="h-10 w-10 text-xs"
                  aria-label={`Go to results page ${pageNum + 1}`}
                  aria-current={pageNum === page ? 'page' : undefined}
                  onClick={() => setPage(pageNum)}
                >
                  {pageNum + 1}
                </Button>
              )
            })}
            <Button
              variant="outline"
              size="icon"
              className="h-10 w-10"
              aria-label="Next results page"
              disabled={page >= totalPages - 1}
              onClick={() => setPage(p => p + 1)}
            >
              <ChevronRight className="w-4 h-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
