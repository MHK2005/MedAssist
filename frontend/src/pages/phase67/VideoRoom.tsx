import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { useAuth } from '@/hooks/useAuth'
import { ApiError } from '@/services/apiClient'
import { endConsultation, openRoom } from '@/services/phase67'
import type { Room } from '@/types/phase67'

/** Minimal shape of the Jitsi external API we use. */
interface JitsiApi {
  addListener: (event: string, handler: () => void) => void
  executeCommand: (command: string, ...args: unknown[]) => void
  dispose: () => void
}

declare global {
  interface Window {
    JitsiMeetExternalAPI?: new (domain: string, options: Record<string, unknown>) => JitsiApi
  }
}

type Status = 'loading' | 'ready' | 'in_call' | 'ended' | 'error'

function loadJitsiScript(domain: string): Promise<void> {
  if (window.JitsiMeetExternalAPI) return Promise.resolve()
  return new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = `https://${domain}/external_api.js`
    script.async = true
    script.onload = () => resolve()
    script.onerror = () => reject(new Error('Could not load the video service.'))
    document.body.appendChild(script)
  })
}

/**
 * Video consultation room.
 *
 * The backend decides whether this person may join: they must be one of
 * the two people on the appointment, the doctor must have confirmed it,
 * and the time must be inside the join window. This page only asks.
 *
 * Note on the free meet.jit.si server: embedded calls there are cut off
 * after 5 minutes. "Open in a new tab" joins the same room without the
 * embed and avoids that limit.
 */
export function VideoRoom() {
  const { appointmentId } = useParams()
  const id = Number(appointmentId)
  const { user } = useAuth()
  const navigate = useNavigate()

  const container = useRef<HTMLDivElement>(null)
  const api = useRef<JitsiApi | null>(null)
  const [room, setRoom] = useState<Room | null>(null)
  const [status, setStatus] = useState<Status>('loading')
  const [error, setError] = useState<string | null>(null)
  const [notes, setNotes] = useState('')

  const backTo = user?.role === 'doctor' ? '/doctor/appointments' : '/patient/appointments'

  useEffect(() => {
    let cancelled = false

    openRoom(id)
      .then(async (issued) => {
        if (cancelled) return
        setRoom(issued)
        await loadJitsiScript(issued.jitsi_domain)
        if (cancelled || !container.current || !window.JitsiMeetExternalAPI) return

        const jitsi = new window.JitsiMeetExternalAPI(issued.jitsi_domain, {
          roomName: issued.room_name,
          parentNode: container.current,
          width: '100%',
          height: '100%',
          userInfo: { displayName: issued.display_name },
          configOverwrite: {
            prejoinPageEnabled: true,
            startWithAudioMuted: true,
            subject: issued.subject,
          },
          interfaceConfigOverwrite: { SHOW_JITSI_WATERMARK: false },
        })
        jitsi.addListener('videoConferenceJoined', () => setStatus('in_call'))
        jitsi.addListener('readyToClose', () => setStatus('ended'))
        api.current = jitsi
        setStatus('ready')
      })
      .catch((caught) => {
        if (cancelled) return
        setError(caught instanceof ApiError || caught instanceof Error ? caught.message : 'Could not open the room.')
        setStatus('error')
      })

    return () => {
      cancelled = true
      api.current?.dispose()
      api.current = null
    }
  }, [id])

  async function leave() {
    api.current?.executeCommand('hangup')
    try {
      await endConsultation(id, user?.role === 'doctor' ? notes.trim() || undefined : undefined)
    } finally {
      setStatus('ended')
    }
  }

  if (status === 'error') {
    return (
      <Card className="max-w-xl">
        <h1 className="text-xl font-semibold">Video room unavailable</h1>
        <p className="mt-2 text-sm text-ink-600">{error}</p>
        <Link to={backTo}>
          <Button variant="secondary" className="mt-4">Back to appointments</Button>
        </Link>
      </Card>
    )
  }

  if (status === 'ended') {
    return (
      <Card className="max-w-xl">
        <h1 className="text-xl font-semibold">Call ended</h1>
        <p className="mt-2 text-sm text-ink-600">
          {user?.role === 'doctor'
            ? 'Mark the appointment completed from your appointments list when you are ready.'
            : 'Thank you. Your doctor will update the appointment.'}
        </p>
        <Button className="mt-4" onClick={() => navigate(backTo)}>Back to appointments</Button>
      </Card>
    )
  }

  const statusText: Record<Status, string> = {
    loading: 'Connecting…',
    ready: 'Check your camera and microphone, then join.',
    in_call: 'In call',
    ended: 'Ended',
    error: 'Error',
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Video consultation</h1>
          <p className="text-sm text-ink-600">
            <span
              className={status === 'in_call' ? 'text-accent-600' : 'text-ink-600'}
              aria-live="polite"
            >
              {statusText[status]}
            </span>
            {room && `. ${room.subject}`}
          </p>
        </div>
        <div className="flex gap-2">
          {room && (
            <a href={room.jitsi_url} target="_blank" rel="noreferrer">
              <Button variant="secondary">Open in a new tab</Button>
            </a>
          )}
          <Button onClick={() => void leave()} disabled={status === 'loading'}>
            Leave call
          </Button>
        </div>
      </div>

      <div
        ref={container}
        className="h-[70vh] w-full overflow-hidden rounded-lg border border-ink-300/40 bg-ink-900"
      />

      {user?.role === 'doctor' && (
        <Card>
          <label htmlFor="notes" className="block text-sm font-medium">
            Consultation notes
          </label>
          <textarea
            id="notes"
            rows={4}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            placeholder="Saved when you leave the call. Only you and the patient's record see these."
            className="mt-1 w-full rounded border border-ink-300 px-3 py-2 text-sm"
          />
        </Card>
      )}

      <p className="text-xs text-ink-600">
        The free public video server ends embedded calls after 5 minutes. If that happens, use
        Open in a new tab to rejoin the same room.
      </p>
    </div>
  )
}
