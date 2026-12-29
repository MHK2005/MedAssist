/**
 * Animated picture for the home hero: an example assessment whose messages
 * arrive one by one, above a drawing heartbeat line. Labelled "Example" so it
 * is not read as a result. Stays still for reduced-motion users.
 */
import { motion, useReducedMotion } from 'motion/react'

import { Icon, type IconName } from '@/components/ui/Icon'

const MESSAGES = [
  { from: 'bot', text: 'What is bothering you most today?' },
  { from: 'user', text: 'I have a headache and feel tired.' },
  { from: 'bot', text: 'How long have you had the headache?' },
]
const OPTIONS = ['Since today', 'A few days', 'Over a week']
const ECG = 'M0 40 H90 l12 -8 l10 8 H140 l8 8 l12 -44 l12 60 l10 -24 H230 l14 -12 l14 12 H400'

export function HeroVisual() {
  const reduced = useReducedMotion()
  const appear = (delay: number) =>
    reduced ? {} : { initial: { opacity: 0, y: 12 }, animate: { opacity: 1, y: 0 }, transition: { delay, duration: 0.4 } }
  const bob = (duration: number) =>
    reduced ? {} : { animate: { y: [0, -8, 0] }, transition: { duration, repeat: Infinity, ease: 'easeInOut' as const } }

  return (
    <div aria-hidden="true" className="relative mx-auto w-full max-w-md py-8">
      <div className="glass overflow-hidden rounded-3xl">
        <div className="flex items-center justify-between border-b border-ink-300 px-5 py-4">
          <span className="flex items-center gap-2 text-sm font-semibold">
            <span className="grad-bg flex size-9 items-center justify-center rounded-xl text-white">
              <Icon name="bot" className="size-5" />
            </span>
            Symptom assessment
          </span>
          <span className="rounded-full border border-ink-300 px-3 py-1 text-xs font-semibold text-ink-600">Example</span>
        </div>

        <div className="space-y-3 p-5 text-sm">
          {MESSAGES.map((m, i) => (
            <motion.p
              key={m.text}
              {...appear(0.5 + i * 0.9)}
              className={
                m.from === 'user'
                  ? 'grad-bg ml-auto w-fit max-w-[85%] rounded-2xl rounded-tr-sm px-4 py-3 text-white'
                  : 'w-fit max-w-[85%] rounded-2xl rounded-tl-sm bg-accent-100 px-4 py-3'
              }
            >
              {m.text}
            </motion.p>
          ))}
          <motion.div {...appear(3.2)} className="flex flex-wrap gap-2">
            {OPTIONS.map((o) => (
              <span key={o} className="rounded-full border border-ink-300 px-3 py-1.5 text-xs font-semibold text-accent-600">
                {o}
              </span>
            ))}
          </motion.div>
        </div>

        <svg viewBox="0 0 400 80" className="block w-full text-accent-600" fill="none" strokeLinecap="round" strokeLinejoin="round">
          <path d={ECG} stroke="currentColor" strokeOpacity="0.15" strokeWidth="2.5" />
          <motion.path
            d={ECG}
            stroke="currentColor"
            strokeWidth="2.5"
            initial={reduced ? false : { pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={reduced ? undefined : { duration: 2.6, repeat: Infinity, ease: 'linear', repeatDelay: 0.4 }}
          />
        </svg>
      </div>

      <motion.div {...bob(5)} className="absolute -right-2 -top-1 sm:-right-6">
        <Chip icon="video" label="Video or in person" />
      </motion.div>
      <motion.div {...bob(6.2)} className="absolute -left-2 bottom-1 sm:-left-8">
        <Chip icon="verified" label="Verified doctors" />
      </motion.div>
    </div>
  )
}

function Chip({ icon, label }: { icon: IconName; label: string }) {
  return (
    <span className="glass flex items-center gap-2 rounded-2xl px-3 py-2 text-xs font-bold">
      <span className="grad-bg flex size-8 items-center justify-center rounded-lg text-white">
        <Icon name={icon} className="size-4" />
      </span>
      {label}
    </span>
  )
}
