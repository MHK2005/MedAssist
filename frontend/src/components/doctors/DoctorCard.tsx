import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Icon } from '@/components/ui/Icon'
import { Stars } from '@/components/ui/Stars'
import type { DoctorSummary } from '@/types/doctor'
import { formatFee, specialtyLabel } from '@/utils/format'

interface DoctorCardProps {
  doctor: DoctorSummary
  /** Passed through when the patient arrived from an assessment. */
  sessionId?: string | null
}

export function DoctorCard({ doctor, sessionId }: DoctorCardProps) {
  return (
    <Card className="flex flex-col gap-3 transition-transform duration-200 hover:-translate-y-1">
      <div className="flex items-center gap-3">
        <span className="grad-bg flex size-12 shrink-0 items-center justify-center rounded-2xl text-white shadow-lg shadow-blue-900/15">
          <Icon name="steth" className="size-6" />
        </span>
        <div>
          <h3 className="font-semibold">{doctor.full_name}</h3>
          <p className="text-sm text-accent-600">{specialtyLabel(doctor.specialty)}</p>
          <Stars value={doctor.rating_average} count={doctor.rating_count} />
        </div>
      </div>

      <p className="flex items-center gap-1.5 text-xs text-ink-600">
        <Icon name="verified" className="size-4 text-mint-500" />
        PMDC verified{doctor.degree ? ` · ${[doctor.degree, doctor.postgraduate_qualifications].filter(Boolean).join(', ')}` : ''}
      </p>

      {doctor.bio && <p className="line-clamp-2 text-sm text-ink-600">{doctor.bio}</p>}

      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
        <dt className="text-ink-600">City</dt>
        <dd>{doctor.city ?? 'Not listed'}</dd>
        <dt className="text-ink-600">Experience</dt>
        <dd>{doctor.experience_years != null ? `${doctor.experience_years} years` : 'Not listed'}</dd>
        <dt className="text-ink-600">Fee</dt>
        <dd>{formatFee(doctor.consultation_fee)}</dd>
      </dl>

      <div className="flex flex-wrap gap-2 text-xs">
        {doctor.offers_online && (
          <span className="rounded-full bg-accent-100 px-2.5 py-1 text-accent-600">
            Online consultation
          </span>
        )}
        {doctor.offers_in_person && (
          <span className="rounded-full border border-ink-300 px-2.5 py-1 text-ink-600">
            In person
          </span>
        )}
      </div>

      <Link
        to={`/doctors/${doctor.id}${sessionId ? `?session=${sessionId}` : ''}`}
        className="mt-auto"
      >
        <Button className="w-full">View and book</Button>
      </Link>
    </Card>
  )
}
