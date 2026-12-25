import apiClient from './client'
import type { Config } from '../types'
import type { LocalReadinessReport } from '../components/local-readiness-card'

export const configApi = {
  // Get current configuration
  get: async () => {
    const response = await apiClient.get<{ config: Config }>('/config')
    return response.data.config
  },

  // Update configuration
  update: async (updates: Partial<Config>) => {
    const response = await apiClient.patch<{ config: Config }>('/config', updates)
    return response.data.config
  },

  // Test API connection
  testConnection: async (provider: 'openai' | 'azure') => {
    const response = await apiClient.post<{ success: boolean; message: string }>(
      '/config/test-connection',
      { provider }
    )
    return response.data
  },

  // Load demo data (experts + sample jobs)
  loadDemo: async () => {
    const response = await apiClient.post<{ success: boolean; created_jobs: number; errors: string[] }>(
      '/demo/load',
      { confirm: 'DELETE_ALL_DATA' }
    )
    return response.data
  },

  // Clear all demo/job data
  clearDemo: async () => {
    const response = await apiClient.post<{ success: boolean; cleared_jobs: number; errors: string[] }>(
      '/demo/clear',
      { confirm: 'DELETE_ALL_DATA' }
    )
    return response.data
  },
}

export const healthApi = {
  get: async () => {
    const response = await apiClient.get<{ version: string }>('/health')
    return response.data
  },
}

export const capacityReadinessApi = {
  getLocalReadiness: async () => {
    const response = await apiClient.get<{ readiness: LocalReadinessReport }>('/capacity/local-readiness')
    return response.data.readiness
  },
}
