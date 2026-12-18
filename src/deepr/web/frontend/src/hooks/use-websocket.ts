import { useEffect } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { jobsApi } from '@/api/jobs'
import { wsClient } from '@/api/websocket'
import { useNotificationStore } from '@/stores/notification-store'
import type { Job } from '@/types'

export function useJobWebSocket() {
  const queryClient = useQueryClient()
  const { setFailedJobCount } = useNotificationStore()

  // The server counts failed jobs. A page of the list, or a tally of socket
  // events, is not the number of failed jobs.
  const { data: failedJobs } = useQuery({
    queryKey: ['jobs', 'failed-count'],
    queryFn: () => jobsApi.list({ status: 'failed', limit: 1 }),
    refetchInterval: 60000,
  })
  useEffect(() => {
    if (typeof failedJobs?.total === 'number') setFailedJobCount(failedJobs.total)
  }, [failedJobs, setFailedJobCount])

  useEffect(() => {
    const cleanups = [
      wsClient.on('job_created', (_job: Job) => {
        queryClient.invalidateQueries({ queryKey: ['jobs'] })
      }),
      wsClient.on('job_updated', (job: Job) => {
        queryClient.invalidateQueries({ queryKey: ['jobs'] })
        queryClient.invalidateQueries({ queryKey: ['jobs', job.id] })
      }),
      wsClient.on('job_completed', (_job: Job) => {
        queryClient.invalidateQueries({ queryKey: ['jobs'] })
        queryClient.invalidateQueries({ queryKey: ['results'] })
        queryClient.invalidateQueries({ queryKey: ['cost'] })
      }),
      wsClient.on('job_failed', () => {
        queryClient.invalidateQueries({ queryKey: ['jobs'] })
      }),
      wsClient.on('cost_warning', () => {
        queryClient.invalidateQueries({ queryKey: ['cost'] })
      }),
    ]
    return () => {
      cleanups.forEach(cleanup => cleanup())
    }
  }, [queryClient])
}

export function useJobSubscription(jobId: string) {
  useEffect(() => {
    wsClient.subscribeToJobs(jobId)
    return () => wsClient.unsubscribeFromJobs(jobId)
  }, [jobId])
}
