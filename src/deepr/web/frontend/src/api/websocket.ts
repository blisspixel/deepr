import { io, Socket } from 'socket.io-client'
import type { Job, CommandResult, ThoughtItem, PlanStep, ConfirmRequest } from '../types'
import type { BrowserExpertChatRequestPayload } from '../lib/expert-chat-contract'
import { loadDashboardToken } from '../lib/dashboard-auth'

const WS_URL = import.meta.env.VITE_WS_URL || `${window.location.protocol}//${window.location.host}`
const isDev = import.meta.env.DEV
export type WebSocketStatus = 'connected' | 'reconnecting' | 'unavailable'

class WebSocketClient {
  private socket: Socket | null = null
  private listeners: Map<string, Set<(data: any) => void>> = new Map()
  private _connected = false
  private _status: WebSocketStatus = 'reconnecting'

  get connected() {
    return this._connected
  }

  get status() {
    return this._status
  }

  private setStatus(status: WebSocketStatus) {
    this._status = status
    this._connected = status === 'connected'
    this.emit('ws_status', { connected: this._connected, status })
  }

  connect() {
    if (this.socket?.connected) return

    const token = loadDashboardToken()
    this.socket = io(WS_URL, {
      transports: ['polling', 'websocket'],
      reconnection: true,
      // Keep trying, more slowly: a restarted server should not need a page reload.
      reconnectionDelay: 1000,
      reconnectionDelayMax: 30000,
      reconnectionAttempts: Infinity,
      auth: token ? { token } : undefined,
    })

    this.socket.on('connect', () => {
      if (isDev) console.log('WebSocket connected')
      this.setStatus('connected')
      this.subscribeToJobs()
    })

    this.socket.on('disconnect', (reason) => {
      if (isDev) console.log('WebSocket disconnected')
      const terminal = reason === 'io client disconnect' || reason === 'io server disconnect'
      this.setStatus(terminal ? 'unavailable' : 'reconnecting')
    })

    this.socket.on('connect_error', () => {
      if (isDev) console.warn('WebSocket connection error')
      this.setStatus('reconnecting')
    })

    this.socket.io.on('reconnect_failed', () => {
      if (isDev) console.warn('WebSocket reconnection failed')
      this.setStatus('unavailable')
    })

    this.socket.on('job_created', (job: Job) => {
      this.emit('job_created', job)
    })

    this.socket.on('job_updated', (job: Job) => {
      this.emit('job_updated', job)
    })

    this.socket.on('job_completed', (job: Job) => {
      this.emit('job_completed', job)
    })

    this.socket.on('job_failed', (data: Job & { error?: string }) => {
      this.emit('job_failed', data)
    })

    this.socket.on('cost_warning', (warning: any) => {
      this.emit('cost_warning', warning)
    })

    this.socket.on('cost_exceeded', (exceeded: any) => {
      this.emit('cost_exceeded', exceeded)
    })
  }

  disconnect() {
    if (this.socket) {
      this.socket.disconnect()
      this.socket = null
    }
    this.listeners.clear()
  }

  subscribeToJobs(jobId?: string) {
    if (!this.socket?.connected) return

    const data = jobId ? { scope: 'job', job_id: jobId } : { scope: 'all' }
    this.socket.emit('subscribe_jobs', data)
  }

  unsubscribeFromJobs(jobId?: string) {
    if (!this.socket?.connected) return

    const data = jobId ? { scope: 'job', job_id: jobId } : { scope: 'all' }
    this.socket.emit('unsubscribe_jobs', data)
  }

  startChat(
    expertName: string,
    chatRequest: BrowserExpertChatRequestPayload,
    sessionId?: string,
  ) {
    if (!this.socket?.connected) return false
    this.socket.emit('chat_start', {
      expert_name: expertName,
      ...chatRequest,
      ...(sessionId && { session_id: sessionId }),
    })
    return true
  }

  stopChat() {
    if (!this.socket?.connected) return false
    this.socket.emit('chat_stop', {})
    return true
  }

  endChat() {
    if (!this.socket?.connected) return false
    this.socket.emit('chat_end', {})
    return true
  }

  onChatToken(callback: (data: { content: string }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_token', callback)
    return () => { this.socket?.off('chat_token', callback) }
  }

  onChatStatus(callback: (data: { status: string }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_status', callback)
    return () => { this.socket?.off('chat_status', callback) }
  }

  onChatToolStart(callback: (data: { tool: string; query: string }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_tool_start', callback)
    return () => { this.socket?.off('chat_tool_start', callback) }
  }

  onChatToolEnd(callback: (data: { tool: string; elapsed_ms: number }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_tool_end', callback)
    return () => { this.socket?.off('chat_tool_end', callback) }
  }

  onChatComplete(callback: (data: {
    id: string
    content: string
    session_id: string
    cost: number
    tool_calls: { tool: string; query: string }[]
    follow_ups?: string[]
    confidence?: number
    mode?: string
  }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_complete', callback)
    return () => { this.socket?.off('chat_complete', callback) }
  }

  onChatError(callback: (data: { error: string; error_code?: string; retryable?: boolean }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_error', callback)
    return () => { this.socket?.off('chat_error', callback) }
  }

  onChatCancelled(callback: (data: {
    status: 'cancelled'
    provider_cancel_status: string
    cost_status: string
  }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_cancelled', callback)
    return () => { this.socket?.off('chat_cancelled', callback) }
  }

  // --- Agentic chat events ---

  sendCommand(command: string) {
    if (!this.socket?.connected) return false
    this.socket.emit('chat_command', { command })
    return true
  }

  onCommandResult(callback: (data: CommandResult) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_command_result', callback)
    return () => { this.socket?.off('chat_command_result', callback) }
  }

  onChatThought(callback: (data: ThoughtItem) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_thought', callback)
    return () => { this.socket?.off('chat_thought', callback) }
  }

  sendCompact() {
    if (!this.socket?.connected) return
    this.socket.emit('chat_compact', {})
  }

  onCompactSuggest(callback: (data: { message_count: number; token_estimate: number }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_compact_suggest', callback)
    return () => { this.socket?.off('chat_compact_suggest', callback) }
  }

  onCompactDone(callback: (data: { original_messages?: number; summary_length?: number; error?: string }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_compact_done', callback)
    return () => { this.socket?.off('chat_compact_done', callback) }
  }

  onChatConfirmRequest(callback: (data: ConfirmRequest) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_confirm_request', callback)
    return () => { this.socket?.off('chat_confirm_request', callback) }
  }

  sendConfirmResponse(requestId: string, approved: boolean) {
    if (!this.socket?.connected) return
    this.socket.emit('chat_confirm_response', { request_id: requestId, approved })
  }

  onChatPlan(callback: (data: { query: string; steps: PlanStep[] }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_plan', callback)
    return () => { this.socket?.off('chat_plan', callback) }
  }

  onChatPlanStep(callback: (data: { id: number; title: string; status: string }) => void) {
    if (!this.socket) return () => {}
    this.socket.on('chat_plan_step', callback)
    return () => { this.socket?.off('chat_plan_step', callback) }
  }

  on(event: string, callback: (data: any) => void) {
    if (!this.listeners.has(event)) {
      this.listeners.set(event, new Set())
    }
    this.listeners.get(event)!.add(callback)

    // Return cleanup function
    return () => {
      const callbacks = this.listeners.get(event)
      if (callbacks) {
        callbacks.delete(callback)
        if (callbacks.size === 0) {
          this.listeners.delete(event)
        }
      }
    }
  }

  private emit(event: string, data: any) {
    const callbacks = this.listeners.get(event)
    if (callbacks) {
      callbacks.forEach((callback) => callback(data))
    }
  }
}

export const wsClient = new WebSocketClient()
