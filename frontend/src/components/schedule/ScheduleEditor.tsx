import { Icon } from '@/components/ui/Icon'
import { WEEKDAYS } from '@/types/doctor'
import {
  defaultType,
  type ConsultationType,
  type DaySchedule,
  type Schedule,
  type WindowType,
} from '@/utils/schedule'

/**
 * Weekly hours: per day, any number of time slots, an optional break, or
 * "unavailable". The parent owns the state so it survives step changes.
 */
export function ScheduleEditor({
  value,
  onChange,
  consultation,
}: {
  value: Schedule
  onChange: (next: Schedule) => void
  consultation: ConsultationType
}) {
  function patchDay(index: number, patch: Partial<DaySchedule>) {
    onChange(value.map((day, i) => (i === index ? { ...day, ...patch } : day)))
  }

  const typeOptions: Array<{ value: WindowType; label: string }> =
    consultation === 'online'
      ? [{ value: 'online', label: 'Online' }]
      : consultation === 'in_clinic'
        ? [{ value: 'in_person', label: 'In clinic' }]
        : [
            { value: 'both', label: 'Online + clinic' },
            { value: 'online', label: 'Online only' },
            { value: 'in_person', label: 'Clinic only' },
          ]

  return (
    <div className="space-y-3">
      {value.map((day, index) => {
        const available = day.windows.length > 0
        return (
          <div key={WEEKDAYS[index]} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center justify-between gap-3">
              <p className="font-semibold">{WEEKDAYS[index]}</p>
              <label className="flex min-h-11 cursor-pointer items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  className="size-5 accent-indigo-600"
                  checked={available}
                  onChange={(event) =>
                    patchDay(index, {
                      windows: event.target.checked
                        ? [{ start: '09:00', end: '13:00', slot: 30, type: defaultType(consultation) }]
                        : [],
                    })
                  }
                />
                {available ? 'Working this day' : 'Day off. Tick to add hours'}
              </label>
            </div>

            {available && (
              <div className="mt-3 space-y-3">
                {day.windows.map((win, w) => {
                  const patchWin = (patch: Partial<typeof win>) =>
                    patchDay(index, {
                      windows: day.windows.map((x, i) => (i === w ? { ...x, ...patch } : x)),
                    })
                  return (
                    <div key={w} className="grid grid-cols-2 items-end gap-3 sm:grid-cols-[1fr_1fr_auto_1fr_auto]">
                      <label className="text-xs font-medium">
                        From
                        <input type="time" className="field mt-1" value={win.start}
                          onChange={(e) => patchWin({ start: e.target.value })} />
                      </label>
                      <label className="text-xs font-medium">
                        To
                        <input type="time" className="field mt-1" value={win.end}
                          onChange={(e) => patchWin({ end: e.target.value })} />
                      </label>
                      <label className="text-xs font-medium">
                        Slot
                        <select className="field mt-1" value={win.slot}
                          onChange={(e) => patchWin({ slot: Number(e.target.value) })}>
                          {[15, 20, 30, 45, 60].map((m) => (
                            <option key={m} value={m}>{m} min</option>
                          ))}
                        </select>
                      </label>
                      <label className="text-xs font-medium">
                        Type
                        <select className="field mt-1" value={win.type}
                          onChange={(e) => patchWin({ type: e.target.value as WindowType })}>
                          {typeOptions.map((o) => (
                            <option key={o.value} value={o.value}>{o.label}</option>
                          ))}
                        </select>
                      </label>
                      <button
                        type="button"
                        aria-label={`Remove time slot ${w + 1} on ${WEEKDAYS[index]}`}
                        onClick={() => patchDay(index, { windows: day.windows.filter((_, i) => i !== w) })}
                        className="flex size-11 items-center justify-center rounded-xl text-red-700 hover:bg-red-50"
                      >
                        <Icon name="trash" className="size-5" />
                      </button>
                    </div>
                  )
                })}

                <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
                  <button
                    type="button"
                    onClick={() =>
                      patchDay(index, {
                        windows: [...day.windows, { start: '16:00', end: '19:00', slot: 30, type: defaultType(consultation) }],
                      })
                    }
                    className="flex min-h-11 items-center gap-1.5 text-sm font-semibold text-indigo-700 hover:underline"
                  >
                    <Icon name="plus" className="size-4" /> Add time slot
                  </button>
                  <label className="flex min-h-11 cursor-pointer items-center gap-2 text-sm">
                    <input type="checkbox" className="size-5 accent-indigo-600" checked={day.breakOn}
                      onChange={(e) => patchDay(index, { breakOn: e.target.checked })} />
                    Break
                  </label>
                  {day.breakOn && (
                    <span className="flex items-center gap-2 text-sm">
                      <input type="time" aria-label={`${WEEKDAYS[index]} break start`} className="field !w-32"
                        value={day.breakStart} onChange={(e) => patchDay(index, { breakStart: e.target.value })} />
                      to
                      <input type="time" aria-label={`${WEEKDAYS[index]} break end`} className="field !w-32"
                        value={day.breakEnd} onChange={(e) => patchDay(index, { breakEnd: e.target.value })} />
                    </span>
                  )}
                </div>
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
