import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { FormError } from '@/components/ui/FormError'
import { Select } from '@/components/ui/Select'
import { SlotPicker } from '@/components/appointments/SlotPicker'
import { useAuth } from '@/hooks/useAuth'
import { bookAppointment } from '@/services/appointments'
import { fetchReviews } from '@/services/application'
import { fetchDoctor } from '@/services/doctors'
import { Icon } from '@/components/ui/Icon'
import { Stars } from '@/components/ui/Stars'
import { ApiError } from '@/services/apiClient'
import { Role } from '@/types'
import type { ConsultType } from '@/types/appointment'
import type { Slot } from '@/types/doctor'
import { formatDateTime, formatFee, specialtyLabel, toDateInput } from '@/utils/format'

export function DoctorDetail() {
  const { doctorId } = useParams()
  const id = Number(doctorId)
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const queryClient = useQueryClient()

  const [date, setDate] = useState(toDateInput(new Date()))
  const [consultType, setConsultType] = useState<ConsultType>('online')
  const [slot, setSlot] = useState<Slot | null>(null)
  const [reason, setReason] = useState('')

  const { data: doctor, isLoading, isError } = useQuery({
    queryKey: ['doctor', id],
    queryFn: () => fetchDoctor(id),
    enabled: Number.isFinite(id),
  })

  const reviews = useQuery({
    queryKey: ['reviews', id],
    queryFn: () => fetchReviews(id),
    enabled: Number.isFinite(id),
  })

  const booking = useMutation({
    mutationFn: () =>
      bookAppointment({
        doctor_id: id,
        scheduled_start: slot!.start,
        consult_type: consultType,
        reason: reason.trim() || null,
        // Carried through from an assessment, if the patient arrived from one.
        diagnosis_session_id: params.get('session') ?? null,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['appointments'] })
      void queryClient.invalidateQueries({ queryKey: ['slots', id] })
      navigate('/patient/appointments')
    },
  })

  if (isLoading) return <p className="text-sm text-ink-600">Loading…</p>
  if (isError || !doctor) return <p className="text-sm text-alert-600">Doctor not found.</p>

  const canBook = user?.role === Role.Patient
  const typeOptions = [
    ...(doctor.offers_online ? [{ value: 'online', label: 'Online' }] : []),
    ...(doctor.offers_in_person ? [{ value: 'in_person', label: 'In person' }] : []),
  ]

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
      <div className="space-y-4">
        <Card>
          <h1 className="text-2xl font-semibold">{doctor.full_name}</h1>
          <p className="mt-1 text-accent-600">{specialtyLabel(doctor.specialty)}</p>
          <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
            <span className="inline-flex items-center gap-1.5 font-semibold text-mint-500">
              <Icon name="verified" className="size-5" /> PMDC verified
            </span>
            <Stars value={doctor.rating_average} count={doctor.rating_count} />
          </p>
          {doctor.bio && <p className="mt-4 text-sm text-ink-600">{doctor.bio}</p>}

          <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
            <dt className="text-ink-600">City</dt>
            <dd>{doctor.city ?? 'Not listed'}</dd>
            <dt className="text-ink-600">Experience</dt>
            <dd>
              {doctor.experience_years != null ? `${doctor.experience_years} years` : 'Not listed'}
            </dd>
            <dt className="text-ink-600">Consultation fee</dt>
            <dd>{formatFee(doctor.consultation_fee)}</dd>
            <dt className="text-ink-600">Qualifications</dt>
            <dd>{[doctor.degree, doctor.postgraduate_qualifications].filter(Boolean).join(', ') || 'Not listed'}</dd>
            {doctor.university && (
              <>
                <dt className="text-ink-600">Graduated</dt>
                <dd>{doctor.university}{doctor.graduation_year ? `, ${doctor.graduation_year}` : ''}</dd>
              </>
            )}
            {doctor.hospital_name && (
              <>
                <dt className="text-ink-600">Clinic / hospital</dt>
                <dd>{[doctor.hospital_name, doctor.clinic_address].filter(Boolean).join(', ')}</dd>
              </>
            )}
            {doctor.previous_affiliations && (
              <>
                <dt className="text-ink-600">Previous hospitals</dt>
                <dd>{doctor.previous_affiliations}</dd>
              </>
            )}
            {doctor.public_id && (
              <>
                <dt className="text-ink-600">Doctor ID</dt>
                <dd>{doctor.public_id}</dd>
              </>
            )}
          </dl>
        </Card>

        <Card>
          <h2 className="text-lg font-medium">Patient reviews</h2>
          {reviews.data?.items.length === 0 && (
            <p className="mt-2 text-sm text-ink-600">No reviews yet. Patients can rate a doctor after a completed appointment.</p>
          )}
          <ul className="mt-3 space-y-3">
            {reviews.data?.items.map((r, i) => (
              <li key={i} className="rounded-xl bg-accent-600/5 p-3 text-sm">
                <p className="flex items-center gap-2 font-semibold">
                  <Stars value={r.rating} count={1} /> {r.patient}
                </p>
                {r.comment && <p className="mt-1 text-ink-600">{r.comment}</p>}
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="space-y-4 self-start">
        <h2 className="text-lg font-medium">Book an appointment</h2>

        {!canBook && (
          <p className="text-sm text-ink-600">
            {user
              ? 'Only patient accounts can book appointments.'
              : 'Log in with a patient account to book.'}
          </p>
        )}

        {canBook && (
          <>
            {typeOptions.length === 0 ? (
              <p className="text-sm text-ink-600">
                This doctor has not published any availability yet.
              </p>
            ) : (
              <>
                <Select
                  label="Consultation type"
                  options={typeOptions}
                  value={consultType}
                  onChange={(event) => {
                    setConsultType(event.target.value as ConsultType)
                    setSlot(null)
                  }}
                />

                <SlotPicker
                  doctorId={id}
                  date={date}
                  consultType={consultType}
                  selected={slot?.start ?? null}
                  onDateChange={(next) => {
                    setDate(next)
                    setSlot(null)
                  }}
                  onSelect={setSlot}
                />

                <div className="space-y-1">
                  <label htmlFor="reason" className="block text-sm font-medium">
                    Reason for the visit
                  </label>
                  <textarea
                    id="reason"
                    rows={3}
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    placeholder="Optional. What would you like to discuss?"
                    className="w-full rounded border border-ink-300 px-3 py-2 text-sm focus-visible:border-accent-600 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent-600"
                  />
                </div>

                <FormError
                  message={
                    booking.error instanceof ApiError
                      ? booking.error.message
                      : booking.error
                        ? 'Could not book that time.'
                        : null
                  }
                />

                {slot && (
                  <p className="text-sm text-ink-600">
                    Selected: {formatDateTime(slot.start)}
                  </p>
                )}

                <Button
                  className="w-full"
                  disabled={!slot || booking.isPending}
                  onClick={() => booking.mutate()}
                >
                  {booking.isPending ? 'Booking…' : 'Confirm booking'}
                </Button>
              </>
            )}
          </>
        )}
      </Card>
    </div>
  )
}
