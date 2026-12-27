import { Icon } from '@/components/ui/Icon'
import { cn } from '@/utils/cn'

/** Horizontal progress: numbered circles joined by a progress bar. */
export function Stepper({
  steps,
  current,
  onJump,
}: {
  steps: string[]
  /** Zero-based index of the active step. */
  current: number
  /** Called with a step index the person has already reached. */
  onJump?: (index: number) => void
}) {
  return (
    <ol className="flex items-start" aria-label="Application progress">
      {steps.map((label, index) => {
        const done = index < current
        const active = index === current
        const last = index === steps.length - 1
        return (
          <li key={label} className={cn('flex items-start', !last && 'flex-1')}>
            <button
              type="button"
              disabled={!done || !onJump}
              onClick={() => onJump?.(index)}
              aria-current={active ? 'step' : undefined}
              className="group flex flex-col items-center gap-1.5 disabled:cursor-default"
            >
              <span
                className={cn(
                  'flex size-10 items-center justify-center rounded-full border-2 text-sm font-bold transition-all duration-300',
                  done && 'grad-bg border-transparent text-white',
                  active && 'border-indigo-600 bg-white text-indigo-700 shadow-[0_0_0_5px_rgba(99,102,241,0.18)]',
                  !done && !active && 'border-slate-300 bg-white text-slate-400',
                )}
              >
                {done ? <Icon name="check" className="size-5" strokeWidth={3} /> : index + 1}
              </span>
              <span
                className={cn(
                  'text-xs font-semibold',
                  active ? 'text-indigo-700' : done ? 'text-slate-700' : 'text-slate-400',
                )}
              >
                {label}
              </span>
            </button>
            {!last && (
              <span className="mx-2 mt-5 h-1 flex-1 overflow-hidden rounded-full bg-slate-200" aria-hidden="true">
                <span
                  className="grad-bg block h-full rounded-full transition-all duration-500"
                  style={{ width: done ? '100%' : '0%' }}
                />
              </span>
            )}
          </li>
        )
      })}
    </ol>
  )
}
