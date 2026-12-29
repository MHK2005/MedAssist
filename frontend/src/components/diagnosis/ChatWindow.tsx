import { useEffect, useRef, useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { Icon } from '@/components/ui/Icon'
import { MessageBubble } from '@/components/diagnosis/MessageBubble'
import { SuggestionChips } from '@/components/diagnosis/SuggestionChips'
import { TypingDots } from '@/components/diagnosis/TypingDots'
import type { ChatMessage, QuestionOption } from '@/types/diagnosis'

interface ChatWindowProps {
  messages: ChatMessage[]
  suggestions: QuestionOption[]
  isBusy: boolean
  isFinished: boolean
  onSend: (text: string) => void
}

export function ChatWindow({
  messages,
  suggestions,
  isBusy,
  isFinished,
  onSend,
}: ChatWindowProps) {
  const [draft, setDraft] = useState('')
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length, isBusy])

  function submit(event: FormEvent) {
    event.preventDefault()
    const text = draft.trim()
    if (!text || isBusy || isFinished) return
    setDraft('')
    onSend(text)
  }

  function pick(option: QuestionOption) {
    if (isBusy || isFinished) return
    onSend(option.label)
  }

  return (
    <div className="glass flex h-[32rem] flex-col overflow-hidden rounded-3xl">
      <div className="flex items-center gap-3 border-b border-ink-300 bg-accent-600/5 px-5 py-3">
        <span className="grad-bg flex size-9 items-center justify-center rounded-xl text-white">
          <Icon name="bot" className="size-5" />
        </span>
        <div>
          <p className="text-sm font-semibold">Symptom assistant</p>
          <p className="text-xs text-ink-600">Not a diagnosis. Answer one question at a time.</p>
        </div>
      </div>
      <div className="flex-1 space-y-3 overflow-y-auto p-4" role="log" aria-live="polite">
        {messages.map((message) => (
          <MessageBubble key={message.id} role={message.role} content={message.content} />
        ))}
        {isBusy && <TypingDots />}
        <div ref={endRef} />
      </div>

      {!isFinished && (
        <div className="space-y-3 border-t border-ink-300 bg-accent-600/5 p-4">
          <SuggestionChips options={suggestions} onPick={pick} disabled={isBusy} />

          <form onSubmit={submit} className="flex gap-2">
            <input
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Describe your symptoms…"
              aria-label="Your reply"
              disabled={isBusy}
              className="field flex-1 rounded-full px-4"
            />
            <Button type="submit" disabled={isBusy || draft.trim() === ''} className="rounded-full">
              <Icon name="send" className="size-4" />
              Send
            </Button>
          </form>
        </div>
      )}
    </div>
  )
}
