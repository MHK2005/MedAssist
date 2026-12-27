import { useQuery } from '@tanstack/react-query'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { RecordList } from '@/pages/phase67/MedicalRecords'
import { listPatientRecords } from '@/services/phase67'

/** A doctor viewing the records of a patient they have an appointment with. */
export function PatientRecordsForDoctor() {
  const { patientId } = useParams()
  const [params] = useSearchParams()
  const { data, isLoading, isError } = useQuery({
    queryKey: ['patient-records', patientId],
    queryFn: () => listPatientRecords(Number(patientId)),
  })

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h1 className="text-2xl font-semibold">
          Records for {params.get('name') ?? 'this patient'}
        </h1>
        <Link to="/doctor/appointments">
          <Button variant="secondary">Back to appointments</Button>
        </Link>
      </div>
      <Card>
        {isLoading && <p className="text-sm text-ink-600">Loading…</p>}
        {isError && (
          <p className="text-sm text-alert-600">
            You can only see records of patients you have an appointment with.
          </p>
        )}
        {data && <RecordList records={data} />}
      </Card>
    </div>
  )
}
