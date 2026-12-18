/**
 * Says why a page could not load, from what the server actually answered.
 *
 * A missing record, a refused request and an unreachable server are different
 * situations with different next steps. Reporting all three as a connection
 * problem sends the person to restart a server that is running.
 */
export interface LoadFailure {
  kind: 'missing' | 'refused' | 'server' | 'unreachable'
  title: string
  detail: string
  /** Retrying can only help when the answer might change. */
  canRetry: boolean
}

interface ErrorLike {
  status?: number | null
  hasResponse?: boolean
  message?: string
}

export function describeLoadFailure(error: unknown, noun: string): LoadFailure {
  const shape: ErrorLike = typeof error === 'object' && error !== null ? (error as ErrorLike) : {}
  const status = typeof shape.status === 'number' ? shape.status : null
  const said = typeof shape.message === 'string' && shape.message !== 'An error occurred' ? shape.message.trim() : ''

  if (status === 404) {
    return {
      kind: 'missing',
      title: `This ${noun} was not found`,
      detail: `It may have been removed, or the link may be wrong. The server is running.`,
      canRetry: false,
    }
  }
  if (status !== null && status >= 400 && status < 500) {
    return {
      kind: 'refused',
      title: `The server refused to load this ${noun}`,
      detail: said || `The request was not accepted (status ${status}).`,
      canRetry: status === 408 || status === 429,
    }
  }
  if (status !== null || shape.hasResponse) {
    return {
      kind: 'server',
      title: `The server could not load this ${noun}`,
      detail: said || 'The server reported an error. Its log has the details.',
      canRetry: true,
    }
  }
  return {
    kind: 'unreachable',
    title: `Unable to reach the server`,
    detail: `This ${noun} will appear once the server is running.`,
    canRetry: true,
  }
}
