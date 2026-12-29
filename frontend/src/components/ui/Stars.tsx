import { Icon } from '@/components/ui/Icon'
import { cn } from '@/utils/cn'

/** Read-only star row, with the average and count beside it. */
export function Stars({ value, count }: { value: number | null; count?: number }) {
  if (value === null || !count) {
    return <span className="text-xs text-ink-600">No ratings yet</span>
  }
  return (
    <span className="inline-flex items-center gap-1 text-xs text-ink-600" aria-label={`${value} out of 5, ${count} ratings`}>
      <Icon name="star" className="size-4 fill-amber-400 text-amber-400" />
      <strong className="text-sm text-ink-900">{value.toFixed(1)}</strong>
      ({count})
    </span>
  )
}

/** Five buttons for choosing a rating. */
export function StarPicker({ value, onChange }: { value: number; onChange: (value: number) => void }) {
  return (
    <div role="radiogroup" aria-label="Rating" className="flex gap-1">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} star${n > 1 ? 's' : ''}`}
          onClick={() => onChange(n)}
          className="flex size-11 items-center justify-center rounded-lg hover:bg-accent-600/5"
        >
          <Icon name="star" className={cn('size-7', n <= value ? 'fill-amber-400 text-amber-400' : 'text-ink-300')} />
        </button>
      ))}
    </div>
  )
}
