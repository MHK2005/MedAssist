import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ScheduleEditor } from '@/components/schedule/ScheduleEditor'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { FormError } from '@/components/ui/FormError'
import { ApiError } from '@/services/apiClient'
import { fetchMe } from '@/services/application'
import { fetchMyAvailability, replaceMyAvailability } from '@/services/doctors'
import {
  emptySchedule,
  scheduleError,
  scheduleToWindows,
  windowsToSchedule,
  type ConsultationType,
  type Schedule,
} from '@/utils/schedule'

export function DoctorAvailability() {
  const queryClient = useQueryClient()
  const [schedule, setSchedule] = useState<Schedule>(emptySchedule())
  const [saved, setSaved] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)

  const hours = useQuery({ queryKey: ['my-availability'], queryFn: fetchMyAvailability })
  const me = useQuery({ queryKey: ['doctor-me'], queryFn: fetchMe })
  const consultation: ConsultationType = me.data?.consultation_type ?? 'both'

  useEffect(() => {
    if (hours.data) setSchedule(windowsToSchedule(hours.data))
  }, [hours.data])

  const save = useMutation({
    mutationFn: () => replaceMyAvailability(scheduleToWindows(schedule)),
    onSuccess: () => {
      setSaved(true)
      void queryClient.invalidateQueries({ queryKey: ['my-availability'] })
    },
  })

  function submit() {
    const found = scheduleError(schedule, consultation, false)
    setProblem(found)
    setSaved(false)
    if (!found) save.mutate()
  }

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">My availability</h1>
        <p className="mt-1 max-w-2xl text-sm text-ink-600">
          Set the hours you work each week, with breaks if you need them. Patients can book any free
          slot inside these hours. Changing your hours does not affect your verification, and it does
          not cancel appointments already made.
        </p>
      </div>

      {hours.isLoading && <p className="text-sm text-ink-600">Loading…</p>}

      <Card className="paper !shadow-none">
        <ScheduleEditor
          value={schedule}
          consultation={consultation}
          onChange={(next) => {
            setSchedule(next)
            setSaved(false)
            setProblem(null)
          }}
        />
      </Card>

      <FormError
        message={problem ?? (save.error instanceof ApiError ? save.error.message : save.error ? 'Could not save.' : null)}
      />

      <div className="flex flex-wrap items-center gap-3">
        <Button disabled={save.isPending} onClick={submit}>
          {save.isPending ? 'Saving…' : 'Save availability'}
        </Button>
        {saved && <span role="status" className="text-sm font-medium text-mint-500">Saved.</span>}
      </div>
    </div>
  )
}
