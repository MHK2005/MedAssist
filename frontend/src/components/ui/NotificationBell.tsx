import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'

import { Icon } from '@/components/ui/Icon'
import { fetchNotifications, markNotificationRead, markNotificationsRead } from '@/services/application'

/** Bell with an unread count and a short list. Polls gently; no websockets. */
export function NotificationBell() {
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { data } = useQuery({ queryKey: ['notifications'], queryFn: fetchNotifications, refetchInterval: 60_000 })
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['notifications'] })
  const readAll = useMutation({ mutationFn: markNotificationsRead, onSuccess: refresh })
  const readOne = useMutation({ mutationFn: markNotificationRead, onSuccess: refresh })

  useEffect(() => {
    function close(event: MouseEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const unread = data?.unread ?? 0

  return (
    <div ref={root} className="relative">
      <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open}
        aria-label={unread ? `Notifications, ${unread} unread` : 'Notifications'}
        className="relative flex size-11 items-center justify-center rounded-xl border border-ink-300 bg-accent-600/5 hover:bg-accent-600/10">
        <Icon name="bell" className="size-5" />
        {unread > 0 && (
          <span className="absolute -right-1 -top-1 flex min-w-5 items-center justify-center rounded-full bg-rose-600 px-1 text-[11px] font-bold text-white">
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </button>
      {open && (
        <div className="fixed inset-x-4 top-16 z-30 md:absolute md:inset-x-auto md:left-0 md:top-auto md:mt-2 md:w-80 rounded-2xl border border-ink-300 bg-[#ffffff] p-2 shadow-2xl">
          <div className="flex items-center justify-between px-3 py-2">
            <p className="text-sm font-bold">Notifications</p>
            {unread > 0 && (
              <button type="button" className="text-xs font-semibold underline" onClick={() => readAll.mutate()}>Mark all read</button>
            )}
          </div>
          <ul className="max-h-80 overflow-auto">
            {data?.items.length === 0 && <li className="px-3 py-4 text-sm text-ink-600">Nothing yet.</li>}
            {data?.items.map((n) => (
              <li key={n.id}>
                <button type="button"
                  onClick={() => {
                    if (!n.read) readOne.mutate(n.id)
                    setOpen(false)
                    if (n.link) navigate(n.link)
                  }}
                  className="block w-full rounded-xl px-3 py-2.5 text-left hover:bg-accent-600/5">
                  <p className="flex items-center gap-2 text-sm font-semibold">
                    {!n.read && <span className="size-2 shrink-0 rounded-full bg-blue-600" aria-label="unread" />}
                    {n.title}
                  </p>
                  <p className="mt-0.5 line-clamp-3 text-xs text-ink-600">{n.body}</p>
                  <p className="mt-1 text-[11px] text-ink-600">
                    {new Date(n.created_at).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
                  </p>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
