import type { ReactNode } from 'react'

import { Icon, type IconName } from '@/components/ui/Icon'

/** Greeting banner at the top of a dashboard. */
export function WelcomeBanner({
  name,
  email,
  role,
  children,
}: {
  name: string | undefined
  email: string | undefined
  role: string
  children?: ReactNode
}) {
  const initial = (name ?? '?').replace(/^dr\.?\s+/i, '').charAt(0).toUpperCase()

  return (
    <section className="glass relative animate-rise overflow-hidden rounded-3xl p-6 md:p-8">
      <Icon
        name="pulse"
        className="pointer-events-none absolute -right-6 -top-6 size-56 text-ink-900/[0.07]"
        strokeWidth={1}
      />
      <div className="relative flex flex-wrap items-center gap-5">
        <span className="grad-bg flex size-16 shrink-0 items-center justify-center rounded-2xl text-2xl font-extrabold text-white shadow-lg shadow-blue-900/15">
          {initial}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold uppercase tracking-widest text-accent-600">{role}</p>
          <h1 className="mt-1 truncate text-2xl font-bold md:text-3xl">Welcome, {name}</h1>
          <p className="mt-1 text-sm text-ink-600">Signed in as {email}</p>
        </div>
      </div>
      {children && <div className="relative mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{children}</div>}
    </section>
  )
}

/** Small labelled value, used inside the banner. */
export function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="rounded-2xl border border-ink-300 bg-accent-600/5 px-4 py-3">
      <p className="text-xs font-medium text-ink-600">{label}</p>
      <p className="mt-1 truncate text-base font-semibold">{value}</p>
    </div>
  )
}

/** Dashboard tile: icon, title, one line of text, and the actions. */
export function ActionTile({
  icon,
  title,
  body,
  children,
}: {
  icon: IconName
  title: string
  body: string
  children: ReactNode
}) {
  return (
    <div className="glass glow animate-rise flex flex-col rounded-3xl p-6 transition-transform duration-300 hover:-translate-y-1">
      <span className="grad-bg flex size-12 items-center justify-center rounded-2xl text-white shadow-lg shadow-blue-900/15">
        <Icon name={icon} className="size-6" />
      </span>
      <h2 className="mt-4 text-lg font-semibold">{title}</h2>
      <p className="mt-1 flex-1 text-sm leading-relaxed text-ink-600">{body}</p>
      <div className="mt-5 flex flex-wrap gap-3">{children}</div>
    </div>
  )
}
