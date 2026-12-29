/** Floating button that opens the AI assistant on every page. Hidden until the assistant is switched on. */
import { useQuery } from '@tanstack/react-query'
import { MessageCircle, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'

import { AssistantChat } from '@/components/diagnosis/AssistantChat'
import { fetchAssistantStatus } from '@/services/assistant'

export function ChatWidget() {
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const status = useQuery({ queryKey: ['assistant-status'], queryFn: fetchAssistantStatus, staleTime: 5 * 60_000 })

  // A link inside the chat changes the page: close so the page can be seen.
  useEffect(() => setOpen(false), [pathname])

  // The assistant page already has the full chat, and a video call needs the screen.
  if (!status.data?.enabled || pathname === '/ai-diagnosis' || pathname.includes('/consultation/')) return null

  return (
    <>
      {open && (
        <div
          role="dialog"
          aria-label="MedAssist assistant"
          className="animate-rise fixed inset-x-3 bottom-20 top-20 z-40 sm:left-auto sm:right-5 sm:top-auto sm:h-[34rem] sm:max-h-[calc(100vh-7rem)] sm:w-96"
          onKeyDown={(event) => event.key === 'Escape' && setOpen(false)}
        >
          <AssistantChat compact />
        </div>
      )}
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-label={open ? 'Close the assistant' : 'Ask the MedAssist assistant'}
        className="grad-bg fixed bottom-4 right-4 z-40 flex size-14 items-center justify-center rounded-full text-white shadow-xl shadow-blue-900/30 transition-transform duration-200 hover:scale-105 sm:right-5"
      >
        {open ? <X className="size-6" /> : <MessageCircle className="size-6" />}
      </button>
    </>
  )
}
