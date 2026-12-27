import type { ScheduleWindow } from '@/types'

export type WindowType = 'both' | 'online' | 'in_person'
export type ConsultationType = 'online' | 'in_clinic' | 'both'

export interface Win {
  start: string // HH:MM
  end: string
  slot: number
  type: WindowType
}

export interface DaySchedule {
  windows: Win[]
  /** An optional break inside the day, cut out of the working hours. */
  breakOn: boolean
  breakStart: string
  breakEnd: string
}

export type Schedule = DaySchedule[] // index 0 = Monday

export const emptyDay = (): DaySchedule => ({
  windows: [],
  breakOn: false,
  breakStart: '13:00',
  breakEnd: '14:00',
})
export const emptySchedule = (): Schedule => Array.from({ length: 7 }, emptyDay)

export function defaultType(consultation: ConsultationType): WindowType {
  return consultation === 'online' ? 'online' : consultation === 'in_clinic' ? 'in_person' : 'both'
}

const minutes = (value: string) => {
  const [h, m] = value.split(':').map(Number)
  return h * 60 + m
}
const clock = (total: number) =>
  `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`

/** Turn the editor state into the windows the API stores. Breaks split a window in two. */
export function scheduleToWindows(schedule: Schedule): ScheduleWindow[] {
  const out: ScheduleWindow[] = []
  schedule.forEach((day, weekday) => {
    for (const win of day.windows) {
      let parts: Array<[number, number]> = [[minutes(win.start), minutes(win.end)]]
      if (day.breakOn) {
        const [bs, be] = [minutes(day.breakStart), minutes(day.breakEnd)]
        parts = parts.flatMap(([s, e]) => {
          if (be <= s || bs >= e) return [[s, e]] as Array<[number, number]>
          const kept: Array<[number, number]> = []
          if (bs > s) kept.push([s, bs])
          if (be < e) kept.push([be, e])
          return kept
        })
      }
      for (const [s, e] of parts) {
        out.push({
          weekday,
          start_time: `${clock(s)}:00`,
          end_time: `${clock(e)}:00`,
          slot_minutes: win.slot,
          consult_type: win.type,
        })
      }
    }
  })
  return out
}

export function windowsToSchedule(windows: ScheduleWindow[]): Schedule {
  const schedule = emptySchedule()
  for (const w of windows) {
    schedule[w.weekday].windows.push({
      start: w.start_time.slice(0, 5),
      end: w.end_time.slice(0, 5),
      slot: w.slot_minutes,
      type: w.consult_type,
    })
  }
  return schedule
}

/** First problem found, as a sentence, or null. Mirrors the backend rules. */
export function scheduleError(
  schedule: Schedule,
  consultation: ConsultationType | null,
  required: boolean,
): string | null {
  const names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
  let total = 0
  for (let d = 0; d < 7; d++) {
    const day = schedule[d]
    for (const win of day.windows) {
      total += 1
      if (!win.start || !win.end) return `${names[d]}: enter a start and end time.`
      if (minutes(win.end) <= minutes(win.start)) {
        return `${names[d]}: the end time must be later than the start time.`
      }
    }
    const sorted = [...day.windows].sort((a, b) => minutes(a.start) - minutes(b.start))
    for (let i = 1; i < sorted.length; i++) {
      if (minutes(sorted[i].start) < minutes(sorted[i - 1].end)) {
        return `${names[d]}: time slots overlap.`
      }
    }
    if (day.breakOn && day.windows.length && minutes(day.breakEnd) <= minutes(day.breakStart)) {
      return `${names[d]}: the break must end after it starts.`
    }
  }
  if (required && total === 0) return 'Add working hours for at least one day.'
  if (consultation === 'both' && required) {
    const kinds = new Set(schedule.flatMap((d) => d.windows.map((w) => w.type)))
    if (!kinds.has('both') && !(kinds.has('online') && kinds.has('in_person'))) {
      return 'Offering both needs online and in-clinic time slots.'
    }
  }
  return null
}

export function summariseDay(day: DaySchedule): string {
  if (!day.windows.length) return 'Unavailable'
  return day.windows.map((w) => `${w.start}–${w.end}`).join(', ') + (day.breakOn ? ` (break ${day.breakStart}–${day.breakEnd})` : '')
}
