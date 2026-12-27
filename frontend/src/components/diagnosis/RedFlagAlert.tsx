import { Icon } from '@/components/ui/Icon'
import type { Emergency } from '@/types/diagnosis'

/**
 * Shown when deterministic red flag detection halts the assessment.
 * No condition list is shown alongside it, because the point is to stop
 * the person reading a differential and get them to care.
 */
export function RedFlagAlert({ emergency }: { emergency: Emergency }) {
  return (
    <div role="alert" className="glass rounded-3xl border-2 border-alert-600 bg-red-500/15 p-5">
      <h2 className="flex items-center gap-2 text-lg font-semibold text-alert-600">
        <Icon name="alert" className="size-5" />
        Seek urgent medical care
      </h2>
      <p className="mt-2 text-sm text-ink-900">{emergency.message}</p>

      {emergency.triggered_by.length > 0 && (
        <p className="mt-3 text-sm text-ink-600">
          What prompted this: {emergency.triggered_by.join(', ')}.
        </p>
      )}

      <p className="mt-3 text-sm font-medium text-ink-900">{emergency.advice}</p>
    </div>
  )
}
