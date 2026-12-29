import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Icon } from '@/components/ui/Icon'
import { Stars } from '@/components/ui/Stars'
import { TypingDots } from '@/components/diagnosis/TypingDots'
import { ApiError } from '@/services/apiClient'
import { sendChat, type ChatTurn, type DoctorCard } from '@/services/assistant'
import { cn } from '@/utils/cn'
import { formatFee } from '@/utils/format'

interface Item extends ChatTurn {
  doctors?: DoctorCard[]
  emergency?: boolean
}

const STORAGE_KEY = 'medassist.assistant.chat'
const GREETING: Item = {
  role: 'assistant',
  content:
    'Assalam o alaikum! I am the MedAssist assistant. Tell me what you are feeling, in English or Urdu, and I will help you understand it. I can also find verified doctors and tell you when they are free. I am an AI, not a doctor.',
}
const STARTERS = [
  'I have a sore throat and mild fever',
  'Which doctors are free tomorrow?',
  'Find a cardiologist in Karachi',
  'How do I book an appointment?',
]

/** **bold** and line breaks only. Nothing from the model is ever injected as HTML. */
function Rich({ text }: { text: string }): ReactNode {
  return text.split('\n').map((line, i) => (
    <span key={i} className="block min-h-[1em]">
      {line.split(/(\*\*[^*]+\*\*)/g).map((part, j) =>
        part.startsWith('**') && part.endsWith('**') ? (
          <strong key={j}>{part.slice(2, -2)}</strong>
        ) : (
          part.replace(/^\s*[*-]\s+/, '• ')
        ),
      )}
    </span>
  ))
}

function Doctors({ list }: { list: DoctorCard[] }) {
  return (
    <div className="mt-2 grid gap-2 sm:grid-cols-2">
      {list.map((d) => (
        <Link key={d.id} to={`/doctors/${d.id}`}
          className="glass rounded-2xl p-3 text-sm transition-colors hover:bg-accent-600/10">
          <p className="font-semibold">{d.full_name}</p>
          <p className="text-xs text-accent-600">{d.specialty_label}{d.city ? ` · ${d.city}` : ''}</p>
          <p className="mt-1 flex items-center justify-between gap-2 text-xs">
            <span>{formatFee(d.fee === null ? null : String(d.fee))}</span>
            <Stars value={d.rating} count={d.rating_count} />
          </p>
          <p className="mt-1 text-xs text-ink-600">
            {[d.online && 'Online', d.in_person && 'In clinic'].filter(Boolean).join(' · ')}
          </p>
          <span className="mt-2 inline-block text-xs font-semibold underline">View slots and book</span>
        </Link>
      ))}
    </div>
  )
}

export function AssistantChat() {
  const [items, setItems] = useState<Item[]>(() => {
    try {
      const saved = sessionStorage.getItem(STORAGE_KEY)
      return saved ? (JSON.parse(saved) as Item[]) : [GREETING]
    } catch {
      return [GREETING]
    }
  })
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(-40)))
    end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [items, busy])

  async function send(text: string) {
    const content = text.trim()
    if (!content || busy) return
    const next: Item[] = [...items, { role: 'user', content }]
    setItems(next)
    setDraft('')
    setError(null)
    setBusy(true)
    try {
      // The greeting is ours, not part of the conversation the model should see.
      const history = next.filter((m) => m !== GREETING && m.content !== GREETING.content)
        .map(({ role, content: c }) => ({ role, content: c }))
      const reply = await sendChat(history)
      setItems([...next, { role: 'assistant', content: reply.reply, doctors: reply.doctors, emergency: reply.emergency }])
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not reach the assistant.')
    } finally {
      setBusy(false)
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    void send(draft)
  }

  return (
    <div className="glass flex h-[min(70vh,40rem)] flex-col rounded-3xl">
      <div className="flex-1 space-y-3 overflow-y-auto p-4 md:p-5" aria-live="polite">
        {items.map((m, i) => (
          <div key={i} className={cn('flex flex-col', m.role === 'user' ? 'items-end' : 'items-start')}>
            <div className={cn(
              'animate-rise max-w-[88%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed',
              m.role === 'user' ? 'grad-bg rounded-br-sm text-white' : 'glass rounded-bl-sm',
              m.emergency && 'border-2 border-red-400 bg-red-500/20',
            )}>
              {m.emergency && (
                <p className="mb-1 flex items-center gap-1.5 font-bold text-alert-600">
                  <Icon name="alert" className="size-4" /> Seek urgent care
                </p>
              )}
              <Rich text={m.content} />
            </div>
            {m.doctors && m.doctors.length > 0 && <div className="w-full max-w-[88%]"><Doctors list={m.doctors} /></div>}
          </div>
        ))}
        {busy && <TypingDots />}
        <div ref={end} />
      </div>

      {items.length <= 1 && (
        <div className="flex flex-wrap gap-2 px-4 pb-2">
          {STARTERS.map((s) => (
            <button key={s} type="button" onClick={() => void send(s)}
              className="min-h-10 rounded-full border border-ink-300 px-4 text-xs font-medium hover:bg-accent-600/5">
              {s}
            </button>
          ))}
        </div>
      )}

      {error && <p role="alert" className="px-5 pb-1 text-sm text-alert-600">{error}</p>}

      <form onSubmit={submit} className="flex gap-2 border-t border-ink-300 p-3">
        <input
          className="field flex-1" value={draft} maxLength={2000} disabled={busy}
          placeholder="Describe your symptoms or ask about a doctor…"
          aria-label="Message" onChange={(e) => setDraft(e.target.value)}
        />
        <Button type="submit" disabled={busy || !draft.trim()}>
          <Icon name="next" className="size-5" /> Send
        </Button>
        <Button type="button" variant="secondary" disabled={busy}
          onClick={() => { sessionStorage.removeItem(STORAGE_KEY); setItems([GREETING]); setError(null) }}>
          New chat
        </Button>
      </form>
    </div>
  )
}
