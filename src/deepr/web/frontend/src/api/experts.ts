import apiClient from './client'
import type {
  CampaignReceipt,
  Claim,
  ConversationSummary,
  DecisionRecord,
  Expert,
  ExpertChat,
  ExpertHistoryDiffResponse,
  ExpertHistoryEvent,
  ExpertHistoryPackResponse,
  ExpertIdentityStage,
  ExpertLintReport,
  ExpertLoopStatusRollup,
  ExpertManifest,
  ExpertMemoryLifecycleStatus,
  ExpertPlaybooksResponse,
  ExpertPortraitReadiness,
  PlaybookStatus,
  ScoredGap,
  Skill,
  SourceValidation,
} from '../types'
import type { BrowserExpertChatRequestPayload } from '../lib/expert-chat-contract'
import { ApiRequestError } from '../lib/dashboard-auth'
import { parseExpertPerspective, parseExpertSources, parseExpertStudy } from '../lib/expert-perspective'
import { parseExpertFormation } from '../lib/expert-formation'

async function retainedRecord(name: string, route: string, key: string): Promise<unknown | null> {
  try {
    const response = await apiClient.get<Record<string, unknown>>(`/experts/${name}/${route}`)
    if (!(key in response.data)) throw new Error('The retained expert response is incomplete.')
    return response.data[key]
  } catch (error) {
    if (error instanceof ApiRequestError && error.status === 404) return null
    throw error
  }
}

export const expertsApi = {
  getFormation: async (name: string) => {
    const value = await retainedRecord(name, 'formation', 'formation')
    return value === null ? null : parseExpertFormation(value)
  },
  build: async (name: string) => {
    const response = await apiClient.post<{ started: boolean }>(`/experts/${name}/build`, {})
    return response.data
  },
  getPerspective: async (name: string) => {
    const value = await retainedRecord(name, 'hold', 'hold')
    return value === null ? null : parseExpertPerspective(value)
  },
  getStudy: async (name: string) => {
    const value = await retainedRecord(name, 'noticed', 'noticed')
    return value === null ? null : parseExpertStudy(value)
  },
  getSources: async (name: string) => {
    const value = await retainedRecord(name, 'corpus', 'corpus')
    return value === null ? null : parseExpertSources(value)
  },
  getLint: async (name: string) => {
    const response = await apiClient.get<ExpertLintReport>(`/experts/${name}/lint`)
    return response.data
  },
  getPlaybooks: async (name: string, status?: PlaybookStatus): Promise<ExpertPlaybooksResponse | null> => {
    try {
      const response = await apiClient.get<ExpertPlaybooksResponse>(`/experts/${name}/playbooks`, {
        params: status ? { status } : undefined,
      })
      return response.data
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 404) return null
      throw error
    }
  },
  getHistoryPack: async (
    name: string,
    params: { as_of: string; edge_type?: string; belief_ref?: string; limit?: number },
  ): Promise<ExpertHistoryPackResponse | null> => {
    try {
      const response = await apiClient.get<ExpertHistoryPackResponse>(`/experts/${name}/history-pack`, { params })
      return response.data
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 404) return null
      throw error
    }
  },
  getHistoryDiff: async (
    name: string,
    params: { from: string; to: string; edge_type?: string; belief_ref?: string },
  ): Promise<ExpertHistoryDiffResponse | null> => {
    try {
      const response = await apiClient.get<ExpertHistoryDiffResponse>(`/experts/${name}/history-diff`, { params })
      return response.data
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 404) return null
      throw error
    }
  },
  getCampaignStatus: async (manifest: string, params?: { wave?: number; status?: string }) => {
    const response = await apiClient.get<CampaignReceipt>('/fleet/campaign-status', {
      params: { manifest, ...params },
    })
    return response.data
  },
  getIdentityStage: async (name: string): Promise<ExpertIdentityStage | null> => {
    try {
      const response = await apiClient.get<{ identity_stage: ExpertIdentityStage }>(`/experts/${name}/identity-stage`)
      return response.data.identity_stage
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 404) return null
      throw error
    }
  },
  getPortraitReadiness: async (name: string): Promise<ExpertPortraitReadiness | null> => {
    try {
      const response = await apiClient.get<{ portrait_readiness: ExpertPortraitReadiness }>(
        `/experts/${name}/portrait-readiness`,
      )
      return response.data.portrait_readiness
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 404) return null
      throw error
    }
  },
  getMemoryStatus: async (name: string): Promise<ExpertMemoryLifecycleStatus | null> => {
    try {
      const response = await apiClient.get<{ memory_status: ExpertMemoryLifecycleStatus }>(
        `/experts/${name}/memory-status`,
      )
      return response.data.memory_status
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 404) return null
      throw error
    }
  },
  list: async () => {
    const response = await apiClient.get<{ experts: Expert[] }>('/experts')
    return response.data.experts
  },
  create: async (data: { name: string; description?: string; domain?: string; profile_only?: boolean }) => {
    const response = await apiClient.post<{ expert: Expert }>('/experts', data)
    return response.data.expert
  },
  get: async (name: string) => {
    const response = await apiClient.get<{ expert: Expert }>(`/experts/${name}`)
    return response.data.expert
  },
  chat: async (name: string, chatRequest: BrowserExpertChatRequestPayload, sessionId?: string) => {
    const response = await apiClient.post<{ response: ExpertChat }>(`/experts/${name}/chat`, {
      ...chatRequest,
      ...(sessionId && { session_id: sessionId }),
    })
    return response.data.response
  },
  getGaps: async (name: string) => {
    const response = await apiClient.get<{ gaps: ScoredGap[] }>(`/experts/${name}/gaps`)
    return response.data.gaps
  },
  getHistory: async (name: string) => {
    const response = await apiClient.get<{ events: ExpertHistoryEvent[] }>(`/experts/${name}/history`)
    return response.data.events
  },
  getLoopStatus: async (name: string, limit = 20) => {
    const response = await apiClient.get<{ loop_status: ExpertLoopStatusRollup }>(
      `/experts/${name}/loop-status`,
      { params: { limit } },
    )
    return response.data.loop_status
  },
  getManifest: async (name: string) => {
    const response = await apiClient.get<{ manifest: ExpertManifest }>(`/experts/${name}/manifest`)
    return response.data.manifest
  },
  getClaims: async (name: string, params?: { domain?: string; min_confidence?: number }) => {
    const response = await apiClient.get<{ claims: Claim[] }>(`/experts/${name}/claims`, { params })
    return response.data.claims
  },
  getDecisions: async (name: string, params?: { type?: string; job_id?: string; limit?: number }) => {
    const response = await apiClient.get<{ decisions: DecisionRecord[] }>(`/experts/${name}/decisions`, { params })
    return response.data.decisions
  },
  fillGaps: async (name: string, data: { consensus?: boolean; deep?: boolean; top?: number; budget?: number; validate_citations?: boolean; allow_metered_api?: boolean; confirm_metered_cost?: boolean }) => {
    const response = await apiClient.post<{ filled: number; total_gaps: number }>(`/experts/${name}/fill-gaps`, data)
    return response.data
  },
  getCitationValidations: async (name: string) => {
    const response = await apiClient.get<{ validations: SourceValidation[]; summary: Record<string, number | string[]> }>(`/experts/${name}/citation-validations`)
    return response.data
  },
  discoverGaps: async (name: string) => {
    const response = await apiClient.post<{ gaps: Record<string, unknown>[] }>(`/experts/${name}/discover-gaps`)
    return response.data.gaps
  },
  resolveConflicts: async (name: string, data?: { budget?: number }) => {
    const response = await apiClient.post<{ results: Record<string, unknown>[] }>(`/experts/${name}/resolve-conflicts`, data)
    return response.data.results
  },
  getSkills: async (name: string) => {
    const response = await apiClient.get<{ installed_skills: Skill[], available_skills: Skill[] }>(`/experts/${name}/skills`)
    return response.data
  },
  installSkill: async (name: string, skillName: string) => {
    const response = await apiClient.post<{ status: string }>(`/experts/${name}/skills/${skillName}`)
    return response.data
  },
  removeSkill: async (name: string, skillName: string) => {
    const response = await apiClient.delete<{ status: string }>(`/experts/${name}/skills/${skillName}`)
    return response.data
  },
  listConversations: async (name: string) => {
    const response = await apiClient.get<{ conversations: ConversationSummary[] }>(`/experts/${name}/conversations`)
    return response.data.conversations
  },
  getConversation: async (name: string, sessionId: string) => {
    const response = await apiClient.get<{ session_id: string; messages: { role: string; content: string; timestamp?: string }[]; summary: Record<string, unknown> }>(`/experts/${name}/conversations/${sessionId}`)
    return response.data
  },
  deleteConversation: async (name: string, sessionId: string) => {
    const response = await apiClient.delete<{ status: string }>(`/experts/${name}/conversations/${sessionId}`)
    return response.data
  },
  generatePortrait: async (name: string, options?: { provider?: string; force?: boolean; confirmMeteredCost?: boolean }) => {
    const response = await apiClient.post<{ portrait_url: string }>(`/experts/${name}/generate-portrait`, {
      ...(options?.provider && { provider: options.provider }),
      ...(options?.force && { force: true }),
      ...(options?.confirmMeteredCost && { confirm_metered_cost: true }),
    })
    return response.data
  },
}
