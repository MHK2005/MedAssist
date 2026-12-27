import { useQuery } from '@tanstack/react-query'

import { Input } from '@/components/ui/Input'
import { fetchSlots } from '@/services/doctors'
import type { ConsultType } from '@/types/appointment'
import type { Slot } from '@/types/doctor'
import { cn } from '@/utils/cn'
import { formatTime, toDateInput } from '@/utils/format'

interface SlotPickerProps {
  doctorId: number
  date: string
  consultType: ConsultType
  selected: string | null
  onDateChange: (date: string) => void
  onSelect: (slot: Slot) => void
}

export function SlotPicker({
  doctorId,
  date,
  consultType,
  selected,
  onDateChange,
  onSelect,
}: SlotPickerProps) {
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['slots', doctorId, date, consultType],
    queryFn: () => fetchSlots(doctorId, date, consultType),
  })

  const today = toDateInput(new Date())
  const maxDate = toDateInput(new Date(Date.now() + 60 * 24 * 60 * 60 * 1000))

  return (
    <div className="space-y-4">
      <Input
        label="Date"
        type="date"
        value={date}
        min={today}
        max={maxDate}
        onChange={(event) => onDateChange(event.target.value)}
      />

      {isLoading && <p className="text-sm text-ink-600">Loading times…</p>}
      {isError && (
        <p className="text-sm text-alert-600">
          {error instanceof Error ? error.message : 'Could not load times.'}
        </p>
      )}

      {data && data.slots.length === 0 && (
        <p className="text-sm text-ink-600">
          No free times that day. Try another date.
        </p>
      )}

      {data && data.slots.length > 0 && (
        <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
          {data.slots.map((slot) => (
            <button
              key={`${slot.start}-${slot.consult_type}`}
              type="button"
              onClick={() => onSelect(slot)}
              aria-pressed={selected === slot.start}
              className={cn(
                'min-h-11 rounded-xl border px-2 py-2 text-sm transition-colors',
                selected === slot.start
                  ? 'grad-bg border-transparent font-bold text-on-accent'
                  : 'border-ink-300 text-ink-900 hover:border-accent-600 hover:bg-accent-100',
              )}
            >
              {formatTime(slot.start)}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
