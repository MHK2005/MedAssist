import { useCallback, useState } from 'react'

import * as api from '@/services/diagnosis'
import type { Assessment, ChatMessage, Emergency, QuestionOption, Turn } from '@/types/diagnosis'

let messageCounter = 0
function nextId(): string {
  messageCounter += 1
  return `m${messageCounter}`
}

/**
 * Owns one assessment conversation.
 *
 * All reasoning lives on the server. This hook holds transcript, pending
 * suggestions, and the finished result. It never decides what to ask, and
 * it never scores anything, which is why swapping the engine in Phase 3
 * does not touch this file.
 */
export function useDiagnosisSession() {
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [suggestions, setSuggestions] = useState<QuestionOption[]>([])
  const [emergency, setEmergency] = useState<Emergency | null>(null)
  const [assessment, setAssessment] = useState<Assessment | null>(null)
  const [isBusy, setIsBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const applyTurn = useCallback(async (turn: Turn) => {
    setSessionId(turn.session_id)
    setMessages((current) => [
      ...current,
      { id: nextId(), role: 'assistant', content: turn.assistant_message },
    ])
    setSuggestions(turn.suggestions)

    if (turn.emergency) {
      setEmergency(turn.emergency)
      return
    }
    if (turn.is_complete) {
      setAssessment(await api.fetchResult(turn.session_id))
    }
  }, [])

  const start = useCallback(async () => {
    setIsBusy(true)
    setError(null)
    setMessages([])
    setSuggestions([])
    setEmergency(null)
    setAssessment(null)

    try {
      await applyTurn(await api.startSession())
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not start the assessment.')
    } finally {
      setIsBusy(false)
    }
  }, [applyTurn])

  const send = useCallback(
    async (text: string) => {
      if (!sessionId) return
      setMessages((current) => [...current, { id: nextId(), role: 'user', content: text }])
      setSuggestions([])
      setIsBusy(true)
      setError(null)

      try {
        await applyTurn(await api.sendMessage(sessionId, text))
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : 'Could not send that message.')
      } finally {
        setIsBusy(false)
      }
    },
    [sessionId, applyTurn],
  )

  const finishEarly = useCallback(async () => {
    if (!sessionId) return
    setIsBusy(true)
    try {
      setAssessment(await api.completeSession(sessionId))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not finish the assessment.')
    } finally {
      setIsBusy(false)
    }
  }, [sessionId])

  return {
    sessionId,
    messages,
    suggestions,
    emergency,
    assessment,
    isBusy,
    error,
    isFinished: emergency !== null || assessment !== null,
    start,
    send,
    finishEarly,
  }
}
